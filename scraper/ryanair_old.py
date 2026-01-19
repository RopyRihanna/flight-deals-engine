"""
Ryanair Scraper Module

Since Ryanair doesn't have an official public API, this module reverse-engineers
the internal endpoints that the Ryanair website uses to fetch flight data.

How it works:
1. We mimic the requests that the Ryanair SPA (Single Page Application) makes
2. We target the 'availability' endpoint which returns JSON flight data
3. We use proper headers to avoid immediate blocking

Example internal endpoint:
https://www.ryanair.com/api/booking/v4/en-gb/availability

Parameters that work (as of 2024/2025):
- ADT: Number of adults
- CHD: Number of children  
- TEEN: Number of teens
- INF: Number of infants
- DateOut: Departure date (YYYY-MM-DD)
- DateIn: Return date (YYYY-MM-DD) - can be empty for one-way
- Destination: IATA code (e.g., 'STN')
- Origin: IATA code (e.g., 'WAW')
- FlexDaysOut: Days flexibility for outbound
- FlexDaysIn: Days flexibility for return
"""

import requests
from typing import Dict, List, Optional
from datetime import datetime
import json


class RyanairScraper:
    BASE_URL = "https://www.ryanair.com/api/booking/v4"
    
    # Common headers to mimic a real browser
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json',
        'Accept-Language': 'pl-PL,pl;q=0.9,en-US;q=0.8,en;q=0.7',
        'Origin': 'https://www.ryanair.com',
        'Referer': 'https://www.ryanair.com/pl/pl',
    }
    
    def __init__(self, market: str = 'pl-pl'):
        """
        Initialize the scraper
        
        Args:
            market: Market code (e.g., 'pl-pl', 'en-gb')
        """
        self.market = market
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)
    
    def search_flights(
        self,
        origin: str,
        destination: str,
        date_out: str,
        date_in: Optional[str] = None,
        adults: int = 1,
        children: int = 0,
        teens: int = 0,
        infants: int = 0,
        flex_days_out: int = 0,
        flex_days_in: int = 0
    ) -> Dict:
        """
        Search for flights using Ryanair's internal availability API
        
        Args:
            origin: Origin airport IATA code (e.g., 'WAW')
            destination: Destination airport IATA code (e.g., 'STN')
            date_out: Departure date in YYYY-MM-DD format
            date_in: Return date in YYYY-MM-DD format (None for one-way)
            adults: Number of adults
            children: Number of children
            teens: Number of teens
            infants: Number of infants
            flex_days_out: Flexibility in days for outbound
            flex_days_in: Flexibility in days for return
            
        Returns:
            Dict containing flight availability data
        """
        url = f"{self.BASE_URL}/{self.market}/availability"
        
        params = {
            'ADT': adults,
            'CHD': children,
            'TEEN': teens,
            'INF': infants,
            'DateOut': date_out,
            'Destination': destination,
            'Origin': origin,
            'FlexDaysOut': flex_days_out,
            'RoundTrip': 'true' if date_in else 'false',
            'ToUs': 'AGREED'
        }
        
        # Add return date if provided
        if date_in:
            params['DateIn'] = date_in
            params['FlexDaysIn'] = flex_days_in
        
        try:
            response = self.session.get(url, params=params, timeout=15)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching flight data: {e}")
            return {}
    
    def parse_flights(self, raw_data: Dict) -> List[Dict]:
        """
        Parse the raw API response into a clean list of flight options
        
        Args:
            raw_data: Raw JSON response from the availability endpoint
            
        Returns:
            List of flight dictionaries with relevant information
        """
        flights = []
        
        if not raw_data or 'trips' not in raw_data:
            return flights
        
        for trip in raw_data.get('trips', []):
            origin = trip.get('origin')
            destination = trip.get('destination')
            
            for date_info in trip.get('dates', []):
                departure_date = date_info.get('dateOut')
                
                for flight in date_info.get('flights', []):
                    # Get fare information
                    regular_fare = flight.get('regularFare', {})
                    fares = regular_fare.get('fares', [])
                    
                    if not fares:
                        continue
                    
                    # Get the cheapest fare
                    cheapest_fare = min(fares, key=lambda x: x.get('amount', float('inf')))
                    
                    flight_info = {
                        'origin': origin,
                        'destination': destination,
                        'departure_date': departure_date,
                        'departure_time': flight.get('time', [None])[0],
                        'arrival_time': flight.get('timeUTC', [None])[1] if len(flight.get('timeUTC', [])) > 1 else None,
                        'flight_number': flight.get('flightNumber'),
                        'price': cheapest_fare.get('amount'),
                        'currency': 'PLN',  # Adjust based on market
                        'duration': flight.get('duration'),
                    }
                    
                    flights.append(flight_info)
        
        return flights


def main():
    """Example usage"""
    scraper = RyanairScraper(market='pl-pl')
    
    # Search for flights from Warsaw to London
    print("Searching for flights from WAW to STN...")
    raw_data = scraper.search_flights(
        origin='WAW',
        destination='STN',
        date_out='2025-05-15',
        adults=1
    )
    
    # Parse and display results
    flights = scraper.parse_flights(raw_data)
    
    print(f"\nFound {len(flights)} flights:")
    for flight in flights[:5]:  # Show first 5
        print(f"  {flight['origin']} -> {flight['destination']}")
        print(f"  Date: {flight['departure_date']}, Time: {flight['departure_time']}")
        print(f"  Price: {flight['price']} {flight['currency']}")
        print(f"  Flight: {flight['flight_number']}\n")


if __name__ == '__main__':
    main()
