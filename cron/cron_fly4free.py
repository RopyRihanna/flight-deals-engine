#!/usr/bin/env python3
"""
CRON: Fly4free Scanner
Runs periodically to scan Fly4free forum and publish new deals.

Suggested crontab:
    # Every 4 hours (forum updates frequently)
    0 */4 * * * cd /path/to/azure-nova && python3 cron/cron_fly4free.py >> logs/fly4free.log 2>&1
"""

import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper.fly4free import Fly4freeScraper
from wordpress.publisher import WordPressPublisher


# Configuration
MAX_PRICE = 300  # PLN (forum deals tend to be special)
MAX_DEALS_PER_RUN = 5
MAX_THREADS = 20  # Forum threads to scan
AUTO_PUBLISH = False  # Set to True to auto-publish


def run():
    print(f"\n{'='*50}")
    print(f"🔵 FLY4FREE CRON JOB")
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")
    
    # Scan forum
    scraper = Fly4freeScraper()
    scraper.get_forum_threads(max_threads=MAX_THREADS)
    deals = scraper.get_parsed_deals()
    
    # Filter by price
    deals = [d for d in deals if d.price > 0 and d.price <= MAX_PRICE]
    
    if not deals:
        print("❌ No deals found under max price")
        return
    
    print(f"\n✅ Found {len(deals)} deals under {MAX_PRICE} PLN")
    
    # Preview top deals
    print(f"\n📋 TOP {min(MAX_DEALS_PER_RUN, len(deals))} deals:")
    for i, d in enumerate(deals[:MAX_DEALS_PER_RUN], 1):
        airline = ', '.join(d.airline_names) if d.airline_names else '?'
        print(f"   {i}. {d.origin}→{d.destination} {d.price:.0f}{d.currency} ({airline})")
    
    # Publish if enabled
    if AUTO_PUBLISH:
        print(f"\n📤 Publishing to WordPress...")
        publisher = WordPressPublisher()
        
        if publisher.test_connection():
            published = 0
            for d in deals[:MAX_DEALS_PER_RUN]:
                # Skip if no valid route
                if not d.origin or not d.destination:
                    continue
                    
                flight_data = {
                    'airline': ', '.join(d.airline_names) if d.airline_names else 'Unknown',
                    'origin': d.origin,
                    'destination': d.destination,
                    'price': d.price,
                    'currency': d.currency,
                    'departure_date': d.dates,
                    'return_date': '',
                    'is_roundtrip': '-' in (d.title or ''),
                    'stops': 0,
                    'booking_url': d.booking_urls[0] if d.booking_urls else d.google_flights_url
                }
                if publisher.create_post(flight_data, status='publish'):
                    published += 1
            
            print(f"✅ Published {published} deals")
        else:
            print("❌ WordPress connection failed")
    else:
        print("\n⚠️ AUTO_PUBLISH=False - preview only")
    
    print(f"\n{'='*50}")
    print(f"✅ Fly4free cron completed")
    print(f"{'='*50}\n")


if __name__ == '__main__':
    run()
