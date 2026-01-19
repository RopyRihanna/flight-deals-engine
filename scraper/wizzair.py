"""
Wizz Air Scraper Module

Like Ryanair, Wizz Air doesn't provide a public API. This module reverse-engineers
the internal endpoints used by their website.

The Wizz Air website makes requests to their search API which returns JSON data.

Example internal endpoint:
https://be.wizzair.com/*/api/search/search

This is more complex than Ryanair because:
1. They use POST requests with JSON payloads
2. The endpoint structure can vary
3. They have stronger anti-bot measures
"""

import requests
from typing import Dict, List, Optional
from datetime import datetime
import json


class WizzAirScraper:
    SEARCH_URL = "https://be.wizzair.com/*/api/search/search"
    
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Content-Type': 'application/json',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'pl-PL,pl;q=0.9',
        'Origin': 'https://wizzair.com',
        'Referer': 'https://wizzair.com/',
    }
    
    def __init__(self):
        """Initialize the scraper"""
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
        infants: int = 0
    ) -> Dict:
        """
        Search for flights using Wizz Air's internal search API
        
        Args:
            origin: Origin airport IATA code (e.g., 'WAW')
            destination: Destination airport IATA code (e.g., 'FCO')
            date_out: Departure date in YYYY-MM-DD format
            date_in: Return date in YYYY-MM-DD format (None for one-way)
            adults: Number of adults
            children: Number of children (2-11 years)
            infants: Number of infants (0-2 years)
            
        Returns:
            Dict containing flight search results
        """
        # Wizz Air uses a POST request with JSON payload
        payload = {
            "flightList": [
                {
                    "departureStation": origin,
                    "arrivalStation": destination,
                    "from": date_out
                }
            ],
            "adultCount": adults,
            "childCount": children,
            "infantCount": infants,
            "wdc": True,  # Wizz Discount Club
            "rescueFare": False
        }
        
        # Add return flight if provided
        if date_in:
            payload["flightList"].append({
                "departureStation": destination,
                "arrivalStation": origin,
                "from": date_in
            })
        
        try:
            response = self.session.post(
                self.SEARCH_URL,
                json=payload,
                timeout=15
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching Wizz Air data: {e}")
            return {}
    
    def parse_flights(self, raw_data: Dict) -> List[Dict]:
        """
        Parse the raw API response into a clean list of flight options
        
        Args:
            raw_data: Raw JSON response from the search endpoint
            
        Returns:
            List of flight dictionaries with relevant information
        """
        flights = []
        
        if not raw_data or 'outboundFlights' not in raw_data:
            return flights
        
        for flight in raw_data.get('outboundFlights', []):
            departure_station = flight.get('departureStation')
            arrival_station = flight.get('arrivalStation')
            departure_datetime = flight.get('departureDateTime')
            arrival_datetime = flight.get('arrivalDateTime')
            
            # Get price information
            price_info = flight.get('price', {})
            amount = price_info.get('amount')
            currency = price_info.get('currencyCode', 'PLN')
            
            flight_info = {
                'origin': departure_station,
                'destination': arrival_station,
                'departure_datetime': departure_datetime,
                'arrival_datetime': arrival_datetime,
                'flight_number': flight.get('flightNumber'),
                'price': amount,
                'currency': currency,
                'departure_date': departure_datetime.split('T')[0] if departure_datetime else None,
                'departure_time': departure_datetime.split('T')[1][:5] if departure_datetime and 'T' in departure_datetime else None,
            }
            
            flights.append(flight_info)
        
        return flights


def main():
    """Example usage"""
    scraper = WizzAirScraper()
    
    # Search for flights from Warsaw to Rome
    print("Searching for Wizz Air flights from WAW to FCO...")
    raw_data = scraper.search_flights(
        origin='WAW',
        destination='FCO',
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
