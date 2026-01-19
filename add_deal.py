#!/usr/bin/env python3
"""
Quick Flight Deal Publisher
Allows you to quickly add a flight deal to WordPress
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wordpress.publisher import WordPressPublisher
from datetime import datetime

def add_deal(
    origin: str,
    destination: str,
    price: float,
    airline: str,
    date: str,
    currency: str = "PLN",
    status: str = "draft"
):
    """Add a single flight deal"""
    publisher = WordPressPublisher()
    
    # Test connection first
    if not publisher.test_connection():
        print("\n❌ Cannot connect to WordPress!")
        print("Make sure LocalWP is running or update WP_SITE_URL in .env")
        return None
    
    flight = {
        'airline': airline,
        'origin': origin.upper(),
        'destination': destination.upper(),
        'departure_date': date,
        'departure_time': '06:00',  # Default
        'price': price,
        'currency': currency,
        'stops': 0,
    }
    
    print(f"\n📝 Creating deal: {origin} → {destination} | {price} {currency} | {airline}")
    post_id = publisher.create_post(flight, status=status)
    
    if post_id:
        print(f"\n✅ Deal created! Post ID: {post_id}")
        return post_id
    else:
        print("\n❌ Failed to create deal")
        return None


def main():
    print("=" * 60)
    print("✈️  QUICK FLIGHT DEAL PUBLISHER")
    print("=" * 60)
    
    # Example deals - modify as needed
    deals = [
        # {"origin": "WAW", "destination": "BCN", "price": 129, "airline": "Wizz Air", "date": "2026-02-15"},
        # {"origin": "WAW", "destination": "STN", "price": 79, "airline": "Ryanair", "date": "2026-02-20"},
    ]
    
    if not deals:
        print("\n📌 No deals defined. Edit this file to add deals.")
        print("\nExample usage:")
        print('  add_deal("WAW", "BCN", 129, "Wizz Air", "2026-02-15")')
        print('  add_deal("KRK", "LTN", 99, "Ryanair", "2026-03-01")')
        
        # Interactive mode
        print("\n🎯 Or enter a deal interactively:")
        try:
            origin = input("Origin (e.g. WAW): ").strip().upper()
            destination = input("Destination (e.g. BCN): ").strip().upper()
            price = float(input("Price (e.g. 129): ").strip())
            airline = input("Airline (e.g. Wizz Air): ").strip()
            date = input("Date (YYYY-MM-DD): ").strip()
            
            if origin and destination and price and airline and date:
                add_deal(origin, destination, price, airline, date)
            else:
                print("❌ Missing required fields")
        except (KeyboardInterrupt, EOFError):
            print("\n\nCancelled.")
        except ValueError as e:
            print(f"\n❌ Invalid input: {e}")
    else:
        for deal in deals:
            add_deal(**deal)


if __name__ == '__main__':
    main()
