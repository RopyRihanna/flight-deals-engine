"""
AviationStack API Scraper

Provides real-time flight data from AviationStack API.
Used as secondary source alongside SerpAPI.
"""

import requests
from typing import Dict, List, Optional
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()


class AviationStackScraper:
    """Scraper for AviationStack API - real-time flight information"""
    
    BASE_URL = "http://api.aviationstack.com/v1"
    
    def __init__(self):
        self.api_key = os.getenv('AVIATIONSTACK_API_KEY')
        if not self.api_key:
            raise ValueError("AVIATIONSTACK_API_KEY not found in environment")
        
        # Track API usage
        self.requests_made = 0
        self.monthly_limit = 100  # Free tier limit
    
    def search_flights(
        self,
        departure_iata: str = None,
        arrival_iata: str = None,
        airline_iata: str = None,
        flight_date: str = None,
        limit: int = 10
    ) -> Dict:
        """
        Search for flights using AviationStack API
        
        Args:
            departure_iata: Departure airport code (e.g., 'WAW')
            arrival_iata: Arrival airport code (e.g., 'BCN')
            airline_iata: Airline IATA code (e.g., 'W6' for Wizz Air)
            flight_date: Date in YYYY-MM-DD format
            limit: Max results to return
            
        Returns:
            API response with flight data
        """
        params = {
            'access_key': self.api_key,
            'limit': limit
        }
        
        if departure_iata:
            params['dep_iata'] = departure_iata
        if arrival_iata:
            params['arr_iata'] = arrival_iata
        if airline_iata:
            params['airline_iata'] = airline_iata
        if flight_date:
            params['flight_date'] = flight_date
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/flights",
                params=params,
                timeout=15
            )
            
            self.requests_made += 1
            
            # Check usage
            if self.requests_made >= self.monthly_limit * 0.8:
                print(f"⚠️  API Usage Warning: {self.requests_made}/{self.monthly_limit} requests used")
            
            if response.status_code == 200:
                return response.json()
            else:
                print(f"❌ AviationStack error: {response.status_code}")
                return {'error': response.text}
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Request failed: {e}")
            return {'error': str(e)}
    
    def get_airlines(self, search: str = None) -> Dict:
        """Get list of airlines"""
        params = {'access_key': self.api_key}
        if search:
            params['search'] = search
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/airlines",
                params=params,
                timeout=10
            )
            self.requests_made += 1
            return response.json() if response.status_code == 200 else {}
        except:
            return {}
    
    def get_airports(self, search: str = None) -> Dict:
        """Get list of airports"""
        params = {'access_key': self.api_key}
        if search:
            params['search'] = search
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/airports",
                params=params,
                timeout=10
            )
            self.requests_made += 1
            return response.json() if response.status_code == 200 else {}
        except:
            return {}
    
    def parse_flights(self, raw_data: Dict) -> List[Dict]:
        """
        Parse AviationStack response into standardized format
        
        Note: AviationStack provides flight schedules, not prices.
        For prices, we still need SerpAPI.
        """
        flights = []
        
        if 'error' in raw_data or 'data' not in raw_data:
            return flights
        
        for flight in raw_data.get('data', []):
            departure = flight.get('departure', {})
            arrival = flight.get('arrival', {})
            airline_info = flight.get('airline', {})
            flight_info = flight.get('flight', {})
            
            parsed = {
                'flight_number': flight_info.get('iata', 'N/A'),
                'airline': airline_info.get('name', 'Unknown'),
                'airline_iata': airline_info.get('iata', ''),
                'origin': departure.get('iata', ''),
                'origin_airport': departure.get('airport', ''),
                'destination': arrival.get('iata', ''),
                'destination_airport': arrival.get('airport', ''),
                'departure_date': departure.get('scheduled', '')[:10] if departure.get('scheduled') else '',
                'departure_time': departure.get('scheduled', '')[11:16] if departure.get('scheduled') else '',
                'arrival_time': arrival.get('scheduled', '')[11:16] if arrival.get('scheduled') else '',
                'status': flight.get('flight_status', 'unknown'),
                'delay': departure.get('delay', 0),
                # Note: AviationStack doesn't provide prices
                'price': None,
                'currency': None,
            }
            
            flights.append(parsed)
        
        return flights
    
    def get_usage_stats(self) -> Dict:
        """Get API usage statistics"""
        return {
            'requests_made': self.requests_made,
            'monthly_limit': self.monthly_limit,
            'remaining': self.monthly_limit - self.requests_made,
            'usage_percent': (self.requests_made / self.monthly_limit) * 100,
            'warning': self.requests_made >= self.monthly_limit * 0.8
        }


def main():
    """Test AviationStack API"""
    try:
        scraper = AviationStackScraper()
        
        print("=" * 60)
        print("AviationStack API Test")
        print("=" * 60)
        
        # Test: Get flights from Warsaw
        print("\n🔍 Searching flights from WAW...")
        result = scraper.search_flights(departure_iata='WAW', limit=5)
        
        if 'error' not in result:
            flights = scraper.parse_flights(result)
            print(f"✓ Found {len(flights)} flights\n")
            
            for f in flights[:3]:
                print(f"  {f['flight_number']}: {f['origin']} → {f['destination']}")
                print(f"    Airline: {f['airline']}")
                print(f"    Status: {f['status']}")
                print()
        else:
            print(f"Error: {result.get('error')}")
        
        # Show usage stats
        stats = scraper.get_usage_stats()
        print(f"\n📊 API Usage: {stats['requests_made']}/{stats['monthly_limit']}")
        print(f"   Remaining: {stats['remaining']} requests")
        
    except ValueError as e:
        print(f"❌ {e}")


if __name__ == '__main__':
    main()
