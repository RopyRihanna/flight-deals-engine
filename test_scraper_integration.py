from scraper.unified_scraper import search_flights
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)

def test_integration():
    print("🚀 Starting Unified Scraper Integration Test...")
    
    # Test route: Warsaw -> London (High volume, reliable for testing)
    origin = "WAW"
    destination = "LHR"
    date = "2025-02-20"  # Future date
    
    print(f"✈️ Searching: {origin} -> {destination} on {date}")
    
    try:
        # Defaults to fast_flights_wrapper (local)
        result = search_flights(origin, destination, date)
        
        if result.error:
            print(f"❌ Error returned: {result.error}")
        else:
            print(f"✅ Success! Found {len(result.flights)} flights.")
            print(f"💰 Lowest Price: {result.lowest_price} {result.flights[0].currency if result.flights else ''}")
            
            print("\nSAMPLE FLIGHTS:")
            for i, f in enumerate(result.flights[:5], 1):
                print(f"{i}. {f.airline} | {f.price} {f.currency} | {f.departure_time}-{f.arrival_time}")
                
    except Exception as e:
        print(f"🔥 BLOCKING EXCEPTION: {e}")

if __name__ == "__main__":
    test_integration()
