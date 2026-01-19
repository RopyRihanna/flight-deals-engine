
import sys
import os
import time
import traceback
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from run_publish_deals import scan_google_flights, UnifiedDeal
from wordpress.publisher import WordPressPublisher

def run_smoke_test():
    print("🚀 STARTING SMOKE TEST (10 DEALS)...")
    start_time = time.time()
    
    # 1. Fetch Data (Slice 10)
    print("📥 Fetching data source...")
    max_price = 1500
    airports = ['WAW', 'KRK', 'KTW', 'GDN'] # Broad enough to get 10
    
    try:
        # Use Google Flights as it's the most reliable source in current setup
        all_deals = scan_google_flights(max_price, airports)
    except Exception as e:
        print(f"❌ CRITICAL: Fetch failed: {e}")
        traceback.print_exc()
        return

    # Slice to 10
    deals = all_deals[:10]
    print(f"📦 Got {len(all_deals)} raw deals. Using top {len(deals)} for testing.")
    
    if not deals:
        print("⚠️ No deals found via Google Flights. Aborting smoke test.")
        return

    # 2. Execute Test (Publish)
    publisher = WordPressPublisher()
    successes = 0
    failures = 0
    errors = []
    
    print("\n📤 Publishing to WordPress...")
    
    for i, deal in enumerate(deals, 1):
        print(f"\n[Item {i}/{len(deals)}] Processing: {deal.origin} -> {deal.destination}")
        
        try:
            # We need to construct the flight dict as run_publish_deals does
            # Note: UnifiedDeal has 'stops' now, we should pass it.
            
            flight_data = {
                'airline': deal.airline,
                'origin': deal.origin,
                'destination': deal.destination,
                'price': deal.price,
                'currency': deal.currency,
                'departure_date': deal.departure_date,
                'return_date': deal.return_date,
                'is_roundtrip': deal.is_roundtrip,
                'stops': getattr(deal, 'stops', 0), # Handle if attr missing (though we fixed it)
                'booking_url': deal.booking_url,
                'departure_time': '', # Optional
            }
            
            # Use create_post
            # We want to catch exceptions, but create_post handles them.
            # To strictly fail fast on exceptions INSIDE create_post, we monitor the return value.
            
            post_id = publisher.create_post(flight_data, status='publish')
            
            if post_id:
                print(f"   ✅ Published ID: {post_id}")
                successes += 1
            else:
                print(f"   ❌ Failed to publish.")
                failures += 1
                errors.append(f"Item {i}: create_post returned None (Check logs)")
                
                # FAIL FAST check
                if i == 1:
                    print(f"🛑 FAIL FAST: First item failed. Aborting smoke test.")
                    break
                    
        except Exception as e:
            print(f"   🔥 EXCEPTION: {e}")
            errors.append(f"Item {i}: {str(e)}")
            traceback.print_exc()
            failures += 1
            
            # FAIL FAST on first item exception
            if i == 1:
                print(f"🛑 FAIL FAST: First item exception. Aborting.")
                break

    # 3. Report
    duration = time.time() - start_time
    
    print("\n" + "="*40)
    print("--- RAPORT TESTOWY (10 PRÓBEK) ---")
    print(f"✅ Sukcesy: {successes}/10")  # Assuming 10, or len(deals)
    print(f"❌ Błędy: {failures}/10")
    
    if errors:
        print("⚠️ Wykryte problemy:")
        for err in errors:
            print(f"  - {err}")
    else:
         print("⚠️ Wykryte problemy: Brak")
         
    print(f"Czas wykonania: {duration:.2f}s")
    print("="*40)

if __name__ == "__main__":
    run_smoke_test()
