"""
Wizz Air Scraper

Uses Playwright to handle Wizz Air's anti-bot protection and extract flight prices.
Wizz Air requires a real browser session with cookies - direct API calls are blocked.

Usage:
    from scraper.wizzair_scraper import WizzairScraper
    
    scraper = WizzairScraper()
    deals = scraper.get_cheap_flights('WAW', max_price=200)
"""

import asyncio
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional
import json


@dataclass
class WizzairDeal:
    """A flight deal from Wizz Air"""
    origin: str
    destination: str
    price: float
    currency: str = "PLN"
    departure_date: str = ""
    airline: str = "Wizz Air"
    source: str = "wizzair_scraper"
    booking_url: str = ""
    
    def __post_init__(self):
        if not self.booking_url and self.departure_date:
            self.booking_url = (
                f"https://wizzair.com/pl-pl#/booking/select-flight/"
                f"{self.origin}/{self.destination}/{self.departure_date}/null/1/0/0/null"
            )


# Polish airports served by Wizz Air
WIZZAIR_POLISH_AIRPORTS = {
    'WAW': 'Warszawa Chopin',
    'KTW': 'Katowice',
    'GDN': 'Gdańsk',
    'WRO': 'Wrocław',
    'POZ': 'Poznań',
    'LCJ': 'Łódź',
    'SZZ': 'Szczecin',
    'RZE': 'Rzeszów',
}


class WizzairScraper:
    """Scraper for Wizz Air using Playwright to bypass anti-bot protection"""
    
    API_VERSION = "27.39.0"  # Current as of Jan 2026
    BASE_API = f"https://be.wizzair.com/{API_VERSION}/Api"
    
    def __init__(self, currency: str = 'PLN'):
        self.currency = currency
        self.deals: List[WizzairDeal] = []
        self._session_cookies = None
    
    async def _get_api_via_browser(self, origin: str, destination: str, date_from: str, date_to: str) -> List[dict]:
        """
        Use Playwright to get API data with proper session.
        Wizz Air requires browser-generated cookies/session.
        """
        from playwright.async_api import async_playwright
        
        flights = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=['--disable-blink-features=AutomationControlled']
            )
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                viewport={'width': 1280, 'height': 800}
            )
            
            page = await context.new_page()
            
            try:
                # First visit homepage to get session cookies
                print(f"  🌐 Getting session from wizzair.com...")
                await page.goto('https://wizzair.com/pl-pl', timeout=30000)
                await page.wait_for_timeout(3000)
                
                # Accept cookies if present
                try:
                    cookie_btn = page.locator('[data-test="cookie-consent-accept-all"]')
                    if await cookie_btn.is_visible(timeout=3000):
                        await cookie_btn.click()
                except:
                    pass
                
                # Now make API call with session
                api_url = f"{self.BASE_API}/search/timetable"
                
                payload = {
                    "flightList": [{
                        "departureStation": origin,
                        "arrivalStation": destination,
                        "from": date_from,
                        "to": date_to
                    }],
                    "priceType": "regular",
                    "adultCount": 1,
                    "childCount": 0,
                    "infantCount": 0
                }
                
                # Use page.evaluate to make fetch with session
                print(f"  📡 Calling API for {origin}→{destination}...")
                response = await page.evaluate("""
                    async (args) => {
                        const [url, payload] = args;
                        try {
                            const res = await fetch(url, {
                                method: 'POST',
                                headers: {
                                    'Content-Type': 'application/json',
                                    'Accept': 'application/json'
                                },
                                body: JSON.stringify(payload)
                            });
                            if (!res.ok) return { error: res.status };
                            return await res.json();
                        } catch (e) {
                            return { error: e.message };
                        }
                    }
                """, [api_url, payload])
                
                if 'error' in response:
                    print(f"  ⚠️ API error: {response['error']}")
                else:
                    # Parse response
                    flights = self._parse_timetable_response(response, origin, destination)
                    
            except Exception as e:
                print(f"  ❌ Error: {e}")
            
            finally:
                await browser.close()
        
        return flights
    
    def _parse_timetable_response(self, data: dict, origin: str, dest: str) -> List[dict]:
        """Parse Wizz Air timetable API response"""
        flights = []
        
        # The response structure varies - try different paths
        if 'outboundFlights' in data:
            for flight in data.get('outboundFlights', []):
                price = flight.get('price', {}).get('amount', 0)
                if price > 0:
                    flights.append({
                        'origin': origin,
                        'destination': dest,
                        'price': price,
                        'currency': flight.get('price', {}).get('currencyCode', 'PLN'),
                        'date': flight.get('departureDate', '')[:10]
                    })
        
        # Alternative structure
        if not flights and 'flights' in data:
            for flight in data.get('flights', []):
                price = flight.get('fares', [{}])[0].get('price', {}).get('amount', 0)
                if price > 0:
                    flights.append({
                        'origin': origin,
                        'destination': dest,
                        'price': price,
                        'date': flight.get('departureDate', '')[:10]
                    })
        
        return flights
    
    def get_cheap_flights(
        self,
        origin: str,
        destinations: Optional[List[str]] = None,
        max_price: float = 200,
        days_ahead: int = 60
    ) -> List[WizzairDeal]:
        """
        Get cheap Wizz Air flights from an origin.
        
        Note: Due to Wizz Air's anti-bot protection, this is slower than Ryanair API.
        """
        # Popular Wizz Air destinations from Poland
        default_destinations = [
            'BCN', 'LTN', 'TLV', 'ATH', 'BUD', 'SOF', 'SKG',
            'NAP', 'FCO', 'MAD', 'LIS', 'DXB', 'AUH'
        ]
        
        destinations = destinations or default_destinations
        
        print(f"\n✈️ WIZZ AIR DEAL SCANNER")
        print(f"=" * 50)
        print(f"💰 Max price: {max_price} {self.currency}")
        print(f"🛫 Origin: {origin}")
        print(f"🎯 Destinations: {', '.join(destinations[:5])}...")
        print(f"=" * 50)
        
        date_from = datetime.now().strftime('%Y-%m-%d')
        date_to = (datetime.now() + timedelta(days=days_ahead)).strftime('%Y-%m-%d')
        
        all_flights = []
        
        # Due to rate limiting, we batch carefully
        for dest in destinations[:5]:  # Limit to avoid blocks
            print(f"\n📍 Checking {origin}→{dest}...")
            
            try:
                flights = asyncio.run(
                    self._get_api_via_browser(origin, dest, date_from, date_to)
                )
                
                for f in flights:
                    if f['price'] <= max_price:
                        deal = WizzairDeal(
                            origin=origin,
                            destination=dest,
                            price=f['price'],
                            currency=f.get('currency', 'PLN'),
                            departure_date=f.get('date', '')
                        )
                        all_flights.append(deal)
                
                if flights:
                    print(f"   Found {len(flights)} flights, {len([f for f in flights if f['price'] <= max_price])} under {max_price} PLN")
                    
            except Exception as e:
                print(f"   ❌ Error: {e}")
            
            # Be polite - wait between requests
            import time
            time.sleep(2)
        
        self.deals = sorted(all_flights, key=lambda d: d.price)
        
        print(f"\n{'=' * 50}")
        print(f"✅ TOTAL: {len(self.deals)} cheap Wizz Air flights found!")
        
        return self.deals
    
    def print_deals(self, limit: int = 10):
        """Print deals in a nice format"""
        print(f"\n{'=' * 60}")
        print(f"🟣 TOP {min(limit, len(self.deals))} WIZZ AIR DEALS")
        print(f"{'=' * 60}")
        
        for i, deal in enumerate(self.deals[:limit], 1):
            print(f"\n{i}. {deal.origin} → {deal.destination}")
            print(f"   💰 {deal.price:.0f} {deal.currency}")
            if deal.departure_date:
                print(f"   📅 {deal.departure_date}")
            print(f"   🔗 {deal.booking_url[:60]}...")


# === TEST ===
def test():
    print("🧪 Testing Wizz Air Scraper...")
    print("⚠️ Note: Wizz Air has anti-bot protection, this may be slow.\n")
    
    scraper = WizzairScraper()
    
    # Test with a single popular route
    deals = scraper.get_cheap_flights(
        origin='WAW',
        destinations=['BCN', 'LTN'],  # Just 2 to test
        max_price=300,
        days_ahead=45
    )
    
    scraper.print_deals(limit=5)


if __name__ == '__main__':
    test()
