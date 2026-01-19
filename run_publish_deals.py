#!/usr/bin/env python3
"""
🚀 ALPHA MVP - Scan & Publish Flight Deals

Multi-source scanner that:
1. Scans Ryanair API for cheap round-trip flights
2. Scans Fly4free forum for user-submitted deals
3. Optionally verifies via Google Flights
4. Picks the best deals and publishes to WordPress

Usage:
    python run_publish_deals.py              # Scan and preview
    python run_publish_deals.py --publish    # Scan and publish to WordPress
    python run_publish_deals.py --limit 5    # Limit to 5 deals
"""

import argparse
from datetime import datetime
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class UnifiedDeal:
    """Unified deal format from any source"""
    origin: str
    destination: str
    price: float
    currency: str = "PLN"
    airline: str = ""
    departure_date: str = ""
    return_date: str = ""
    source: str = ""
    booking_url: str = ""
    is_roundtrip: bool = True
    stops: int = 0
    smart_score: str = "" # HOT, WARM, COLD
    score_reason: str = ""
    tier_info: dict = None


def scan_ryanair(max_price: float, airports: list) -> List[UnifiedDeal]:
    """Scan Ryanair API for cheap round-trip deals"""
    print("\n🟢 Ryanair API...")
    
    deals = []
    try:
        from scraper.ryanair_scraper import RyanairScraper
        
        scraper = RyanairScraper(currency='PLN')
        ryanair_deals = scraper.scan_all_polish_airports(
            max_price=max_price,
            days_ahead_min=7,
            days_ahead_max=60,
            airports=airports
        )
        
        for d in ryanair_deals:
            deals.append(UnifiedDeal(
                origin=d.origin,
                destination=d.destination,
                price=d.price,
                currency=d.currency,
                airline='Ryanair',
                departure_date=d.departure_time.strftime('%Y-%m-%d') if d.departure_time else '',
                return_date=d.return_time.strftime('%Y-%m-%d') if d.return_time else '',
                source='ryanair_api',
                booking_url=d.booking_url,
                is_roundtrip=True
            ))
        
        print(f"   ✅ Found {len(deals)} deals")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    return deals


def scan_fly4free(max_price: float) -> List[UnifiedDeal]:
    """Scan Fly4free forum for user-submitted deals"""
    print("\n🔵 Fly4free forum...")
    
    deals = []
    try:
        from scraper.fly4free import Fly4freeScraper
        
        scraper = Fly4freeScraper()
        scraper.get_forum_threads(max_threads=15)
        parsed = scraper.get_parsed_deals()
        
        for d in parsed:
            if d.price > 0 and d.price <= max_price:
                # Skip if no proper route info
                if not d.origin or not d.destination:
                    continue
                    
                deals.append(UnifiedDeal(
                    origin=d.origin,
                    destination=d.destination,
                    price=d.price,
                    currency=d.currency,
                    airline=', '.join(d.airline_names) if d.airline_names else '',
                    departure_date=d.dates,
                    return_date='',
                    source='fly4free',
                    booking_url=d.booking_urls[0] if d.booking_urls else d.google_flights_url,
                    is_roundtrip='-' in d.title and d.origin in d.title  # Check if round-trip pattern
                ))
        
        print(f"   ✅ Found {len(deals)} deals")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    return deals


def scan_perplexity(max_price: float, airports: list) -> List[UnifiedDeal]:
    """Scan web using Perplexity AI for additional deals"""
    print("\n🧠 Perplexity web search...")
    
    deals = []
    try:
        from scraper.perplexity_scraper import PerplexityScraper
        
        scraper = PerplexityScraper(model='fast')
        
        # Build query for Polish airports
        cities = {'WAW': 'Warszawa', 'KRK': 'Kraków', 'KTW': 'Katowice', 
                  'GDN': 'Gdańsk', 'WRO': 'Wrocław'}
        origins = [cities.get(a, a) for a in airports[:3]]  # Limit to 3 cities
        
        perplexity_deals = scraper.find_cheap_flights(
            origins=origins,
            max_price=max_price,
            destinations="Europa",
            timeframe="najbliższe 2 miesiące"
        )
        
        for d in perplexity_deals:
            if d.price > 0 and d.price <= max_price:
                deals.append(UnifiedDeal(
                    origin=d.origin,
                    destination=d.destination,
                    price=d.price,
                    currency=d.currency,
                    airline=d.airline,
                    departure_date=d.dates,
                    return_date='',
                    source='perplexity',
                    booking_url=d.url or '',
                    is_roundtrip=True
                ))
        
        print(f"   ✅ Found {len(deals)} deals")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    return deals


def scan_google_flights(max_price: float, airports: list) -> List[UnifiedDeal]:
    """Scan Google Flights for cheap flights to popular destinations"""
    print("\n🔴 Google Flights...")
    
    deals = []
    try:
        from scraper.playwright_flights import GoogleFlightsScraper
        from datetime import datetime, timedelta
        
        # Popular destinations to check
        destinations = ['BCN', 'FCO', 'LIS', 'ATH', 'PMI', 'AMS', 'PRG', 'BUD']
        
        # Dates: 3-6 weeks ahead, weekend trips
        dep_date = (datetime.now() + timedelta(days=21)).strftime("%Y-%m-%d")
        ret_date = (datetime.now() + timedelta(days=24)).strftime("%Y-%m-%d")
        
        with GoogleFlightsScraper(headless=True, stealth=True) as scraper:
            for origin in airports[:2]:  # Limit origins for speed
                for dest in destinations[:4]:  # Limit destinations
                    try:
                        result = scraper.search_flights(
                            origin=origin,
                            destination=dest,
                            departure_date=dep_date,
                            return_date=ret_date
                        )
                        
                        if result and result.flights:
                            best = result.flights[0]
                            if best.price <= max_price:
                                deals.append(UnifiedDeal(
                                    origin=origin,
                                    destination=dest,
                                    price=best.price,
                                    currency=best.currency,
                                    airline=best.airline,
                                    departure_date=dep_date,
                                    return_date=ret_date,
                                    source='google_flights',
                                    booking_url=f"https://www.google.com/travel/flights?q=Flights%20from%20{origin}%20to%20{dest}",
                                    is_roundtrip=True,
                                    stops=best.stops
                                ))
                    except Exception as e:
                        pass  # Skip failed searches
        
        print(f"   ✅ Found {len(deals)} deals")
        
    except ImportError:
        print("   ⚠️ Playwright not installed (pip install playwright)")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    return deals


def deduplicate(deals: List[UnifiedDeal]) -> List[UnifiedDeal]:
    """Remove duplicate deals"""
    seen = set()
    unique = []
    
    for deal in deals:
        key = (deal.origin, deal.destination, round(deal.price))
        if key not in seen:
            seen.add(key)
            unique.append(deal)
    
    return unique


def scan_all_sources(max_price: float = 200, airports: list = None, use_perplexity: bool = True, use_google_flights: bool = True) -> List[UnifiedDeal]:
    """Scan all sources and combine results"""
    print("\n" + "=" * 50)
    print("✈️ SCANNING ALL SOURCES")
    print("=" * 50)
    
    airports = airports or ['WAW', 'KRK', 'KTW', 'GDN', 'WRO']
    all_deals = []
    
    # 1. Ryanair API (fastest, most reliable)
    ryanair_deals = scan_ryanair(max_price, airports)
    all_deals.extend(ryanair_deals)
    
    # 2. Fly4free forum (includes Wizz, easyJet, etc.)
    fly4free_deals = scan_fly4free(max_price)
    all_deals.extend(fly4free_deals)
    
    # 3. Perplexity web search (aggregates multiple sources)
    perplexity_deals = []
    if use_perplexity:
        perplexity_deals = scan_perplexity(max_price, airports)
        all_deals.extend(perplexity_deals)
    
    # 4. Google Flights (popular destinations check)
    google_deals = []
    if use_google_flights:
        google_deals = scan_google_flights(max_price, airports[:2])  # Limit to 2 origins for speed
        all_deals.extend(google_deals)
    
    # 5. Deduplicate
    all_deals = deduplicate(all_deals)
    
    # 6. Sort by price
    all_deals.sort(key=lambda d: d.price)
    
    print(f"\n{'=' * 50}")
    print(f"📊 SUMMARY:")
    print(f"   🟢 Ryanair: {len(ryanair_deals)} deals")
    print(f"   🔵 Fly4free: {len(fly4free_deals)} deals")
    if use_perplexity:
        print(f"   🧠 Perplexity: {len(perplexity_deals)} deals")
    if use_google_flights:
        print(f"   🔴 Google Flights: {len(google_deals)} deals")
    print(f"   📦 Total unique: {len(all_deals)} deals")
    print(f"{'=' * 50}")
    
    return all_deals


    return all_deals


def apply_smart_scoring(deals: List[UnifiedDeal]) -> List[UnifiedDeal]:
    """Apply Smart Deal Processor logic and prioritize"""
    print("\n" + "=" * 50)
    print("🧠 APPLYING SMART SCORING (TIER SYSTEM)")
    print("=" * 50)
    
    if not deals:
        return []

    try:
        from deal_scoring.smart_processor import SmartDealProcessor
        processor = SmartDealProcessor()
        
        # SmartProcessor returns dict of dicts: {Country: {HOT: [dict], ...}}
        # We need to flatten and convert back to UnifiedDeal
        grouped = processor.process_deals(deals)
        
        processed_deals = []
        
        counts = {'HOT': 0, 'WARM': 0, 'COLD': 0}
        
        for country, categories in grouped.items():
            for status in ['HOT', 'WARM', 'COLD']:
                deal_dicts = categories.get(status, [])
                counts[status] += len(deal_dicts)
                
                for d_dict in deal_dicts:
                    # Find original UnifiedDeal object or create new?
                    # Since process_deals normalizes to dict, we reconstruct/update
                    # But we lost the original object reference in grouping unless matched
                    # However, UnifiedDeal is simple data. We can re-instantiate or map.
                    # Mapping back is safer to keep typing.
                    
                    # We can iterate original 'deals' and match? Slow.
                    # Better: Create UnifiedDeal from dict.
                    # We need to ensure all UnifiedDeal fields are present in d_dict.
                    # _normalize_deal helper copies __dict__, so keys should be there.
                    
                    ud = UnifiedDeal(
                        origin=d_dict['origin'],
                        destination=d_dict['destination'],
                        price=d_dict['price'],
                        currency=d_dict.get('currency', 'PLN'),
                        airline=d_dict.get('airline', ''),
                        departure_date=d_dict.get('departure_date', ''),
                        return_date=d_dict.get('return_date', ''),
                        source=d_dict.get('source', ''),
                        booking_url=d_dict.get('booking_url', ''),
                        is_roundtrip=d_dict.get('is_roundtrip', True),
                        stops=d_dict.get('stops', 0)
                    )
                    ud.smart_score = d_dict.get('smart_score', '')
                    ud.score_reason = d_dict.get('score_reason', '')
                    ud.tier_info = d_dict.get('tier_info', {})
                    
                    processed_deals.append(ud)

        print(f"\n📊 SCORING RESULTS:")
        print(f"   🔥 HOT (Fast Pass): {counts['HOT']}")
        print(f"   👀 WARM (AI Reviewed): {counts['WARM']}")
        print(f"   🧊 COLD (Filtered): {counts['COLD']}")
        
        # Filter & Sort
        # Retain only HOT and WARM
        final_list = [d for d in processed_deals if d.smart_score in ['HOT', 'WARM']]
        
        # Sort: HOT first (cheaper first), then WARM (cheaper first)
        final_list.sort(key=lambda x: (0 if x.smart_score == 'HOT' else 1, x.price))
        
        print(f"   ✅ Selected {len(final_list)} deals for publishing")
        return final_list

    except ImportError:
        print("❌ Could not import SmartDealProcessor")
        return deals
    except Exception as e:
        print(f"❌ Smart Scoring Error: {e}")
        return deals


def preview_deals(deals: List[UnifiedDeal], limit: int = 10):
    """Preview deals before publishing"""
    print("\n" + "=" * 50)
    print(f"🎯 TOP {min(limit, len(deals))} DEALS TO PUBLISH")
    print("=" * 50)
    
    for i, deal in enumerate(deals[:limit], 1):
        source_icon = '🟢' if deal.source == 'ryanair_api' else '🔵'
        trip_type = '↔' if deal.is_roundtrip else '→'
        
        print(f"\n{i}. {source_icon} {deal.origin} {trip_type} {deal.destination}")
        
        score_icon = "🔥" if deal.smart_score == "HOT" else "👀" if deal.smart_score == "WARM" else ""
        print(f"   💰 {deal.price:.0f} {deal.currency}  {score_icon} {deal.smart_score or ''}")
        if deal.score_reason:
            print(f"      ℹ️ {deal.score_reason}")
        if deal.airline:
            print(f"   ✈️ {deal.airline}")
        if deal.departure_date:
            dates = deal.departure_date
            if deal.return_date:
                dates += f" → {deal.return_date}"
            print(f"   📅 {dates}")
        print(f"   📍 Source: {deal.source}")


def publish_to_wordpress(deals: List[UnifiedDeal], limit: int = 10, dry_run: bool = False):
    """Publish deals to WordPress"""
    print("\n" + "=" * 50)
    print("📤 PUBLISHING TO WORDPRESS")
    print("=" * 50)
    
    if dry_run:
        print("⚠️ DRY RUN - not actually publishing\n")
    
    from wordpress.publisher import WordPressPublisher
    from data.airports import get_city_name
    
    publisher = WordPressPublisher()
    
    # Test connection first
    if not dry_run and not publisher.test_connection():
        print("\n❌ Cannot connect to WordPress!")
        print("Make sure LocalWP is running and .env has credentials:")
        print("  WP_SITE_URL=http://flyndooor.local")
        print("  WP_USERNAME=admin")
        print("  WP_APP_PASSWORD=xxxx xxxx xxxx xxxx")
        return []
    
    # Get existing routes to prevent duplicates
    existing_routes = set()
    if not dry_run:
        existing_routes = publisher.get_existing_routes()
    
    # Filter out duplicates
    new_deals = []
    skipped_count = 0
    for deal in deals[:limit]:
        # Check by IATA codes
        route_key = (deal.origin, deal.destination)
        # Also check by city names
        origin_city = get_city_name(deal.origin)
        dest_city = get_city_name(deal.destination)
        city_route_key = (origin_city, dest_city)
        
        if route_key in existing_routes or city_route_key in existing_routes:
            skipped_count += 1
            continue
        new_deals.append(deal)
        # Add to existing routes to prevent duplicates within current batch
        existing_routes.add(route_key)
        existing_routes.add(city_route_key)
    
    if skipped_count > 0:
        print(f"⏭️ Skipped {skipped_count} duplicate routes (already in WordPress)")
    
    if not new_deals:
        print("✅ No new deals to publish - all routes already exist!")
        return []
    
    print(f"📦 Publishing {len(new_deals)} new deals...")
    
    published = []
    
    for i, deal in enumerate(new_deals, 1):
        # Convert UnifiedDeal to dict for publisher
        flight_data = {
            'airline': deal.airline or 'Unknown',
            'origin': deal.origin,
            'destination': deal.destination,
            'price': deal.price,
            'currency': deal.currency,
            'departure_date': deal.departure_date,
            'return_date': deal.return_date,
            'is_roundtrip': deal.is_roundtrip,
            'stops': 0,
            'booking_url': deal.booking_url
        }
        
        trip_type = '↔' if deal.is_roundtrip else '→'
        print(f"\n[{i}/{len(new_deals)}] {deal.origin} {trip_type} {deal.destination} ({deal.price:.0f} PLN)")
        
        if dry_run:
            print("   ✓ Would publish (dry run)")
            published.append(flight_data)
        else:
            post_id = publisher.create_post(flight_data, status='publish')
            if post_id:
                published.append(flight_data)
    
    return published


def main():
    parser = argparse.ArgumentParser(description='Scan & Publish Flight Deals (Alpha MVP)')
    parser.add_argument('--publish', action='store_true', help='Publish to WordPress (default: preview only)')
    parser.add_argument('--max-price', type=float, default=200, help='Max price in PLN (default: 200)')
    parser.add_argument('--limit', type=int, default=5, help='Number of deals to publish (default: 5)')
    parser.add_argument('--airports', type=str, default='WAW,KRK,KTW', help='Airports to scan')
    parser.add_argument('--dry-run', action='store_true', help='Preview publishing without actually posting')
    
    args = parser.parse_args()
    
    airports = [a.strip().upper() for a in args.airports.split(',')]
    
    print("\n" + "🚀" * 20)
    print("       FLIGHT DEALS PUBLISHER - ALPHA MVP")
    print("🚀" * 20)
    print(f"\n📅 {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"💰 Max price: {args.max_price} PLN")
    print(f"🛫 Airports: {', '.join(airports)}")
    print(f"📊 Limit: {args.limit} deals")
    
    # 1. Scan ALL sources
    raw_deals = scan_all_sources(max_price=args.max_price, airports=airports)
    
    if not raw_deals:
        print("\n❌ No deals found!")
        return
        
    # 2. Apply Smart Scoring
    deals = apply_smart_scoring(raw_deals)
    
    # 3. Preview
    preview_deals(deals, limit=args.limit)
    
    # 3. Publish (if requested)
    if args.publish or args.dry_run:
        published = publish_to_wordpress(deals, limit=args.limit, dry_run=args.dry_run)
        
        print("\n" + "=" * 50)
        print(f"✅ DONE! Published {len(published)} deals")
        print("=" * 50)
    else:
        print("\n" + "-" * 50)
        print("💡 To publish these deals, run:")
        print(f"   python run_publish_deals.py --publish --limit {args.limit}")
        print("-" * 50)


if __name__ == '__main__':
    main()

