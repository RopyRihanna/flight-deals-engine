#!/usr/bin/env python3
"""
CRON: Ryanair Scanner
Runs periodically to scan Ryanair API and publish new deals.

Suggested crontab:
    # Every 6 hours
    0 */6 * * * cd /path/to/azure-nova && python3 cron/cron_ryanair.py >> logs/ryanair.log 2>&1
"""

import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper.ryanair_scraper import RyanairScraper
from wordpress.publisher import WordPressPublisher


# Configuration
MAX_PRICE = 200  # PLN
MAX_DEALS_PER_RUN = 5
AIRPORTS = ['WAW', 'KRK', 'KTW', 'GDN', 'WRO']
AUTO_PUBLISH = False  # Set to True to auto-publish


def run():
    print(f"\n{'='*50}")
    print(f"🟢 RYANAIR CRON JOB")
    print(f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")
    
    # Scan
    scraper = RyanairScraper(currency='PLN')
    deals = scraper.scan_all_polish_airports(
        max_price=MAX_PRICE,
        days_ahead_min=7,
        days_ahead_max=60,
        airports=AIRPORTS
    )
    
    if not deals:
        print("❌ No deals found")
        return
    
    print(f"\n✅ Found {len(deals)} deals under {MAX_PRICE} PLN")
    
    # Preview top deals
    print(f"\n📋 TOP {min(MAX_DEALS_PER_RUN, len(deals))} deals:")
    for i, d in enumerate(deals[:MAX_DEALS_PER_RUN], 1):
        out = d.departure_time.strftime('%d.%m') if d.departure_time else '?'
        ret = d.return_time.strftime('%d.%m') if d.return_time else '?'
        print(f"   {i}. {d.origin}↔{d.destination} {d.price:.0f}PLN ({out}→{ret})")
    
    # Publish if enabled
    if AUTO_PUBLISH:
        print(f"\n📤 Publishing to WordPress...")
        publisher = WordPressPublisher()
        
        if publisher.test_connection():
            published = 0
            for d in deals[:MAX_DEALS_PER_RUN]:
                flight_data = {
                    'airline': 'Ryanair',
                    'origin': d.origin,
                    'destination': d.destination,
                    'price': d.price,
                    'currency': d.currency,
                    'departure_date': d.departure_time.strftime('%Y-%m-%d') if d.departure_time else '',
                    'return_date': d.return_time.strftime('%Y-%m-%d') if d.return_time else '',
                    'is_roundtrip': True,
                    'stops': 0,
                    'booking_url': d.booking_url
                }
                if publisher.create_post(flight_data, status='publish'):
                    published += 1
            
            print(f"✅ Published {published} deals")
        else:
            print("❌ WordPress connection failed")
    else:
        print("\n⚠️ AUTO_PUBLISH=False - preview only")
    
    print(f"\n{'='*50}")
    print(f"✅ Ryanair cron completed")
    print(f"{'='*50}\n")


if __name__ == '__main__':
    run()
