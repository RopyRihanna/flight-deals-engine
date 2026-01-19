"""
Google Flights Scraper v2.0 - Production Grade

Features:
- TFS URL encoding (correct Google Flights format)
- Full stealth mode (fingerprint masking)
- Network interception (XHR parsing as primary)
- Fallback DOM extraction
- Rate limiting
- Proper waiting strategies
"""

import asyncio
import random
import re
import json
from typing import List, Optional, Dict, Any, Union
from dataclasses import dataclass, field
from datetime import datetime

try:
    from playwright.async_api import async_playwright, Response
    from fast_flights import FlightData, TFSData, Passengers
    DEPS_AVAILABLE = True
except ImportError as e:
    DEPS_AVAILABLE = False
    print(f"⚠️ Missing dependency: {e}")
    print("Run: pip install fast-flights playwright")


# === USER AGENT ROTATION ===
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

# === KNOWN AIRLINES ===
KNOWN_AIRLINES = [
    'Ryanair', 'Wizz Air', 'Wizz', 'LOT', 'Lufthansa',
    'British Airways', 'EasyJet', 'easyJet', 'KLM',
    'Air France', 'Swiss', 'Austrian', 'SAS', 'Norwegian',
    'Vueling', 'Iberia', 'TAP Portugal', 'Eurowings', 'Finnair',
    'Emirates', 'Qatar Airways', 'Turkish Airlines'
]

# === STEALTH SCRIPT ===
STEALTH_SCRIPT = """
// 1. WebDriver flag
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});

// 2. Chrome runtime
window.chrome = { runtime: {}, loadTimes: function() {}, csi: function() {} };

// 3. Permissions
const originalQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (parameters) => (
    parameters.name === 'notifications' ?
    Promise.resolve({ state: Notification.permission }) :
    originalQuery(parameters)
);

// 4. Plugins (minimum 5 for real browser)
Object.defineProperty(navigator, 'plugins', {
    get: () => {
        const plugins = [
            {name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer'},
            {name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai'},
            {name: 'Native Client', filename: 'internal-nacl-plugin'},
        ];
        plugins.refresh = () => {};
        return plugins;
    }
});

// 5. Languages
Object.defineProperty(navigator, 'languages', {
    get: () => ['en-US', 'en', 'pl']
});

// 6. Platform
Object.defineProperty(navigator, 'platform', {
    get: () => 'MacIntel'
});

// 7. Hardware concurrency
Object.defineProperty(navigator, 'hardwareConcurrency', {
    get: () => 8
});

// 8. Device memory
Object.defineProperty(navigator, 'deviceMemory', {
    get: () => 8
});
"""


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
    is_best: bool = False
    booking_token: str = ""
    raw: str = ""


@dataclass 
class FlightsResult:
    """Result from flight search"""
    flights: List[FlightInfo] = field(default_factory=list)
    price_level: str = "typical"
    lowest_price: float = 0
    typical_price: float = 0
    source: str = "unknown"  # 'xhr' or 'dom'
    error: Optional[str] = None


def recursive_extract_flights(data: Any, results: List[FlightInfo], currency: str, date: str, origin: str, destination: str):
    """
    Recursively search JSON data for flight patterns.
    Heuristic: Look for a list containing a known airline name AND formatted price string.
    """
    if isinstance(data, list):
        # Check if this list itself represents a flight leg/segment

        airline_found = None
        price_found = 0.0
        duration_found = 0
        raw_text = ""

        # Helper regexes
        curr_escaped = re.escape(currency)
        # Matches "123 PLN", "PLN 123", "123.00 PLN"
        price_regex = re.compile(rf'(?:^|\s)(\d[\d\s,.]*)\s*{curr_escaped}|{curr_escaped}\s*(\d[\d\s,.]*)', re.IGNORECASE)
        # Matches "2 hr 30 min", "2h 30m"
        duration_regex = re.compile(r'(\d+)\s*(?:hr|h)(?:\s*(\d+)\s*(?:min|m))?', re.IGNORECASE)

        # 1. Scan items in the list
        for item in data:
            if isinstance(item, str):
                # Check for airline
                if not airline_found:
                    for known in KNOWN_AIRLINES:
                        if known.lower() in item.lower():
                            airline_found = known
                            raw_text += item + " "
                            break

                # Check for price string
                if not price_found:
                    pm = price_regex.search(item)
                    if pm:
                        try:
                            val_str = (pm.group(1) or pm.group(2)).replace(',', '').replace(' ', '')
                            val = float(val_str)
                            if 20 < val < 50000: # Sanity check
                                price_found = val
                                raw_text += item + " "
                        except:
                            pass

                # Check for duration string
                if not duration_found:
                    dm = duration_regex.search(item)
                    if dm:
                        try:
                            hrs = int(dm.group(1))
                            mins = int(dm.group(2) or 0)
                            duration_found = hrs * 60 + mins
                            raw_text += item + " "
                        except:
                            pass

        # 2. If both airline and price found in this structure, we consider it a flight
        if airline_found and price_found > 0:
            results.append(FlightInfo(
                airline=airline_found,
                price=price_found,
                currency=currency,
                departure_date=date,
                duration=duration_found,
                origin=origin,
                destination=destination,
                raw=raw_text.strip()[:200]
            ))
            return # Don't recurse into this structure

        # Recurse
        for item in data:
            recursive_extract_flights(item, results, currency, date, origin, destination)

    elif isinstance(data, dict):
        for key, value in data.items():
            recursive_extract_flights(value, results, currency, date, origin, destination)


def parse_xhr_data(
    data_list: List[Any],
    currency: str,
    date: str,
    origin: str,
    destination: str
) -> List[FlightInfo]:
    """Parse list of captured XHR data objects"""
    flights = []
    for data in data_list:
        try:
            recursive_extract_flights(data, flights, currency, date, origin, destination)
        except Exception as e:
            print(f"    ⚠️ Error parsing XHR chunk: {e}")

    return flights


def _build_tfs_url(
    origin: str,
    destination: str,
    date: str,
    return_date: Optional[str] = None,
    adults: int = 1,
    currency: str = "PLN"
) -> str:
    """Build proper TFS-encoded URL for Google Flights"""
    
    flight_data = [FlightData(date=date, from_airport=origin, to_airport=destination)]
    if return_date:
        flight_data.append(FlightData(date=return_date, from_airport=destination, to_airport=origin))
    
    trip = "round-trip" if return_date else "one-way"
    
    tfs_data = TFSData.from_interface(
        flight_data=flight_data,
        trip=trip,
        passengers=Passengers(adults=adults),
        seat="economy"
    )
    
    tfs_encoded = tfs_data.as_b64().decode('utf-8')
    return f"https://www.google.com/travel/flights?tfs={tfs_encoded}&hl=en&curr={currency}&tfu=EgQIABABIgA"


async def _scrape_flights(
    origin: str,
    destination: str, 
    date: str,
    return_date: Optional[str] = None,
    adults: int = 1,
    currency: str = "PLN"
) -> FlightsResult:
    """Scrape flights with stealth mode and network interception"""
    
    result = FlightsResult()
    xhr_flights: List[Any] = []
    
    # Build TFS URL (correct format)
    url = _build_tfs_url(origin, destination, date, return_date, adults, currency)
    
    async with async_playwright() as p:
        # Launch with stealth args
        browser = await p.chromium.launch(
            headless=False,  # headless=False is more reliable
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-infobars',
                '--window-position=0,0',
                '--ignore-certificate-errors',
                '--ignore-certificate-errors-spki-list',
            ]
        )
        
        # Random viewport and UA for fingerprint variation
        viewport_width = random.randint(1200, 1920)
        viewport_height = random.randint(800, 1080)
        
        context = await browser.new_context(
            locale='en-US',
            timezone_id='Europe/Warsaw',
            viewport={'width': viewport_width, 'height': viewport_height},
            user_agent=random.choice(USER_AGENTS),
            color_scheme='light',
            java_script_enabled=True,
        )
        
        page = await context.new_page()
        
        # Apply stealth patches
        await page.add_init_script(STEALTH_SCRIPT)
        
        # === NETWORK INTERCEPTION ===
        async def handle_response(response: Response):
            """Capture flight data from XHR responses"""
            try:
                # Broaden the filter to capture potential flight data
                if response.status == 200 and 'google.com' in response.url:
                    is_potential_target = False
                    if '/search' in response.url: is_potential_target = True
                    if 'GetShoppingResults' in response.url: is_potential_target = True
                    if 'Batchexecute' in response.url: is_potential_target = True
                    if 'GetAsyncData' in response.url: is_potential_target = True

                    if is_potential_target:
                        content_type = response.headers.get('content-type', '')
                        text = await response.text()

                        data = None
                        # Handle JSON
                        if 'json' in content_type:
                            try:
                                data = await response.json()
                            except:
                                pass

                        # Handle XSSI protected JSON
                        if not data and text.startswith(")]}'"):
                            try:
                                data = json.loads(text[4:])
                            except:
                                pass

                        if data:
                            xhr_flights.append(data)
                            print(f"    📡 Captured XHR/Data: {response.url[:60]}...")
            except:
                pass  # Ignore errors in response handling
        
        page.on('response', handle_response)
        
        try:
            print(f"  🔍 Loading: {origin} → {destination} ({date})")
            print(f"  🌐 URL: {url[:80]}...")
            
            # Navigate with proper wait
            await page.goto(url, wait_until='networkidle', timeout=60000)
            
            # === CONSENT HANDLING ===
            print("  ⚙️ Checking for consent...")
            consent_selectors = [
                'button:has-text("Accept all")',
                'button:has-text("I agree")',
                'button:has-text("Akceptuję wszystko")',
                'span:has-text("Accept all")',
            ]
            
            for selector in consent_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.is_visible(timeout=2000):
                        print(f"  ✓ Consent found: {selector[:30]}...")
                        await btn.click()
                        await page.wait_for_timeout(2000)
                        break
                except:
                    continue
            
            # === WAIT FOR FLIGHT DATA ===
            print("  ⏳ Waiting for flight data to load...")
            
            # Wait for actual flight content (not just any DOM element)
            try:
                await page.wait_for_function('''
                    () => {
                        const text = document.body.innerText;
                        return (text.includes('Nonstop') || text.includes('stop')) &&
                               (text.includes('PLN') || text.includes('€') || text.includes('$'));
                    }
                ''', timeout=20000)
                print("  ✓ Flight data detected on page")
            except:
                print("  ⚠️ Timeout waiting for flight indicators")
            
            # Extra wait for network to settle
            await page.wait_for_timeout(3000)
            
            # === EXTRACTION: Try XHR first, then DOM ===
            if xhr_flights:
                print(f"  📥 Processing {len(xhr_flights)} XHR responses...")

                parsed_flights = parse_xhr_data(xhr_flights, currency, date, origin, destination)

                if parsed_flights:
                    print(f"  ✅ Extracted {len(parsed_flights)} flights from XHR")
                    result.source = 'xhr'
                    result.flights = parsed_flights

                    # Sort and calculate stats
                    result.flights.sort(key=lambda x: x.price)
                    result.lowest_price = result.flights[0].price
                    prices = [f.price for f in result.flights]
                    result.typical_price = sum(prices) / len(prices)

                    return result # Return early if XHR successful
                else:
                    print("  ⚠️ XHR parsing yielded no flights, falling back to DOM")
            
            # === DOM EXTRACTION (Primary for now) ===
            print("  📥 Extracting from DOM...")
            result.source = 'dom'
            
            flights_data = await page.evaluate("""
                () => {
                    const results = [];
                    const KNOWN_AIRLINES = """ + json.dumps(KNOWN_AIRLINES) + """;
                    
                    // Look for flight cards using data attributes (more stable than classes)
                    const flightItems = document.querySelectorAll('li[data-ved], [role="listitem"]');
                    
                    flightItems.forEach(item => {
                        const text = item.innerText || '';
                        
                        // Must contain price indicator
                        if (!text.match(/\\d+\\s*(PLN|zł|USD|EUR|\\$|€)/i)) return;
                        
                        // Skip if too short (likely not a flight card)
                        if (text.length < 30) return;
                        
                        let airline = 'Unknown';
                        let price = 0;
                        let duration = 0;
                        let stops = 0;
                        let depTime = '';
                        let arrTime = '';
                        
                        // === PRICE EXTRACTION ===
                        // Priority 1: "from PLN 158" or "PLN 158"
                        let priceMatch = text.match(/(?:from\\s*)?PLN\\s*(\\d+[\\s,]?\\d*)/i);
                        if (!priceMatch) {
                            // Priority 2: "158 PLN" or "158 zł"
                            priceMatch = text.match(/(\\d+[\\s,]?\\d*)\\s*(PLN|zł)/i);
                        }
                        if (!priceMatch) {
                            // Priority 3: Euro/USD
                            priceMatch = text.match(/[€$]\\s*(\\d+[\\s,]?\\d*)/i) || 
                                        text.match(/(\\d+[\\s,]?\\d*)\\s*(EUR|USD)/i);
                        }
                        
                        if (priceMatch) {
                            const priceStr = priceMatch[1].replace(/[\\s,]/g, '');
                            price = parseInt(priceStr, 10);
                            
                            // Filter obviously wrong prices (CO2 offsets, etc)
                            if (price < 20 || price > 50000) price = 0;
                        }
                        
                        if (price === 0) return;
                        
                        // === AIRLINE EXTRACTION ===
                        for (const known of KNOWN_AIRLINES) {
                            if (text.toLowerCase().includes(known.toLowerCase())) {
                                airline = known;
                                break;
                            }
                        }
                        
                        // === DURATION EXTRACTION ===
                        const durMatch = text.match(/(\\d+)\\s*hr?(?:\\s*(\\d+)\\s*min)?/i);
                        if (durMatch) {
                            const hours = parseInt(durMatch[1], 10) || 0;
                            const mins = parseInt(durMatch[2], 10) || 0;
                            duration = hours * 60 + mins;
                        }
                        
                        // === STOPS EXTRACTION ===
                        if (/nonstop|direct/i.test(text)) {
                            stops = 0;
                        } else if (/1\\s*stop/i.test(text)) {
                            stops = 1;
                        } else if (/2\\s*stop/i.test(text)) {
                            stops = 2;
                        }
                        
                        // === TIME EXTRACTION ===
                        const times = text.match(/\\b(\\d{1,2}:\\d{2}(?:\\s*[AP]M)?)\\b/gi) || [];
                        if (times.length >= 2) {
                            depTime = times[0];
                            arrTime = times[1];
                        }
                        
                        results.push({
                            airline,
                            price,
                            duration,
                            stops,
                            departure: depTime,
                            arrival: arrTime,
                            raw: text.replace(/\\n/g, ' | ').substring(0, 200)
                        });
                    });
                    
                    return results;
                }
            """)
            
            # === DEDUPLICATION & PROCESSING ===
            seen = set()
            for f in flights_data:
                key = (f['airline'], f['price'], f.get('departure', ''))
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
                    destination=destination,
                    raw=f.get('raw', '')
                ))
            
            # Sort by price
            result.flights.sort(key=lambda x: x.price)
            
            # Calculate stats
            if result.flights:
                result.lowest_price = result.flights[0].price
                prices = [f.price for f in result.flights]
                result.typical_price = sum(prices) / len(prices)
            
            print(f"  ✅ Found {len(result.flights)} unique flights from DOM")
            
        except Exception as e:
            result.error = str(e)
            print(f"  ❌ Error: {e}")
            import traceback
            traceback.print_exc()
            
        finally:
            await browser.close()
    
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
    Search for flights using Google Flights.
    
    Args:
        origin: Origin airport IATA code (e.g., 'WAW')
        destination: Destination airport IATA code (e.g., 'LHR')
        date: Departure date (YYYY-MM-DD)
        return_date: Optional return date for round-trip
        adults: Number of adult passengers
        currency: Currency code (PLN, EUR, USD, etc.)
    
    Returns:
        FlightsResult with list of flights and metadata
    """
    if not DEPS_AVAILABLE:
        return FlightsResult(error="Dependencies not installed. Run: pip install fast-flights playwright")
    
    # Rate limiting: random delay before request
    import time
    delay = random.uniform(1.0, 3.0)
    print(f"  ⏱️ Rate limit: waiting {delay:.1f}s...")
    time.sleep(delay)
    
    return asyncio.run(_scrape_flights(origin, destination, date, return_date, adults, currency))


# === TEST FUNCTION ===
def test():
    """Test the scraper"""
    print("=" * 70)
    print("🧪 Google Flights Scraper v2.0 - Test")
    print("=" * 70)
    print()
    
    result = search_flights(
        origin="WAW",
        destination="LHR",
        date="2025-02-20",
        currency="PLN"
    )
    
    if result.error:
        print(f"❌ Error: {result.error}")
        return
    
    print(f"\n📊 Results Summary:")
    print(f"   Source: {result.source}")
    print(f"   Flights found: {len(result.flights)}")
    print(f"   Lowest price: {result.lowest_price:.0f} PLN")
    print(f"   Typical price: {result.typical_price:.0f} PLN")
    print()
    print("-" * 70)
    
    for i, f in enumerate(result.flights[:10], 1):
        duration_str = f"{f.duration // 60}h {f.duration % 60}m" if f.duration else "N/A"
        print(f"{i:2}. {f.airline:18} | {f.price:5.0f} {f.currency} | {f.departure_time:>8} → {f.arrival_time:<8} | {duration_str:>6} | {f.stops} stop(s)")
    
    if len(result.flights) > 10:
        print(f"    ... and {len(result.flights) - 10} more flights")


if __name__ == "__main__":
    test()
