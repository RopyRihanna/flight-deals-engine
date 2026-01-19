"""
Async Scanner for Pearl Hunter

Uses asyncio and aiohttp for parallel API requests.
Can scan multiple routes simultaneously (10-20x faster than sync).
"""

import asyncio
import aiohttp
import os
import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class AsyncFlightScanner:
    """
    Async flight scanner using aiohttp for parallel requests.
    
    Benefits:
    - 10-20x faster than synchronous scanning
    - Respects rate limits with semaphore
    - Graceful error handling
    """
    
    def __init__(self, max_concurrent: int = 5):
        """
        Initialize async scanner.
        
        Args:
            max_concurrent: Maximum concurrent API requests (default 5 to respect rate limits)
        """
        self.api_key = os.getenv('SERPAPI_KEY')
        if not self.api_key:
            raise ValueError("SERPAPI_KEY not found in environment variables")
        
        self.max_concurrent = max_concurrent
        self.base_url = "https://serpapi.com/search"
        self._request_count = 0
        self._error_count = 0
    
    async def search_flight(
        self,
        session: aiohttp.ClientSession,
        semaphore: asyncio.Semaphore,
        origin: str,
        destination: str,
        date_out: str,
        date_in: Optional[str] = None,
        adults: int = 1,
        currency: str = "PLN"
    ) -> Dict:
        """
        Search for a single flight asynchronously.
        
        Args:
            session: aiohttp session
            semaphore: Concurrency limiter
            origin: Origin airport code
            destination: Destination airport code
            date_out: Departure date (YYYY-MM-DD)
            date_in: Return date (optional)
            adults: Number of adults
            currency: Currency code
            
        Returns:
            Dict with flight results or empty dict on error
        """
        params = {
            "engine": "google_flights",
            "departure_id": origin,
            "arrival_id": destination,
            "outbound_date": date_out,
            "adults": adults,
            "currency": currency,
            "hl": "pl",
            "api_key": self.api_key
        }
        
        if date_in:
            params["return_date"] = date_in
            params["type"] = "1"  # Round trip
        else:
            params["type"] = "2"  # One way
        
        async with semaphore:
            try:
                self._request_count += 1
                async with session.get(self.base_url, params=params, timeout=30) as response:
                    if response.status == 429:
                        logger.warning(f"Rate limited on {origin}→{destination}, waiting...")
                        await asyncio.sleep(5)
                        return await self.search_flight(
                            session, semaphore, origin, destination, 
                            date_out, date_in, adults, currency
                        )
                    elif response.status != 200:
                        logger.error(f"API error {response.status} for {origin}→{destination}")
                        self._error_count += 1
                        return {}
                    
                    data = await response.json()
                    return data
                    
            except asyncio.TimeoutError:
                logger.error(f"Timeout for {origin}→{destination}")
                self._error_count += 1
                return {}
            except Exception as e:
                logger.error(f"Error for {origin}→{destination}: {e}")
                self._error_count += 1
                return {}
    
    async def search_routes(
        self,
        routes: List[Tuple[str, str, str, Optional[str]]],
        progress_callback=None
    ) -> List[Dict]:
        """
        Search multiple routes in parallel.
        
        Args:
            routes: List of (origin, destination, date_out, date_in) tuples
            progress_callback: Optional callback(completed, total) for progress updates
            
        Returns:
            List of results for each route
        """
        semaphore = asyncio.Semaphore(self.max_concurrent)
        results = []
        completed = 0
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            for route in routes:
                origin, destination, date_out, date_in = route
                task = self.search_flight(
                    session, semaphore, origin, destination, date_out, date_in
                )
                tasks.append(task)
            
            # Process results as they complete
            for task in asyncio.as_completed(tasks):
                result = await task
                results.append(result)
                completed += 1
                
                if progress_callback:
                    progress_callback(completed, len(routes))
        
        return results
    
    def parse_flights(self, raw_data: Dict) -> List[Dict]:
        """
        Parse SerpAPI response into standardized flight format.
        Same implementation as sync scraper for compatibility.
        """
        flights = []
        
        all_flights = []
        all_flights.extend(raw_data.get('best_flights', []))
        all_flights.extend(raw_data.get('other_flights', []))
        
        if not all_flights:
            return flights
        
        for flight_option in all_flights:
            legs = flight_option.get('flights', [])
            
            if not legs:
                continue
            
            first_leg = legs[0]
            last_leg = legs[-1]
            
            airline = first_leg.get('airline', 'Unknown')
            departure_airport = first_leg.get('departure_airport', {})
            origin_code = departure_airport.get('id', '')
            departure_time_str = departure_airport.get('time', '')
            
            arrival_airport = last_leg.get('arrival_airport', {})
            destination_code = arrival_airport.get('id', '')
            
            departure_date = ''
            departure_time = ''
            if departure_time_str:
                parts = departure_time_str.split('T') if 'T' in departure_time_str else departure_time_str.split(' ')
                if len(parts) >= 2:
                    departure_date = parts[0]
                    departure_time = parts[1][:5] if len(parts[1]) >= 5 else parts[1]
            
            price = flight_option.get('price', 0)
            flight_numbers = [leg.get('flight_number', '') for leg in legs if leg.get('flight_number')]
            
            flight_info = {
                'airline': airline,
                'origin': origin_code,
                'destination': destination_code,
                'departure_date': departure_date,
                'departure_time': departure_time,
                'price': float(price) if price else 0.0,
                'currency': 'PLN',
                'flight_number': ', '.join(flight_numbers) if flight_numbers else 'N/A',
                'duration': flight_option.get('total_duration', 0),
                'stops': len(legs) - 1,
                'booking_token': flight_option.get('booking_token', ''),
            }
            
            flights.append(flight_info)
        
        return flights
    
    @property
    def stats(self) -> Dict:
        """Get scanner statistics"""
        return {
            'requests': self._request_count,
            'errors': self._error_count,
            'success_rate': (
                (self._request_count - self._error_count) / self._request_count * 100
                if self._request_count > 0 else 0
            )
        }


async def scan_routes_async(
    routes: List[Tuple[str, str, str, Optional[str]]],
    max_concurrent: int = 5,
    progress_callback=None
) -> List[Dict]:
    """
    Convenience function for async route scanning.
    
    Usage:
        routes = [
            ('WAW', 'BCN', '2026-01-15', '2026-01-18'),
            ('KRK', 'BGY', '2026-01-15', '2026-01-18'),
        ]
        results = asyncio.run(scan_routes_async(routes))
    """
    scanner = AsyncFlightScanner(max_concurrent)
    results = await scanner.search_routes(routes, progress_callback)
    return results


def run_async_scan(routes: List[Tuple[str, str, str, Optional[str]]]) -> List[Dict]:
    """
    Run async scan from synchronous code.
    
    Usage:
        routes = [('WAW', 'BCN', '2026-01-15', '2026-01-18')]
        results = run_async_scan(routes)
    """
    return asyncio.run(scan_routes_async(routes))


if __name__ == '__main__':
    # Demo
    print("🚀 Async Flight Scanner Demo")
    
    # Test routes
    routes = [
        ('WAW', 'BCN', '2026-01-15', '2026-01-18'),
        ('KRK', 'BGY', '2026-01-15', '2026-01-18'),
        ('GDN', 'LTN', '2026-01-15', '2026-01-18'),
    ]
    
    def progress(completed, total):
        print(f"  Progress: {completed}/{total}")
    
    print(f"\nScanning {len(routes)} routes...")
    
    scanner = AsyncFlightScanner(max_concurrent=3)
    results = asyncio.run(scanner.search_routes(routes, progress))
    
    print(f"\n✅ Results:")
    for i, result in enumerate(results):
        flights = scanner.parse_flights(result)
        print(f"  Route {i+1}: {len(flights)} flights found")
    
    print(f"\n📊 Stats: {scanner.stats}")
