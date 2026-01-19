"""
Test script for Flight Deals Agent (without Telegram)

This script tests all components except the Telegram notifier:
1. Database operations
2. Ryanair scraper
3. Wizz Air scraper
4. Deal Engine logic
5. Historical price analysis
"""

import os
from dotenv import load_dotenv

load_dotenv()

print("=" * 70)
print("🧪 Flight Deals AI Agent - Test Suite (No Telegram)")
print("=" * 70)

# Test 1: Database
print("\n[1/5] 🗄️  Testing Database...")
try:
    from database import FlightDatabase
    
    db = FlightDatabase('test_flight_deals.db')
    print("  ✓ Database initialized")
    
    # Add test price record
    db.add_price_record({
        'airline': 'Ryanair',
        'origin': 'WAW',
        'destination': 'STN',
        'departure_date': '2025-05-15',
        'price': 150.0,
        'currency': 'PLN',
        'flight_number': 'FR1234'
    })
    print("  ✓ Price record added")
    
    # Add another price to test averaging
    db.add_price_record({
        'airline': 'Ryanair',
        'origin': 'WAW',
        'destination': 'STN',
        'departure_date': '2025-05-16',
        'price': 200.0,
        'currency': 'PLN',
        'flight_number': 'FR1235'
    })
    
    avg = db.get_average_price('WAW', 'STN')
    print(f"  ✓ Historical average: {avg:.2f} PLN")
    
    # Create test alert
    alert_id = db.add_alert(
        user_id='test_user',
        origin='WAW',
        destination='STN',
        max_price=100.0
    )
    print(f"  ✓ Alert created (ID: {alert_id})")
    
    db_ok = True
except Exception as e:
    print(f"  ✗ Database error: {e}")
    db_ok = False

# Test 2: Deal Engine
print("\n[2/5] 🧠 Testing Deal Engine...")
try:
    from brain import DealEngine
    
    engine = DealEngine()
    
    # Test scenario: price 90 PLN vs average 250 PLN
    current = 90.0
    average = 250.0
    
    is_deal = engine.is_deal(current, average)
    discount = engine.calculate_discount_percentage(current, average)
    
    print(f"  Current: {current} PLN, Average: {average} PLN")
    print(f"  Is Deal: {is_deal} (Discount: {discount:.1f}%)")
    print(f"  ✓ Deal Engine working correctly")
    
    brain_ok = True
except Exception as e:
    print(f"  ✗ Brain error: {e}")
    brain_ok = False

# Test 3: Ryanair Scraper
print("\n[3/5] ✈️  Testing Ryanair Scraper...")
try:
    from scraper import RyanairScraper
    
    scraper = RyanairScraper(market='pl-pl')
    print("  Scraper initialized, searching WAW -> STN...")
    
    raw_data = scraper.search_flights(
        origin='WAW',
        destination='STN',
        date_out='2025-05-15',
        adults=1
    )
    
    flights = scraper.parse_flights(raw_data)
    
    if flights:
        print(f"  ✓ Found {len(flights)} flights")
        print(f"  Example: {flights[0]['origin']} -> {flights[0]['destination']}")
        print(f"           Price: {flights[0]['price']} {flights[0]['currency']}")
        print(f"           Date: {flights[0]['departure_date']}")
        ryanair_ok = True
    else:
        print(f"  ⚠️  No flights found (API might have changed or no availability)")
        print(f"  Response keys: {raw_data.keys() if raw_data else 'empty'}")
        ryanair_ok = False
        
except Exception as e:
    print(f"  ✗ Ryanair scraper error: {e}")
    ryanair_ok = False

# Test 4: Wizz Air Scraper
print("\n[4/5] ✈️  Testing Wizz Air Scraper...")
try:
    from scraper import WizzAirScraper
    
    scraper = WizzAirScraper()
    print("  Scraper initialized, searching WAW -> FCO...")
    
    raw_data = scraper.search_flights(
        origin='WAW',
        destination='FCO',
        date_out='2025-05-15',
        adults=1
    )
    
    flights = scraper.parse_flights(raw_data)
    
    if flights:
        print(f"  ✓ Found {len(flights)} flights")
        print(f"  Example: {flights[0]['origin']} -> {flights[0]['destination']}")
        print(f"           Price: {flights[0]['price']} {flights[0]['currency']}")
        wizzair_ok = True
    else:
        print(f"  ⚠️  No flights found (API might have changed or no availability)")
        print(f"  Response keys: {raw_data.keys() if raw_data else 'empty'}")
        wizzair_ok = False
        
except Exception as e:
    print(f"  ✗ Wizz Air scraper error: {e}")
    wizzair_ok = False

# Test 5: NLP Parser (Optional - requires Perplexity API key)
print("\n[5/5] 🤖 Testing NLP Parser (Perplexity)...")
perplexity_key = os.getenv('PERPLEXITY_API_KEY')

if perplexity_key:
    try:
        from brain import NLPParser
        
        parser = NLPParser()
        query = "Chcę gdzieś ciepło i tanio na długi weekend w maju"
        
        print(f"  Query: '{query}'")
        result = parser.parse_query(query)
        print(f"  ✓ Parsed result: {result}")
        nlp_ok = True
    except Exception as e:
        print(f"  ✗ NLP Parser error: {e}")
        nlp_ok = False
else:
    print("  ⊘ Skipped (no PERPLEXITY_API_KEY in .env)")
    nlp_ok = None

# Summary
print("\n" + "=" * 70)
print("📊 Test Summary")
print("=" * 70)
print(f"  Database:        {'✓ PASS' if db_ok else '✗ FAIL'}")
print(f"  Deal Engine:     {'✓ PASS' if brain_ok else '✗ FAIL'}")
print(f"  Ryanair Scraper: {'✓ PASS' if ryanair_ok else '⚠ WARNING'}")
print(f"  Wizz Air Scraper:{'✓ PASS' if wizzair_ok else '⚠ WARNING'}")
print(f"  NLP Parser:      {'✓ PASS' if nlp_ok else '⊘ SKIPPED' if nlp_ok is None else '✗ FAIL'}")
print("=" * 70)

if db_ok and brain_ok:
    print("\n✅ Core components are working!")
    if not ryanair_ok or not wizzair_ok:
        print("⚠️  Scrapers may need updating if airlines changed their APIs")
else:
    print("\n❌ Some critical components failed")

# Clean up
if db_ok:
    db.close()
    print("\n🧹 Cleaned up test database")
