"""
Fly4free.pl Scraper

Scrapes Polish flight deals from fly4free.pl.
Returns structured deal data with prices, routes, and links.

Usage:
    from scraper.fly4free import Fly4freeScraper
    
    scraper = Fly4freeScraper()
    deals = scraper.get_deals()
"""

import asyncio
import re
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime


@dataclass
class Fly4freeDeal:
    """A flight deal from Fly4free"""
    title: str
    route: str  # e.g., "Malta z Warszawy"
    price: float
    currency: str = "PLN"
    link: str = ""
    source: str = "fly4free"
    scraped_at: str = ""
    
    # Parsed fields
    origin: str = ""
    destination: str = ""


@dataclass
class ForumThread:
    """A forum thread from Fly4free"""
    title: str
    link: str
    author: str = ""
    replies: int = 0
    views: int = 0
    last_post: str = ""
    source: str = "fly4free_forum"
    scraped_at: str = ""


@dataclass
class ParsedDeal:
    """A parsed deal from forum post title"""
    title: str
    forum_link: str
    airline_codes: List[str]  # ['FR', 'W6']
    airline_names: List[str]  # ['Ryanair', 'Wizz Air']
    origin: str = ""          # IATA code
    destination: str = ""     # IATA code or name
    route: List[str] = None   # Multi-city: ['KTW', 'FUE', 'KRK']
    price: float = 0
    currency: str = "PLN"
    dates: str = ""           # e.g., "styczeń 2026"
    booking_urls: List[str] = None  # Generated booking links
    google_flights_url: str = ""
    verified: bool = False
    verified_price: float = 0
    
    def __post_init__(self):
        if self.route is None:
            self.route = []
        if self.booking_urls is None:
            self.booking_urls = []


# Airline code to name mapping
AIRLINE_CODES = {
    'FR': 'Ryanair',
    'W6': 'Wizz Air',
    'U2': 'easyJet',
    'LO': 'LOT',
    'LH': 'Lufthansa',
    'VY': 'Vueling',
    'PC': 'Pegasus',
    'HV': 'Transavia',
    'D8': 'Norwegian',
    'SK': 'SAS',
    'AY': 'Finnair',
    'OS': 'Austrian',
    'SN': 'Brussels Airlines',
    'IB': 'Iberia',
    'AZ': 'ITA Airways',
    'EW': 'Eurowings',
    'TP': 'TAP Portugal',
    'AF': 'Air France',
    'KL': 'KLM',
    'BA': 'British Airways',
    'XC': 'Corendon',
    'VF': 'Ajet',
}


class Fly4freeScraper:
    """Scraper for fly4free.pl flight deals and forum"""
    
    BASE_URL = "https://www.fly4free.pl/"
    FORUM_URL = "https://www.fly4free.pl/forum/linie-niskokosztowe-easyjet-ryanair-wizz-air-i-inne,forum,231"
    
    def __init__(self):
        self.deals: List[Fly4freeDeal] = []
        self.forum_threads: List[ForumThread] = []
        self.parsed_deals: List[ParsedDeal] = []
    
    def parse_forum_title(self, title: str, forum_link: str = "") -> Optional[ParsedDeal]:
        """
        Parse a forum post title to extract deal information.
        
        Examples:
            "[FR] KRK-RVN-KRK 347 zł (styczeń)" -> origin=KRK, route=[KRK,RVN,KRK], price=347
            "[W6,FR] KTW-FUE-KRK 350 PLN" -> airlines=[W6,FR], route=[KTW,FUE,KRK]
            "[W6] Armenia z Radomia 317 zł" -> origin=RDO, destination=Armenia
        """
        # Extract airline codes from [XX] or [XX,YY] prefix
        airline_match = re.match(r'\[([A-Z0-9,\s+]+)\]', title)
        if not airline_match:
            return None
        
        codes_str = airline_match.group(1)
        airline_codes = [c.strip() for c in re.split(r'[,\s+]+', codes_str) if c.strip()]
        airline_names = [AIRLINE_CODES.get(c, c) for c in airline_codes]
        
        # Extract price
        price = 0
        currency = "PLN"
        price_match = re.search(r'(\d+)\s*(PLN|zł|EUR)', title, re.IGNORECASE)
        if price_match:
            price = float(price_match.group(1))
            currency = "EUR" if "EUR" in price_match.group(2).upper() else "PLN"
        
        # Extract route (IATA codes separated by -)
        # Pattern: ABC-DEF or ABC-DEF-GHI or ABC-*-DEF (with stopover)
        route_match = re.search(r'([A-Z]{3}(?:\s*[-*]\s*[A-Z]{3})+)', title)
        route = []
        origin = ""
        destination = ""
        
        if route_match:
            route_str = route_match.group(1)
            route = [code.strip() for code in re.split(r'[-*]+', route_str) if code.strip()]
            if route:
                origin = route[0]
                # Destination is the furthest point (middle for round-trip)
                if len(route) >= 3 and route[0] == route[-1]:
                    # Round trip: KRK-RVN-KRK -> destination is RVN
                    destination = route[len(route)//2]
                else:
                    destination = route[-1]
        else:
            # Try "destination z origin" pattern (Polish)
            polish_match = re.search(r'(.+?)\s+z\s+(\w+)', title)
            if polish_match:
                destination = polish_match.group(1).strip()
                origin_city = polish_match.group(2).strip().lower()
                # Map Polish city names to IATA
                city_map = {
                    'warszawy': 'WAW', 'krakowa': 'KRK', 'gdańska': 'GDN',
                    'wrocławia': 'WRO', 'poznania': 'POZ', 'katowic': 'KTW',
                    'radomia': 'RDO', 'łodzi': 'LCJ', 'szczecina': 'SZZ',
                    'polski': 'PL'
                }
                origin = city_map.get(origin_city, origin_city.upper()[:3])
        
        # Extract dates if present
        dates = ""
        date_match = re.search(r'\(([^)]+)\)', title)
        if date_match:
            dates = date_match.group(1)
        
        # Create parsed deal
        deal = ParsedDeal(
            title=title,
            forum_link=forum_link,
            airline_codes=airline_codes,
            airline_names=airline_names,
            origin=origin,
            destination=destination,
            route=route,
            price=price,
            currency=currency,
            dates=dates
        )
        
        # Generate booking URLs
        deal.booking_urls = self.generate_booking_urls(deal)
        deal.google_flights_url = self.generate_google_flights_url(deal)
        
        return deal
    
    def generate_booking_urls(self, deal: ParsedDeal) -> List[str]:
        """Generate booking URLs for airlines in the deal"""
        urls = []
        origin = deal.origin
        dest = deal.destination if len(deal.destination) == 3 else ""
        
        if not origin or not dest:
            return urls
        
        for code in deal.airline_codes:
            if code == 'FR':  # Ryanair
                urls.append(f"https://www.ryanair.com/pl/pl/trip/flights/select?adults=1&origin={origin}&destination={dest}")
            elif code == 'W6':  # Wizz Air
                urls.append(f"https://wizzair.com/pl-pl#/booking/select-flight/{origin}/{dest}")
            elif code == 'U2':  # easyJet
                urls.append(f"https://www.easyjet.com/pl/cheap-flights/{origin}-to-{dest}")
            elif code == 'VY':  # Vueling
                urls.append(f"https://www.vueling.com/pl/rezerwuj-lot?origin={origin}&destination={dest}")
        
        return urls
    
    def generate_google_flights_url(self, deal: ParsedDeal) -> str:
        """Generate Google Flights search URL"""
        if deal.route and len(deal.route) >= 2:
            origin = deal.route[0]
            dest = deal.route[1] if len(deal.route) > 1 else ""
            return f"https://www.google.com/travel/flights?q=flights+from+{origin}+to+{dest}&curr=PLN"
        elif deal.origin:
            return f"https://www.google.com/travel/flights?q=flights+from+{deal.origin}&curr=PLN"
        return ""
    
    async def _extract_booking_links_from_thread(self, thread_url: str) -> List[str]:
        """
        Visit a forum thread and extract any airline booking links.
        
        Returns list of booking URLs found (Ryanair, Wizz Air, easyJet, etc.)
        """
        from playwright.async_api import async_playwright
        
        booking_links = []
        
        # Airline domains to look for
        airline_domains = [
            'ryanair.com',
            'wizzair.com', 
            'easyjet.com',
            'vueling.com',
            'lot.com',
            'transavia.com',
            'pegasus.com',
            'corendon'
        ]
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
            )
            page = await context.new_page()
            
            try:
                await page.goto(thread_url, timeout=30000)
                await page.wait_for_timeout(2000)
                
                # Extract links from post content
                links_data = await page.evaluate("""
                    (domains) => {
                        const links = [];
                        const postLinks = document.querySelectorAll('.content a, .postbody a, .post a');
                        
                        postLinks.forEach(a => {
                            const href = a.href || '';
                            // Check if link contains any airline domain
                            if (domains.some(domain => href.includes(domain))) {
                                links.push(href);
                            }
                        });
                        
                        return [...new Set(links)]; // Deduplicate
                    }
                """, airline_domains)
                
                booking_links = links_data
                
            except Exception as e:
                pass  # Silent fail - we'll use generated URLs
            
            finally:
                await browser.close()
        
        return booking_links
    
    def extract_booking_links(self, thread_url: str) -> List[str]:
        """Synchronous wrapper for extracting booking links"""
        return asyncio.run(self._extract_booking_links_from_thread(thread_url))
    
    async def _scrape_deals(self, max_deals: int = 20) -> List[Fly4freeDeal]:
        """Scrape deals from fly4free.pl using Playwright"""
        from playwright.async_api import async_playwright
        
        deals = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
            )
            page = await context.new_page()
            
            try:
                await page.goto(self.BASE_URL, timeout=30000)
                
                # Accept cookies if present
                try:
                    cookie_btn = page.locator('button:has-text("ZGADZAM"), button:has-text("Zgadzam")')
                    if await cookie_btn.first.is_visible(timeout=3000):
                        await cookie_btn.first.click()
                        await page.wait_for_timeout(1000)
                except:
                    pass
                
                await page.wait_for_timeout(3000)
                
                # Extract deals using discovered selectors
                deals_data = await page.evaluate("""
                    () => {
                        const deals = [];
                        document.querySelectorAll('a.offer').forEach(offer => {
                            const title = offer.querySelector('h2')?.innerText?.trim() || '';
                            const spans = offer.querySelectorAll('div > span');
                            let route = '';
                            let price = '';
                            
                            spans.forEach(span => {
                                const text = span.innerText?.trim() || '';
                                if (text.includes('PLN') || /^\\d+\\s*(PLN|zł)?$/.test(text)) {
                                    price = text;
                                } else if (text.length > 3 && !text.includes('PLN')) {
                                    route = text;
                                }
                            });
                            
                            const link = offer.href || '';
                            
                            if (title && (price || route)) {
                                deals.push({ title, route, price, link });
                            }
                        });
                        return deals;
                    }
                """)
                
                # Parse into Deal objects
                for d in deals_data[:max_deals]:
                    # Extract price number
                    price_match = re.search(r'(\d+)', d.get('price', '0'))
                    price = float(price_match.group(1)) if price_match else 0
                    
                    # Parse route to extract origin/destination
                    route = d.get('route', '')
                    origin, destination = self._parse_route(route)
                    
                    deal = Fly4freeDeal(
                        title=d.get('title', ''),
                        route=route,
                        price=price,
                        currency='PLN',
                        link=d.get('link', ''),
                        scraped_at=datetime.now().isoformat(),
                        origin=origin,
                        destination=destination
                    )
                    deals.append(deal)
                
            except Exception as e:
                print(f"Error scraping fly4free: {e}")
            
            finally:
                await browser.close()
        
        return deals
    
    def _parse_route(self, route: str) -> tuple:
        """
        Parse route string like "Malta z Warszawy" -> ("WAW", "Malta")
        """
        # Polish city -> IATA mapping
        city_to_iata = {
            'warszawy': 'WAW', 'warszawa': 'WAW',
            'krakowa': 'KRK', 'kraków': 'KRK', 'krakow': 'KRK',
            'gdańska': 'GDN', 'gdansk': 'GDN',
            'wrocławia': 'WRO', 'wroclaw': 'WRO',
            'poznania': 'POZ', 'poznan': 'POZ',
            'katowic': 'KTW', 'katowice': 'KTW',
            'łodzi': 'LCJ', 'lodz': 'LCJ',
            'szczecina': 'SZZ', 'szczecin': 'SZZ',
            'polski': 'PL', 'polska': 'PL',  # Generic "from Poland"
        }
        
        route_lower = route.lower()
        origin = ""
        destination = ""
        
        # Find origin city
        for city, iata in city_to_iata.items():
            if city in route_lower:
                origin = iata
                break
        
        # Destination is usually before "z" (from)
        if ' z ' in route_lower:
            dest_part = route_lower.split(' z ')[0].strip()
            destination = dest_part.title()
        else:
            destination = route.split()[0] if route else ""
        
        return (origin or "PL", destination)
    
    def get_deals(self, max_deals: int = 20) -> List[Fly4freeDeal]:
        """Get deals synchronously"""
        self.deals = asyncio.run(self._scrape_deals(max_deals))
        return self.deals
    
    async def _scrape_forum(self, max_threads: int = 20) -> List[ForumThread]:
        """Scrape forum threads from fly4free.pl"""
        from playwright.async_api import async_playwright
        
        threads = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
            )
            page = await context.new_page()
            
            try:
                await page.goto(self.FORUM_URL, timeout=30000)
                
                # Close cookie banner
                try:
                    await page.evaluate("document.querySelector('.cookies__close.js-cookies-close')?.click()")
                except:
                    pass
                
                await page.wait_for_timeout(2000)
                
                # Extract forum threads - filter for deal posts only
                threads_data = await page.evaluate("""
                    () => {
                        const deals = [];
                        const links = document.querySelectorAll('a.topictitle');
                        
                        links.forEach(a => {
                            const title = a.innerText?.trim() || '';
                            const link = a.href || '';
                            
                            // Skip collective/pinned threads
                            const lowerTitle = title.toLowerCase();
                            if (lowerTitle.includes('zbiorczy') || 
                                lowerTitle.includes('regulamin') ||
                                lowerTitle.includes('konkurs') ||
                                lowerTitle.includes('zmiany w dziale')) {
                                return;
                            }
                            
                            // Include only deal posts (have [XX] prefix or price in PLN/zł)
                            const hasPricePattern = /\\d+\\s*(PLN|zł)/i.test(title);
                            const hasAirlinePrefix = /^\\[/.test(title);
                            
                            if (hasPricePattern || hasAirlinePrefix) {
                                deals.push({ title, link });
                            }
                        });
                        
                        return deals;
                    }
                """)
                
                # Parse into ForumThread objects
                for t in threads_data[:max_threads]:
                    thread = ForumThread(
                        title=t.get('title', ''),
                        link=t.get('link', ''),
                        scraped_at=datetime.now().isoformat()
                    )
                    threads.append(thread)
                
            except Exception as e:
                print(f"Error scraping forum: {e}")
            
            finally:
                await browser.close()
        
        return threads
    
    def get_forum_threads(self, max_threads: int = 20) -> List[ForumThread]:
        """Get forum threads synchronously"""
        self.forum_threads = asyncio.run(self._scrape_forum(max_threads))
        return self.forum_threads
    
    def print_deals(self):
        """Print deals in a nice format"""
        print("\n" + "=" * 70)
        print("🎫 FLY4FREE.PL - Najnowsze okazje")
        print("=" * 70)
        
        if not self.deals:
            print("Brak ofert.")
            return
        
        for i, deal in enumerate(self.deals, 1):
            print(f"\n{i}. {deal.title[:50]}...")
            print(f"   📍 {deal.route}")
            print(f"   💰 {deal.price:.0f} PLN")
            print(f"   🔗 {deal.link[:60]}...")
    
    def print_forum_threads(self):
        """Print forum threads in a nice format"""
        print("\n" + "=" * 70)
        print("💬 FLY4FREE FORUM - Najnowsze wątki")
        print("=" * 70)
        
        if not self.forum_threads:
            print("Brak wątków.")
            return
        
        for i, thread in enumerate(self.forum_threads, 1):
            print(f"\n{i}. {thread.title[:55]}...")
            print(f"   👤 {thread.author} | 💬 {thread.replies} odpowiedzi | 👁️ {thread.views} wyświetleń")
    
    def get_parsed_deals(self, max_threads: int = 20) -> List[ParsedDeal]:
        """
        Get forum threads and parse them into structured deals.
        Returns only successfully parsed deals with routes/prices.
        """
        # First get raw forum threads
        if not self.forum_threads:
            self.get_forum_threads(max_threads)
        
        # Parse each thread title
        self.parsed_deals = []
        for thread in self.forum_threads:
            parsed = self.parse_forum_title(thread.title, thread.link)
            if parsed and (parsed.price > 0 or parsed.route):
                self.parsed_deals.append(parsed)
        
        return self.parsed_deals
    
    def enrich_with_booking_links(self, max_enrich: int = 5) -> List[ParsedDeal]:
        """
        Visit each forum thread and extract actual booking links.
        Updates parsed_deals with links found in posts.
        
        If no links found in post, keeps generated URLs.
        """
        if not self.parsed_deals:
            self.get_parsed_deals()
        
        print(f"\n🔗 Extracting booking links from {min(max_enrich, len(self.parsed_deals))} forum posts...")
        
        for i, deal in enumerate(self.parsed_deals[:max_enrich]):
            if not deal.forum_link:
                continue
            
            print(f"  [{i+1}/{min(max_enrich, len(self.parsed_deals))}] {deal.title[:40]}...")
            
            try:
                extracted_links = self.extract_booking_links(deal.forum_link)
                
                if extracted_links:
                    # Replace generated URLs with actual ones from forum
                    deal.booking_urls = extracted_links
                    print(f"    ✅ Found {len(extracted_links)} booking link(s)")
                    for link in extracted_links[:3]:
                        # Show airline domain
                        if 'ryanair' in link:
                            print(f"       🟢 Ryanair: {link[:60]}...")
                        elif 'wizzair' in link:
                            print(f"       🟣 Wizz Air: {link[:60]}...")
                        else:
                            print(f"       🔵 {link[:60]}...")
                else:
                    print(f"    ➡️ No links in post, using generated URLs")
                    
            except Exception as e:
                print(f"    ❌ Error: {e}")
        
        return self.parsed_deals
    
    def _prepare_verification_params(self, deal: ParsedDeal) -> Optional[dict]:
        """
        Prepare parameters for flight search verification.
        Returns dict with params or None if deal is invalid.
        """
        from datetime import datetime, timedelta
        
        # Determine origin and destination from route
        origin = ""
        destination = ""
        is_round_trip = False
        is_multi_city = False
        
        if deal.route and len(deal.route) >= 2:
            origin = deal.route[0]
            
            if len(deal.route) == 3 and deal.route[0] == deal.route[2]:
                # Simple round-trip: A-B-A
                destination = deal.route[1]
                is_round_trip = True
            elif len(deal.route) == 2:
                # One-way: A-B
                destination = deal.route[1]
                is_round_trip = False
            elif len(deal.route) > 3:
                # Multi-city: A-B-C-D-A, verify first leg A→B
                destination = deal.route[1]
                is_multi_city = True
                is_round_trip = False
            else:
                # Default: A-B-C, just verify A→B
                destination = deal.route[1]
                is_round_trip = False
        else:
            origin = deal.origin
            destination = deal.destination
        
        # Skip if no valid IATA codes
        if not origin or len(origin) != 3:
            print(f"  ⏭️ Skipping: invalid origin '{origin}'")
            return None
        if not destination or len(destination) != 3:
            print(f"  ⏭️ Skipping: invalid destination '{destination}'")
            return None
        
        # Use dates from next month if not specified
        today = datetime.now()
        out_date = (today + timedelta(days=30)).strftime('%Y-%m-%d')
        ret_date = (today + timedelta(days=33)).strftime('%Y-%m-%d') if is_round_trip else None
        
        route_type = "🔄 R/T" if is_round_trip else ("🌍 Multi" if is_multi_city else "➡️ One-way")
        
        return {
            "origin": origin,
            "destination": destination,
            "date": out_date,
            "return_date": ret_date,
            "currency": deal.currency,
            "route_type": route_type,
            "is_multi_city": is_multi_city
        }

    def _process_verification_result(self, deal: ParsedDeal, result, params: dict) -> None:
        """
        Process verification result and update deal.
        """
        origin = params["origin"]
        destination = params["destination"]
        route_type = params["route_type"]
        is_multi_city = params["is_multi_city"]

        if result.flights and result.lowest_price > 0:
            deal.verified = True
            deal.verified_price = result.lowest_price
            
            # Check if forum price is still good
            price_diff = deal.verified_price - deal.price
            status = ""

            if is_multi_city:
                # For multi-city, just report what we found for first leg
                status = f"🔍 {route_type} {origin}→{destination}: {deal.verified_price:.0f} {deal.currency} (first leg)"
            elif price_diff <= 50:  # Within 50 PLN - good deal!
                status = f"✅ {route_type} {origin}→{destination}: {deal.verified_price:.0f} {deal.currency} (forum: {deal.price:.0f}) - VERIFIED!"
            elif price_diff <= 100:  # Within 100 PLN - still ok
                status = f"✓ {route_type} {origin}→{destination}: {deal.verified_price:.0f} {deal.currency} (forum: {deal.price:.0f})"
            else:
                status = f"⚠️ {route_type} {origin}→{destination}: {deal.verified_price:.0f} {deal.currency} (forum claimed: {deal.price:.0f})"

            # Add price insights if available
            if result.price_level and result.price_level != 'typical':
                status += f" [prices {result.price_level.upper()}]"

            print(f"  {status}")
        else:
            print(f"  ❌ {route_type} {origin}→{destination}: No flights found")

    def verify_deal(self, deal: ParsedDeal) -> ParsedDeal:
        """
        Verify a deal by checking current price on Google Flights.
        Updates deal.verified and deal.verified_price.
        """
        # Handle import for both module and standalone usage
        try:
            from scraper.unified_scraper import search_flights
        except ImportError:
            from unified_scraper import search_flights

        params = self._prepare_verification_params(deal)
        if not params:
            return deal

        # Extract params needed for search
        search_params = {k: v for k, v in params.items() if k in ['origin', 'destination', 'date', 'return_date', 'currency']}

        try:
            result = search_flights(**search_params)
            self._process_verification_result(deal, result, params)
                
        except Exception as e:
            print(f"  ❌ Error: {e}")
            print(f"  ❌ Error verifying {params['origin']}→{params['destination']}: {e}")
        
        return deal
    
    async def _verify_all_deals_async(self, deals: List[ParsedDeal]) -> List[ParsedDeal]:
        """
        Async batch verification of deals using persistent browser session.
        """
        # Handle import
        try:
            from scraper.unified_scraper import FlightScraperSession
        except ImportError:
            from unified_scraper import FlightScraperSession

        verified_deals = []
        async with FlightScraperSession() as session:
            for i, deal in enumerate(deals):
                print(f"\n  [{i+1}/{len(deals)}] {deal.title[:40]}...")

                params = self._prepare_verification_params(deal)
                if not params:
                    verified_deals.append(deal)
                    continue

                search_params = {k: v for k, v in params.items() if k in ['origin', 'destination', 'date', 'return_date', 'currency']}

                try:
                    result = await session.search_flights(**search_params)
                    self._process_verification_result(deal, result, params)
                except Exception as e:
                     print(f"  ❌ Error: {e}")
                     print(f"  ❌ Error verifying {params['origin']}→{params['destination']}: {e}")

                verified_deals.append(deal)

        return verified_deals

    def verify_all_deals(self, max_verify: int = 5) -> List[ParsedDeal]:
        """
        Verify parsed deals through Google Flights.
        Only verifies deals with valid IATA codes.
        """
        if not self.parsed_deals:
            self.get_parsed_deals()
        
        # Filter deals that can be verified (have IATA codes)
        verifiable = [d for d in self.parsed_deals 
                      if d.origin and len(d.destination) == 3]
        
        print(f"\n🔍 Verifying {min(max_verify, len(verifiable))} deals via Google Flights...")
        
        return asyncio.run(self._verify_all_deals_async(verifiable[:max_verify]))
    
    def print_parsed_deals(self):
        """Print parsed deals with full details"""
        print("\n" + "=" * 70)
        print("🎯 PARSED DEALS - Rozpatrzone okazje z forum")
        print("=" * 70)
        
        if not self.parsed_deals:
            print("Brak rozpatrzonych okazji.")
            return
        
        for i, deal in enumerate(self.parsed_deals, 1):
            print(f"\n{i}. {deal.title}")
            print(f"   ✈️ Linia: {', '.join(deal.airline_names)}")
            if deal.route:
                print(f"   🛫 Trasa: {' → '.join(deal.route)}")
            elif deal.origin:
                print(f"   🛫 Z: {deal.origin} → {deal.destination}")
            print(f"   💰 Cena: {deal.price:.0f} {deal.currency}")
            if deal.dates:
                print(f"   📅 Termin: {deal.dates}")
            if deal.booking_urls:
                print(f"   🔗 Rezerwuj: {deal.booking_urls[0][:50]}...")
            if deal.google_flights_url:
                print(f"   🔍 Google: {deal.google_flights_url[:50]}...")


# === TEST ===
def test():
    print("🧪 Testing Fly4free Scraper...")
    
    scraper = Fly4freeScraper()
    
    # Test forum threads
    print("\n" + "-" * 70)
    threads = scraper.get_forum_threads(max_threads=10)
    print(f"\n✅ Found {len(threads)} forum threads")
    
    # Parse forum threads into structured deals
    print("\n" + "-" * 70)
    parsed = scraper.get_parsed_deals()
    print(f"\n✅ Successfully parsed {len(parsed)} deals")
    
    # Extract booking links from forum posts
    print("\n" + "-" * 70)
    scraper.enrich_with_booking_links(max_enrich=3)
    
    # Print enriched deals
    scraper.print_parsed_deals()


if __name__ == '__main__':
    test()
