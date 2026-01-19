"""
Flight Scraper - Pure Playwright Solution

Uses Playwright to scrape Google Flights directly.
Extracts flights + Google Price Insights (low/typical/high).

Usage:
    from scraper.unified_scraper import search_flights
    
    result = search_flights('WAW', 'BCN', '2026-02-20', return_date='2026-02-27')
"""

import asyncio
import re
from typing import Optional, List
from dataclasses import dataclass, field
from playwright.async_api import async_playwright
from fast_flights import FlightData, TFSData, Passengers


@dataclass
class FlightInfo:
    """Flight information"""
    airline: str
    price: float
    currency: str = "PLN"
    departure_time: str = ""
    arrival_time: str = ""
    departure_date: str = ""
    duration: int = 0  # minutes
    stops: int = 0
    origin: str = ""
    destination: str = ""
    booking_url: str = ""
    is_best: bool = False


@dataclass
class FlightsResult:
    """Result from flight search"""
    flights: List[FlightInfo] = field(default_factory=list)
    lowest_price: float = 0
    typical_price: float = 0
    price_level: str = "typical"  # 'low', 'typical', 'high'
    source: str = "playwright"
    error: Optional[str] = None


class FlightScraperSession:
    """Persistent session for flight scraping to avoid repeated browser launches"""
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.context = None

    async def __aenter__(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        self.context = await self.browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            viewport={'width': 1920, 'height': 1080}
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    async def scrape_flights(
        self,
        origin: str,
        destination: str,
        date: str,
        return_date: Optional[str] = None,
        adults: int = 1,
        currency: str = "PLN"
    ) -> FlightsResult:
        """Scrape Google Flights using existing session"""
        result = FlightsResult(source='playwright')

        # Build TFS URL for Google Flights
        if return_date:
            flight_data = [
                FlightData(date=date, from_airport=origin, to_airport=destination),
                FlightData(date=return_date, from_airport=destination, to_airport=origin)
            ]
            trip_type = 'round-trip'
        else:
            flight_data = [
                FlightData(date=date, from_airport=origin, to_airport=destination)
            ]
            trip_type = 'one-way'

        tfs = TFSData.from_interface(
            flight_data=flight_data,
            trip=trip_type,
            passengers=Passengers(adults=adults),
            seat='economy'
        )

        url = f'https://www.google.com/travel/flights?tfs={tfs.as_b64().decode()}&hl=en&curr={currency}'

        page = await self.context.new_page()
        
        # Anti-detection
        await page.add_init_script('Object.defineProperty(navigator, "webdriver", {get: () => undefined})')
        
        try:
            await page.goto(url, wait_until='networkidle', timeout=60000)
            
            # Handle EU consent
            try:
                btn = page.locator('button:has-text("Accept all")').first
                if await btn.is_visible(timeout=3000):
                    await btn.click()
                    await page.wait_for_timeout(2000)
            except:
                pass
            
            await page.wait_for_timeout(5000)
            
            # === EXTRACT FLIGHTS ===
            body_text = await page.text_content('body')
            
            # Known airlines to look for
            AIRLINES = [
                'Ryanair', 'Wizz Air', 'Wizz', 'LOT', 'Lufthansa', 
                'British Airways', 'easyJet', 'KLM', 'Air France', 
                'Swiss', 'Vueling', 'TAP Portugal', 'Norwegian',
                'SAS', 'Finnair', 'Austrian', 'Brussels Airlines',
                'Iberia', 'Alitalia', 'ITA Airways', 'Eurowings'
            ]
            
            flights_found = []
            
            for airline in AIRLINES:
                # Find airline in text
                pattern = re.compile(re.escape(airline), re.IGNORECASE)
                for match in pattern.finditer(body_text):
                    # Get context around airline name
                    start = max(0, match.start() - 300)
                    end = min(len(body_text), match.end() + 300)
                    context_text = body_text[start:end]
                    
                    # Extract price
                    price_match = re.search(r'(?:PLN|zł)\s*(\d{2,5})', context_text, re.IGNORECASE)
                    if not price_match:
                        price_match = re.search(r'(\d{2,5})\s*(?:PLN|zł)', context_text, re.IGNORECASE)
                    
                    if not price_match:
                        continue
                    
                    price = int(price_match.group(1))
                    if price < 50 or price > 50000:
                        continue
                    
                    # Extract duration
                    duration = 0
                    dur_match = re.search(r'(\d+)\s*hr\s*(\d+)?\s*min', context_text, re.IGNORECASE)
                    if dur_match:
                        duration = int(dur_match.group(1)) * 60 + int(dur_match.group(2) or 0)
                    
                    # Extract stops
                    stops = 0
                    if re.search(r'nonstop|non-stop|direct', context_text, re.IGNORECASE):
                        stops = 0
                    elif re.search(r'1\s*stop', context_text, re.IGNORECASE):
                        stops = 1
                    elif re.search(r'2\s*stop', context_text, re.IGNORECASE):
                        stops = 2
                    
                    # Extract times
                    times = re.findall(r'\d{1,2}:\d{2}\s*(?:AM|PM)?', context_text, re.IGNORECASE)
                    
                    flights_found.append({
                        'airline': airline,
                        'price': price,
                        'duration': duration,
                        'stops': stops,
                        'departure': times[0] if times else '',
                        'arrival': times[1] if len(times) > 1 else ''
                    })
            
            # Deduplicate by airline+price
            seen = set()
            for f in flights_found:
                key = f'{f["airline"]}-{f["price"]}'
                if key in seen:
                    continue
                seen.add(key)
                
                result.flights.append(FlightInfo(
                    airline=f['airline'],
                    price=float(f['price']),
                    currency=currency,
                    departure_time=f.get('departure', ''),
                    arrival_time=f.get('arrival', ''),
                    departure_date=date,
                    duration=f.get('duration', 0),
                    stops=f.get('stops', 0),
                    origin=origin,
                    destination=destination
                ))
            
            # Sort by price
            result.flights.sort(key=lambda x: x.price)
            
            if result.flights:
                result.lowest_price = result.flights[0].price
                prices = [f.price for f in result.flights]
                result.typical_price = sum(prices) / len(prices)
            
            # === EXTRACT GOOGLE PRICE INSIGHTS ===
            # Detect price level
            if 'prices are currently low' in body_text.lower() or 'prices are low' in body_text.lower():
                result.price_level = 'low'
                print(f"  💰 Google says: prices are LOW")
            elif 'prices are currently high' in body_text.lower() or 'prices are high' in body_text.lower():
                result.price_level = 'high'
                print(f"  📈 Google says: prices are HIGH")
            elif 'prices are typical' in body_text.lower():
                result.price_level = 'typical'
            
            # Extract typical price range
            range_match = re.search(r'(?:zł|PLN)\s*(\d{2,5})\s*[–\-]\s*(?:zł|PLN)?\s*(\d{2,5})', body_text)
            if range_match:
                typical_low = int(range_match.group(1))
                typical_high = int(range_match.group(2))
                result.typical_price = (typical_low + typical_high) / 2
                print(f"  📊 Typical range: {typical_low} - {typical_high} PLN")
            
            # Find lowest price on page
            all_prices = re.findall(r'(?:zł|PLN)\s*(\d{2,5})', body_text)
            if all_prices:
                prices_int = [int(p) for p in all_prices if 50 < int(p) < 50000]
                if prices_int:
                    google_lowest = min(prices_int)
                    print(f"  ⬇️ Google lowest: {google_lowest} PLN")
            
        except Exception as e:
            result.error = str(e)
        
        finally:
            await page.close()

        return result


def search_flights(
    origin: str,
    destination: str,
    date: str,
    return_date: Optional[str] = None,
    adults: int = 1,
    currency: str = "PLN"
) -> FlightsResult:
    """
    Search for flights using Playwright.

    Args:
        origin: Origin airport IATA code (e.g., 'WAW')
        destination: Destination airport IATA code (e.g., 'BCN')
        date: Departure date (YYYY-MM-DD)
        return_date: Optional return date for round-trip
        adults: Number of adult passengers
        currency: Currency code
    
    Returns:
        FlightsResult with flights list and Google Price Insights
    """
    return asyncio.run(_scrape_google_flights(
        origin, destination, date, return_date, adults, currency
    ))


async def _scrape_google_flights(
    origin: str,
    destination: str,
    date: str,
    return_date: Optional[str],
    adults: int,
    currency: str
) -> FlightsResult:
    """Scrape Google Flights using Playwright"""
    async with FlightScraperSession() as session:
        return await session.scrape_flights(
            origin, destination, date, return_date, adults, currency
        )


# === TEST ===
def test():
    """Test the scraper"""
    print("=" * 60)
    print("🧪 Flight Scraper Test (Pure Playwright)")
    print("=" * 60)
    print()
    
    result = search_flights(
        origin="KRK",
        destination="BCN",
        date="2026-02-15",
        return_date="2026-02-22",
        currency="PLN"
    )
    
    print(f"📊 Source: {result.source}")
    print(f"✈️ Flights: {len(result.flights)}")
    print(f"💰 Lowest: {result.lowest_price} PLN")
    print(f"📈 Typical: {result.typical_price:.0f} PLN")
    print(f"📉 Price level: {result.price_level}")
    print("-" * 60)
    
    for i, f in enumerate(result.flights[:10], 1):
        stops_str = f"{f.stops} stop(s)" if f.stops else "nonstop"
        print(f"{i:2}. {f.airline:15} | {f.price:7.0f} PLN | {f.departure_time} → {f.arrival_time} | {stops_str}")
    
    if result.error:
        print(f"\n❌ Error: {result.error}")


if __name__ == '__main__':
    test()
