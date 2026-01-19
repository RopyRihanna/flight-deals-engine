"""
Google Flights Playwright Scraper
A free alternative to SerpAPI that scrapes Google Flights directly.
Handles EU consent automatically.
"""

import os
import re
import json
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

try:
    from playwright.sync_api import sync_playwright, Page, Browser
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("⚠️ Playwright not installed. Run: pip install playwright && playwright install chromium")


@dataclass
class FlightResult:
    """Single flight result from Google Flights"""
    airline: str
    price: float
    currency: str = "PLN"
    departure_time: str = ""
    arrival_time: str = ""
    duration: str = ""
    stops: int = 0
    is_best: bool = False
    flight_numbers: str = ""
    carbon_kg: Optional[float] = None
    features: List[str] = field(default_factory=list)


@dataclass
class PriceInsights:
    """Google Flights price insights"""
    price_level: str = "typical"  # 'low', 'typical', 'high'
    typical_price_range: Tuple[int, int] = (0, 0)
    lowest_price: int = 0


@dataclass
class GoogleFlightsResult:
    """Complete result from Google Flights scrape"""
    flights: List[FlightResult] = field(default_factory=list)
    price_insights: Optional[PriceInsights] = None
    origin: str = ""
    destination: str = ""
    departure_date: str = ""
    return_date: str = ""
    scraped_at: str = ""
    error: Optional[str] = None


import random
import time

# User agents for rotation
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]


class GoogleFlightsScraper:
    """
    Playwright-based Google Flights scraper.
    Handles EU consent automatically and extracts all flight data.
    
    Anti-detection features:
    - User-agent rotation
    - Random delays between requests
    - Stealth mode (playwright-stealth)
    - Optional proxy support for IP rotation
    - Human-like behavior simulation
    """
    
    BASE_URL = "https://www.google.com/travel/flights"
    
    # Rate limiting settings
    MIN_DELAY_BETWEEN_REQUESTS = 3  # seconds
    MAX_DELAY_BETWEEN_REQUESTS = 8  # seconds
    
    def __init__(
        self, 
        headless: bool = True, 
        slow_mo: int = 0,
        proxy: Optional[str] = None,
        stealth: bool = True
    ):
        """
        Initialize scraper with anti-detection features.
        
        Args:
            headless: Run browser in headless mode
            slow_mo: Slow down actions by this many ms (for debugging)
            proxy: Optional proxy URL (e.g., 'http://user:pass@proxy:8080')
            stealth: Enable stealth mode to avoid detection
        """
        if not PLAYWRIGHT_AVAILABLE:
            raise RuntimeError("Playwright not installed")
        
        self.headless = headless
        self.slow_mo = slow_mo
        self.proxy = proxy
        self.stealth = stealth
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self._request_count = 0
        self._last_request_time = 0
    
    def __enter__(self):
        self._start_browser()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    def _get_random_user_agent(self) -> str:
        """Get random user agent for rotation"""
        return random.choice(USER_AGENTS)
    
    def _random_delay(self, min_sec: float = 0.5, max_sec: float = 2.0):
        """Add random delay to simulate human behavior"""
        delay = random.uniform(min_sec, max_sec)
        time.sleep(delay)
    
    def _enforce_rate_limit(self):
        """Ensure minimum delay between requests"""
        elapsed = time.time() - self._last_request_time
        min_delay = random.uniform(self.MIN_DELAY_BETWEEN_REQUESTS, self.MAX_DELAY_BETWEEN_REQUESTS)
        
        if elapsed < min_delay:
            sleep_time = min_delay - elapsed
            print(f"  ⏱️ Rate limit: waiting {sleep_time:.1f}s")
            time.sleep(sleep_time)
        
        self._last_request_time = time.time()
    
    def _start_browser(self):
        """Start Playwright browser with anti-detection"""
        self.playwright = sync_playwright().start()
        
        # Browser launch options
        launch_options = {
            'headless': self.headless,
            'slow_mo': self.slow_mo,
        }
        
        # Add proxy if configured
        if self.proxy:
            launch_options['proxy'] = {'server': self.proxy}
            print(f"  🔒 Using proxy: {self.proxy.split('@')[-1] if '@' in self.proxy else self.proxy}")
        
        self.browser = self.playwright.chromium.launch(**launch_options)
        
        # Random user agent
        user_agent = self._get_random_user_agent()
        
        # Context with anti-detection settings
        context = self.browser.new_context(
            user_agent=user_agent,
            locale='en-US',
            timezone_id='America/New_York',
            viewport={'width': 1280 + random.randint(-100, 100), 'height': 800 + random.randint(-50, 50)},
            # Emulate real device
            device_scale_factor=random.choice([1, 1.25, 1.5, 2]),
            has_touch=False,
            is_mobile=False,
            # Extra headers
            extra_http_headers={
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            }
        )
        
        self.page = context.new_page()
        
        # Apply stealth mode if enabled
        if self.stealth:
            self._apply_stealth()
        
        print(f"  🌐 Browser started (UA: ...{user_agent[-30:]})")
    
    def _apply_stealth(self):
        """Apply stealth techniques to avoid bot detection"""
        # Try to use playwright-stealth if available
        try:
            from playwright_stealth import stealth_sync
            stealth_sync(self.page)
            print("  🥷 Stealth mode enabled")
        except ImportError:
            # Manual stealth fallback
            self.page.add_init_script("""
                // Hide webdriver flag
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
                
                // Mock plugins
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });
                
                // Mock languages
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['en-US', 'en']
                });
                
                // Hide automation indicators
                window.chrome = { runtime: {} };
            """)
            print("  🥷 Basic stealth applied")
    
    def close(self):
        """Close browser and cleanup"""
        try:
            if self.page:
                self.page.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception:
            pass
        finally:
            self.page = None
            self.browser = None
            self.playwright = None
    
    def _handle_consent(self):
        """Handle Google consent dialog if present"""
        try:
            # Wait a bit for consent dialog
            self.page.wait_for_timeout(1000)
            
            # Look for consent buttons (multiple possible selectors)
            consent_selectors = [
                'button:has-text("Accept all")',
                'button:has-text("Reject all")',
                'button:has-text("Akceptuję wszystko")',
                'button:has-text("Odrzuć wszystko")',
                '[aria-label="Accept all"]',
                'form[action*="consent"] button',
            ]
            
            for selector in consent_selectors:
                try:
                    btn = self.page.locator(selector).first
                    if btn.is_visible(timeout=500):
                        # Prefer "Reject all" for privacy, falls back to "Accept all"
                        if 'Reject' in selector or 'Odrzuć' in selector:
                            btn.click()
                            print("  ✓ Consent: Rejected tracking")
                        else:
                            btn.click()
                            print("  ✓ Consent: Accepted")
                        self.page.wait_for_timeout(500)
                        return True
                except Exception:
                    continue
            
            return False
        except Exception as e:
            print(f"  ⚠️ Consent handling: {e}")
            return False
    
    def _build_search_url(
        self,
        origin: str,
        destination: str,
        departure_date: str,
        return_date: Optional[str] = None,
        passengers: int = 1,
        cabin_class: str = "economy"
    ) -> str:
        """
        Build Google Flights search URL using fast-flights TFSData for proper encoding.
        This ensures Google Flights searches the exact route and date.
        """
        try:
            # Use fast-flights to generate properly encoded URL
            from fast_flights import FlightData, TFSData, Passengers
            
            # Create flight data
            flight_data = [FlightData(
                date=departure_date,
                from_airport=origin,
                to_airport=destination
            )]
            
            # Add return flight if round-trip
            if return_date:
                flight_data.append(FlightData(
                    date=return_date,
                    from_airport=destination,
                    to_airport=origin
                ))
            
            # Determine trip type
            trip = "round-trip" if return_date else "one-way"
            
            # Create filter and encode
            tfs_data = TFSData.from_interface(
                flight_data=flight_data,
                trip=trip,
                passengers=Passengers(adults=passengers),
                seat=cabin_class
            )
            
            # Get base64 encoded data
            tfs_encoded = tfs_data.as_b64().decode('utf-8')
            
            # Build URL with tfs parameter
            search_url = f"{self.BASE_URL}?tfs={tfs_encoded}&hl=en&curr=PLN"
            
            print(f"  📝 Built search URL with TFS encoding")
            return search_url
            
        except ImportError:
            # Fallback if fast-flights not available
            print("  ⚠️ fast-flights not available, using query URL")
            search_url = (
                f"{self.BASE_URL}?q=Flights%20from%20{origin}%20to%20{destination}"
                f"%20on%20{departure_date}&curr=PLN&hl=en"
            )
            return search_url
        except Exception as e:
            print(f"  ⚠️ TFS encoding failed: {e}, using query URL")
            search_url = (
                f"{self.BASE_URL}?q=Flights%20from%20{origin}%20to%20{destination}"
                f"%20on%20{departure_date}&curr=PLN&hl=en"
            )
            return search_url
    
    def search_flights(
        self,
        origin: str,
        destination: str,
        departure_date: str,
        return_date: Optional[str] = None,
        passengers: int = 1
    ) -> GoogleFlightsResult:
        """
        Search for flights on Google Flights.
        
        Args:
            origin: Origin airport code (e.g., 'WAW')
            destination: Destination airport code (e.g., 'BCN')
            departure_date: Departure date (YYYY-MM-DD)
            return_date: Optional return date for round-trip
            passengers: Number of passengers
            
        Returns:
            GoogleFlightsResult with flights and price insights
        """
        if not self.page:
            self._start_browser()
        
        # Enforce rate limiting to avoid bans
        self._enforce_rate_limit()
        
        self._request_count += 1
        result = GoogleFlightsResult(
            origin=origin,
            destination=destination,
            departure_date=departure_date,
            return_date=return_date or "",
            scraped_at=datetime.now().isoformat()
        )
        
        try:
            print(f"  🔍 Scraping: {origin} → {destination} ({departure_date})")
            
            # Small random delay before navigation  
            self._random_delay(0.5, 1.5)
            
            # Build search URL with TFS encoding (via fast-flights)
            search_url = self._build_search_url(
                origin, destination, departure_date, return_date, passengers
            )
            
            # Navigate directly to search results
            self.page.goto(search_url, wait_until='domcontentloaded')
            
            # Handle consent if needed
            self._handle_consent()
            
            # Wait for results to load
            self.page.wait_for_timeout(4000)
            
            # Extract price insights
            result.price_insights = self._extract_price_insights()
            
            # Extract flights
            result.flights = self._extract_flights()
            
            print(f"  ✓ Found {len(result.flights)} flights")
            if result.price_insights:
                print(f"  ✓ Price level: {result.price_insights.price_level}")
            
        except Exception as e:
            result.error = str(e)
            print(f"  ❌ Scrape error: {e}")
        
        return result
    
    def _fill_search_form(
        self,
        origin: str,
        destination: str,
        departure_date: str,
        return_date: Optional[str],
        passengers: int
    ):
        """Fill in the Google Flights search form using keyboard input"""
        try:
            # Wait for page to load
            self.page.wait_for_timeout(2000)
            
            # Try to find and click origin field
            origin_selectors = [
                '[data-placeholder="Where from?"]',
                '[aria-label*="Where from"]',
                'input[aria-label*="origin"]',
                '.e5F5td input',
            ]
            
            origin_clicked = False
            for selector in origin_selectors:
                try:
                    elem = self.page.locator(selector).first
                    if elem.is_visible(timeout=1000):
                        elem.click()
                        origin_clicked = True
                        break
                except Exception:
                    continue
            
            if origin_clicked:
                self.page.wait_for_timeout(500)
                # Clear existing and type new
                self.page.keyboard.press('Control+a')
                self.page.keyboard.type(origin, delay=50)
                self.page.wait_for_timeout(800)
                # Select first suggestion
                self.page.keyboard.press('ArrowDown')
                self.page.keyboard.press('Enter')
                self.page.wait_for_timeout(500)
            
            # Fill destination
            dest_selectors = [
                '[data-placeholder="Where to?"]',
                '[aria-label*="Where to"]',
                'input[aria-label*="destination"]',
            ]
            
            for selector in dest_selectors:
                try:
                    elem = self.page.locator(selector).first
                    if elem.is_visible(timeout=1000):
                        elem.click()
                        self.page.wait_for_timeout(500)
                        self.page.keyboard.press('Control+a')
                        self.page.keyboard.type(destination, delay=50)
                        self.page.wait_for_timeout(800)
                        self.page.keyboard.press('ArrowDown')
                        self.page.keyboard.press('Enter')
                        self.page.wait_for_timeout(500)
                        break
                except Exception:
                    continue
            
            # Click search/done button
            self.page.wait_for_timeout(500)
            search_selectors = [
                'button:has-text("Search")',
                'button:has-text("Done")',
                'button:has-text("Explore")',
                'button[aria-label*="Search"]',
            ]
            
            for selector in search_selectors:
                try:
                    btn = self.page.locator(selector).first
                    if btn.is_visible(timeout=1000):
                        btn.click()
                        break
                except Exception:
                    continue
            
            # Wait for results to load
            self.page.wait_for_timeout(4000)
            
        except Exception as e:
            print(f"  ⚠️ Form fill error: {e}")
            # Try URL-based navigation as fallback
            url = self._build_search_url(origin, destination, departure_date, return_date, passengers)
            self.page.goto(url, wait_until='domcontentloaded')
            self._handle_consent()
            self.page.wait_for_timeout(4000)
    
    def _extract_price_insights(self) -> Optional[PriceInsights]:
        """Extract price insights from the page"""
        insights = PriceInsights()
        
        try:
            # Look for price level indicator
            # "Prices are currently low/typical/high"
            price_text = self.page.locator('text=/Prices are currently/i').first
            if price_text.is_visible(timeout=2000):
                text = price_text.text_content().lower()
                if 'low' in text:
                    insights.price_level = 'low'
                elif 'high' in text:
                    insights.price_level = 'high'
                else:
                    insights.price_level = 'typical'
            
            # Look for typical price range
            # Usually shows as "Typical: $X – $Y"
            typical_text = self.page.locator('text=/Typical.*[0-9]+.*–.*[0-9]+/i').first
            if typical_text.is_visible(timeout=1000):
                text = typical_text.text_content()
                # Extract numbers
                numbers = re.findall(r'[\d,]+', text.replace(',', ''))
                if len(numbers) >= 2:
                    insights.typical_price_range = (int(numbers[0]), int(numbers[1]))
            
            # Get lowest price from first flight
            price_elements = self.page.locator('[data-gs], .YMlIz').all()
            prices = []
            for elem in price_elements[:10]:
                try:
                    text = elem.text_content()
                    # Extract price number
                    match = re.search(r'[\d,]+', text.replace(',', ''))
                    if match:
                        prices.append(int(match.group()))
                except Exception:
                    continue
            
            if prices:
                insights.lowest_price = min(prices)
            
            return insights
            
        except Exception as e:
            print(f"  ⚠️ Price insights extraction: {e}")
            return None
    
    def _extract_flights(self) -> List[FlightResult]:
        """
        Extract flight results - uses JavaScript extraction as primary method.
        JS extraction is faster and more reliable than Playwright selectors.
        """
        # Always use JS extraction as primary - it's more reliable
        print("  🔧 Using JavaScript extraction...")
        flights = self._extract_flights_via_js()
        
        if flights:
            print(f"  ✅ Extracted {len(flights)} valid flights")
            return flights
        
        # Fallback to Playwright selectors only if JS fails
        print("  ⚠️ JS extraction failed, trying Playwright selectors...")
        return self._extract_flights_playwright_fallback()
    
    def _extract_flights_playwright_fallback(self) -> List[FlightResult]:
        """Fallback extraction using Playwright selectors (slower but works if JS fails)"""
        flights = []
        
        try:
            primary_selectors = [
                'div.pI9Wbc',
                'div[role="listitem"]',
                'li.pIav2d',
            ]
            
            flight_cards = []
            for selector in primary_selectors:
                try:
                    cards = self.page.locator(selector).all()
                    if cards and len(cards) > 0:
                        flight_cards = cards
                        print(f"  📦 Found {len(cards)} flight cards with: {selector}")
                        break
                except Exception:
                    continue
            
            for i, card in enumerate(flight_cards[:20]):
                try:
                    flight = self._parse_flight_card_v2(card, is_best=(i < 3))
                    # Only accept flights with realistic prices (>= 50 PLN)
                    if flight and flight.price >= 50:
                        flights.append(flight)
                except Exception as e:
                    continue
            
            for i, flight in enumerate(flights[:3]):
                flight.is_best = True
                
        except Exception as e:
            print(f"  ⚠️ Playwright extraction error: {e}")
        
        return flights
    
    def _parse_flight_card_v2(self, card, is_best: bool = False) -> Optional[FlightResult]:
        """Parse flight card using verified 2024/2025 selectors"""
        try:
            # Get inner HTML for detailed parsing
            card_html = card.inner_html()
            card_text = card.text_content()
            
            # Skip if too short
            if len(card_text) < 30:
                return None
            
            # === PRICE (from aria-label or .YMlS1d span) ===
            price = 0
            currency = "PLN"
            
            # Method 1: aria-label with price (most reliable)
            try:
                price_elem = card.locator('span[role="text"][aria-label]').first
                aria_label = price_elem.get_attribute('aria-label') or ""
                # Parse "206 US dollars" or "927 Polish złoty"
                price_match = re.search(r'(\d+(?:,\d{3})*)', aria_label)
                if price_match:
                    price = float(price_match.group(1).replace(',', ''))
                if 'dollar' in aria_label.lower():
                    currency = "USD"
                elif 'złot' in aria_label.lower() or 'pln' in aria_label.lower():
                    currency = "PLN"
                elif 'euro' in aria_label.lower():
                    currency = "EUR"
            except Exception:
                pass
            
            # Method 2: Fallback to .YMlS1d or .BVY79c
            if price == 0:
                try:
                    price_selectors = ['.YMlS1d span', '.BVY79c', '.hXU5Ud']
                    for sel in price_selectors:
                        try:
                            elem = card.locator(sel).first
                            if elem.is_visible(timeout=100):
                                text = elem.text_content()
                                match = re.search(r'[\$€]?\s*(\d+(?:,\d{3})*)', text)
                                if match:
                                    price = float(match.group(1).replace(',', ''))
                                    if '$' in text:
                                        currency = "USD"
                                    elif '€' in text:
                                        currency = "EUR"
                                    break
                        except Exception:
                            continue
                except Exception:
                    pass
            
            # Method 3: Regex from full text
            if price == 0:
                price_patterns = [
                    r'(\d{2,4})\s*(?:PLN|zł|USD|\$|EUR|€)',
                    r'(?:PLN|zł|USD|\$|EUR|€)\s*(\d{2,4})',
                ]
                for pattern in price_patterns:
                    match = re.search(pattern, card_text)
                    if match:
                        price = float(match.group(1))
                        break
            
            # === AIRLINE (try multiple methods) ===
            airline = "Unknown"
            
            # Method 1: Direct selector
            airline_selectors = ['.s6B90c span', '.Ak5kof span', 'span.sSHqwe']
            for sel in airline_selectors:
                try:
                    elem = card.locator(sel).first
                    if elem.is_visible(timeout=50):
                        airline = elem.text_content().strip()
                        if airline and airline != "":
                            break
                except Exception:
                    continue
            
            # Method 2: Find first span with airline-like text
            if airline == "Unknown" or not airline:
                try:
                    all_spans = card.locator('span').all()
                    for span in all_spans[:20]:
                        try:
                            text = span.text_content().strip()
                            # Check if it's an airline name
                            airline_check = re.search(
                                r'^(Ryanair|Wizz Air|LOT|Lufthansa|easyJet|KLM|Air France|'
                                r'British Airways|Swiss|Austrian|SAS|Norwegian|Vueling|Iberia|'
                                r'TAP|Eurowings|Transavia|Finnair|Brussels|ITA|Aegean|United|'
                                r'Delta|American|Turkish|Emirates|Qatar|Iberia Express|'
                                r'Air Europa|SWISS)$',
                                text, re.IGNORECASE
                            )
                            if airline_check:
                                airline = airline_check.group(1)
                                break
                        except Exception:
                            continue
                except Exception:
                    pass
            
            # Method 3: Regex from full card text
            if airline == "Unknown" or not airline:
                airline_patterns = [
                    r'(Ryanair|Wizz Air|LOT Polish|LOT|Lufthansa|easyJet|KLM|Air France|'
                    r'British Airways|Swiss|Austrian|SAS|Norwegian|Vueling|Iberia Express|'
                    r'Iberia|TAP Portugal|TAP|Eurowings|Transavia|Finnair|Brussels Airlines|'
                    r'ITA Airways|Aegean|United|Delta|American Airlines|American|'
                    r'Turkish Airlines|Emirates|Qatar Airways|Air Europa|SWISS)',
                ]
                for pattern in airline_patterns:
                    match = re.search(pattern, card_text, re.IGNORECASE)
                    if match:
                        airline = match.group(1)
                        break
            
            # === TIMES (try multiple methods) ===
            departure_time = ""
            arrival_time = ""
            
            # Method 1: Known time selectors  
            time_selectors = ['.mv939c', '.zxVSec', 'span.sJRsCb']
            for sel in time_selectors:
                try:
                    elems = card.locator(sel).all()
                    if len(elems) >= 2:
                        departure_time = elems[0].text_content().strip()
                        arrival_time = elems[1].text_content().strip()
                        if departure_time and arrival_time:
                            break
                except Exception:
                    continue
            
            # Method 2: Regex for time patterns (including AM/PM)
            if not departure_time:
                time_pattern = r'\b(\d{1,2}:\d{2}(?:\s*[AP]M)?)\b'
                times = re.findall(time_pattern, card_text, re.IGNORECASE)
                if len(times) >= 2:
                    departure_time = times[0]
                    arrival_time = times[1]
            
            duration = ""
            duration_match = re.search(r'(\d+)\s*hr?\s*(\d+)?\s*min?', card_text, re.IGNORECASE)
            if duration_match:
                hours = duration_match.group(1)
                mins = duration_match.group(2) or "0"
                duration = f"{hours}h {mins}m"
            
            # === STOPS ===
            stops = 0
            if 'nonstop' in card_text.lower() or 'direct' in card_text.lower():
                stops = 0
            elif '1 stop' in card_text.lower():
                stops = 1
            elif '2 stop' in card_text.lower():
                stops = 2
            else:
                stop_match = re.search(r'(\d+)\s*stop', card_text, re.IGNORECASE)
                if stop_match:
                    stops = int(stop_match.group(1))
            
            return FlightResult(
                airline=airline,
                price=price,
                currency=currency,
                departure_time=departure_time,
                arrival_time=arrival_time,
                duration=duration,
                stops=stops,
                is_best=is_best
            )
            
        except Exception as e:
            return None
    
    def _extract_flights_via_js(self) -> List[FlightResult]:
        """
        Extract flights using comprehensive JavaScript for maximum reliability.
        This is the primary extraction method - works like SerpAPI.
        """
        flights = []
        
        try:
            # Comprehensive JavaScript extraction
            js_result = self.page.evaluate("""
                () => {
                    const flights = [];
                    
                    // Known airlines for matching
                    const AIRLINES = [
                        'Ryanair', 'Wizz Air', 'LOT Polish Airlines', 'LOT', 'Lufthansa', 
                        'easyJet', 'KLM', 'Air France', 'British Airways', 'Swiss', 'SWISS',
                        'Austrian', 'SAS', 'Norwegian', 'Vueling', 'Iberia Express', 'Iberia',
                        'TAP Portugal', 'TAP Air Portugal', 'TAP', 'Eurowings', 'Transavia',
                        'Finnair', 'Brussels Airlines', 'ITA Airways', 'Aegean', 'United',
                        'Delta', 'American Airlines', 'American', 'Turkish Airlines',
                        'Emirates', 'Qatar Airways', 'Air Europa', 'Flyr', 'SunExpress',
                        'Pegasus', 'Norwegian Air', 'Aer Lingus', 'KLM Royal Dutch Airlines'
                    ];
                    
                    // Find all list items that could be flights
                    const listItems = document.querySelectorAll('li, div[role="listitem"]');
                    
                    listItems.forEach((item, idx) => {
                        const text = item.innerText || '';
                        
                        // Skip if too short or doesn't look like a flight
                        if (text.length < 50) return;
                        if (!text.match(/\\d{1,2}:\\d{2}/) && !text.match(/\\d{1,2}\\s*(hr|min)/i)) return;
                        
                        // === EXTRACT PRICE ===
                        let price = 0;
                        let currency = 'PLN';
                        
                        // Method 1: Look for span with aria-label containing "zlotys" or "dollars"
                        const priceSpans = item.querySelectorAll('span[role="text"]');
                        for (const span of priceSpans) {
                            const ariaLabel = span.getAttribute('aria-label') || '';
                            // Check if aria-label contains currency info
                            if (ariaLabel.includes('zlot') || ariaLabel.includes('dollar') || ariaLabel.includes('euro')) {
                                const priceMatch = ariaLabel.match(/(\d+(?:,\d{3})*)/);
                                if (priceMatch) {
                                    price = parseInt(priceMatch[1].replace(/,/g, ''));
                                }
                                if (ariaLabel.toLowerCase().includes('dollar')) currency = 'USD';
                                else if (ariaLabel.toLowerCase().includes('zlot')) currency = 'PLN';
                                else if (ariaLabel.toLowerCase().includes('euro')) currency = 'EUR';
                                break;
                            }
                        }
                        
                        // Method 2: Look for "PLN" text pattern in spans
                        if (price === 0) {
                            for (const span of priceSpans) {
                                const text = span.textContent || '';
                                // Match "PLN 330" or "PLN\u00a0330" (non-breaking space)
                                const plnMatch = text.match(/PLN[\s\u00a0]+(\d+(?:,\d{3})*)/);
                                if (plnMatch) {
                                    price = parseInt(plnMatch[1].replace(/,/g, ''));
                                    currency = 'PLN';
                                    break;
                                }
                            }
                        }
                        
                        // Skip if no valid price found (must be >= 50 to be realistic)
                        if (price === 0 || price < 50) return;
                        
                        // === EXTRACT AIRLINE ===
                        let airline = 'Unknown';
                        
                        // Try to find airline in text
                        for (const name of AIRLINES) {
                            if (text.includes(name)) {
                                airline = name;
                                break;
                            }
                        }
                        
                        // Alternative: look for image with airline logo
                        if (airline === 'Unknown') {
                            const img = item.querySelector('img[alt]');
                            if (img) {
                                const alt = img.getAttribute('alt') || '';
                                for (const name of AIRLINES) {
                                    if (alt.includes(name)) {
                                        airline = name;
                                        break;
                                    }
                                }
                            }
                        }
                        
                        // === EXTRACT TIMES ===
                        let departure = '';
                        let arrival = '';
                        
                        // Find all time patterns (HH:MM with optional AM/PM)
                        const timeMatches = text.match(/\\b(\\d{1,2}:\\d{2}(?:\\s*[AP]M)?)\\b/gi) || [];
                        if (timeMatches.length >= 2) {
                            departure = timeMatches[0];
                            arrival = timeMatches[1];
                        }
                        
                        // === EXTRACT DURATION ===
                        let duration = '';
                        const durationMatch = text.match(/(\\d+)\\s*hr(?:\\s*(\\d+)\\s*min)?|(\\d+)\\s*h(?:\\s*(\\d+)\\s*m)?/i);
                        if (durationMatch) {
                            const hours = durationMatch[1] || durationMatch[3] || '0';
                            const mins = durationMatch[2] || durationMatch[4] || '0';
                            duration = `${hours}h ${mins}m`;
                        }
                        
                        // === EXTRACT STOPS ===
                        let stops = 0;
                        if (/nonstop|direct/i.test(text)) {
                            stops = 0;
                        } else if (/1\\s*stop/i.test(text)) {
                            stops = 1;
                        } else if (/2\\s*stop/i.test(text)) {
                            stops = 2;
                        } else if (/3\\s*stop/i.test(text)) {
                            stops = 3;
                        }
                        
                        // === EXTRACT LAYOVER INFO ===
                        let layover = '';
                        const layoverMatch = text.match(/(\\d+)\\s*hr\\s*(\\d+)?\\s*min\\s*(?:in|at)\\s+([A-Z]{3})/i);
                        if (layoverMatch) {
                            layover = `${layoverMatch[1]}h${layoverMatch[2] || '0'}m in ${layoverMatch[3]}`;
                        }
                        
                        // Add to results
                        flights.push({
                            airline: airline,
                            price: price,
                            currency: currency,
                            departure_time: departure,
                            arrival_time: arrival,
                            duration: duration,
                            stops: stops,
                            layover: layover,
                            is_best: flights.length < 3
                        });
                    });
                    
                    // Remove duplicates based on airline + price + times
                    const seen = new Set();
                    return flights.filter(f => {
                        const key = `${f.airline}-${f.price}-${f.departure_time}`;
                        if (seen.has(key)) return false;
                        seen.add(key);
                        return true;
                    });
                }
            """)
            
            if js_result:
                for f in js_result:
                    flights.append(FlightResult(
                        airline=f.get('airline', 'Unknown'),
                        price=float(f.get('price', 0)),
                        currency=f.get('currency', 'PLN'),
                        departure_time=f.get('departure_time', ''),
                        arrival_time=f.get('arrival_time', ''),
                        duration=f.get('duration', ''),
                        stops=f.get('stops', 0),
                        is_best=f.get('is_best', False)
                    ))
                
                print(f"  ✅ JS extraction found {len(flights)} flights")
                
        except Exception as e:
            print(f"  ⚠️ JS extraction error: {e}")
        
        return flights
    
    def _extract_flights_from_text(self, page_text: str) -> List[FlightResult]:
        """Fallback: extract flights from raw page text using regex"""
        flights = []
        
        # Find price patterns with PLN
        price_pattern = r'(\d{2,4})\s*(?:PLN|zł)'
        prices = re.findall(price_pattern, page_text)
        
        # Find airline names
        airline_pattern = r'(Ryanair|Wizz Air|LOT|Lufthansa|easyJet|KLM|Air France)'
        airlines = re.findall(airline_pattern, page_text, re.IGNORECASE)
        
        # Find times
        time_pattern = r'\b(\d{1,2}:\d{2})\b'
        times = re.findall(time_pattern, page_text)
        
        # Create flights from found data
        for i, price in enumerate(prices[:10]):
            airline = airlines[i] if i < len(airlines) else "Unknown"
            dep_time = times[i*2] if i*2 < len(times) else ""
            arr_time = times[i*2+1] if i*2+1 < len(times) else ""
            
            flights.append(FlightResult(
                airline=airline,
                price=float(price),
                currency="PLN",
                departure_time=dep_time,
                arrival_time=arr_time,
                is_best=(i < 3)
            ))
        
        return flights
    
    def _parse_flight_card(self, card, is_best: bool = False) -> Optional[FlightResult]:
        """Parse a single flight card element"""
        try:
            text = card.text_content()
            
            # Skip if too short or no price indicator
            if len(text) < 20:
                return None
            
            # Extract price (look for PLN/zł with numbers >= 100)
            price = 0
            
            # Pattern 1: Currency symbol with price (e.g., "PLN 927" or "927 PLN")
            price_patterns = [
                r'(\d{3,5})\s*PLN',
                r'PLN\s*(\d{3,5})',
                r'(\d{3,5})\s*zł',
                r'zł\s*(\d{3,5})',
                r'(\d[\d\s,]*)\s*PLN',
            ]
            
            for pattern in price_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    price_str = match.group(1).replace(' ', '').replace(',', '').replace('\xa0', '')
                    try:
                        price = float(price_str)
                        if price >= 50:  # Minimum realistic flight price
                            break
                    except ValueError:
                        continue
            
            # If still no price, look for numbers in typical price range (100-5000)
            if price == 0:
                numbers = re.findall(r'\b(\d{3,4})\b', text)
                # Filter to realistic prices
                valid_prices = [int(n) for n in numbers if 100 <= int(n) <= 5000]
                if valid_prices:
                    price = float(min(valid_prices))  # Take lowest as likely price
            
            # Extract airline
            airline = "Unknown"
            airline_patterns = [
                r'(Ryanair|Wizz Air|LOT|Lufthansa|easyJet|KLM|Air France|British Airways|'
                r'Swiss|Austrian|SAS|Norwegian|Vueling|Iberia|TAP|Eurowings|Transavia|'
                r'Finnair|Brussels Airlines|ITA Airways|Aegean)',
            ]
            for pattern in airline_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    airline = match.group(1)
                    break
            
            # Extract times (HH:MM format)
            times = re.findall(r'\b(\d{1,2}:\d{2})\b', text)
            departure_time = times[0] if len(times) > 0 else ""
            arrival_time = times[1] if len(times) > 1 else ""
            
            # Extract duration
            duration = ""
            duration_match = re.search(r'(\d+)\s*hr?\s*(\d+)?\s*min?', text, re.IGNORECASE)
            if duration_match:
                hours = duration_match.group(1)
                mins = duration_match.group(2) or "0"
                duration = f"{hours}h {mins}m"
            
            # Extract stops
            stops = 0
            if 'nonstop' in text.lower() or 'direct' in text.lower() or 'bezpośredni' in text.lower():
                stops = 0
            elif '1 stop' in text.lower() or '1 przesiadka' in text.lower():
                stops = 1
            elif '2 stop' in text.lower() or '2 przesiadki' in text.lower():
                stops = 2
            else:
                stop_match = re.search(r'(\d+)\s*stop', text, re.IGNORECASE)
                if stop_match:
                    stops = int(stop_match.group(1))
            
            return FlightResult(
                airline=airline,
                price=price,
                currency="PLN",
                departure_time=departure_time,
                arrival_time=arrival_time,
                duration=duration,
                stops=stops,
                is_best=is_best
            )
            
        except Exception as e:
            return None
    
    @property
    def request_count(self) -> int:
        return self._request_count


def test_scraper():
    """Test the Google Flights scraper"""
    print("=" * 60)
    print("🧪 Google Flights Playwright Scraper Test")
    print("=" * 60)
    
    with GoogleFlightsScraper(headless=False, slow_mo=100) as scraper:
        result = scraper.search_flights(
            origin="WAW",
            destination="BCN",
            departure_date="2026-02-15",
            return_date="2026-02-22"
        )
        
        print("\n=== Results ===")
        
        if result.error:
            print(f"Error: {result.error}")
            return
        
        if result.price_insights:
            print(f"Price Level: {result.price_insights.price_level}")
            print(f"Typical Range: {result.price_insights.typical_price_range}")
            print(f"Lowest Price: {result.price_insights.lowest_price}")
        
        print(f"\nFound {len(result.flights)} flights:")
        for i, flight in enumerate(result.flights[:5], 1):
            print(f"\n{i}. {flight.airline}")
            print(f"   Price: {flight.price} {flight.currency}")
            print(f"   Time: {flight.departure_time} → {flight.arrival_time}")
            print(f"   Duration: {flight.duration}")
            print(f"   Stops: {flight.stops}")
            print(f"   Best: {flight.is_best}")


if __name__ == "__main__":
    test_scraper()
