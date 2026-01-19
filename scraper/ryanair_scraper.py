"""
Ryanair API Scraper

Uses the official ryanair-py library to query Ryanair's internal API
for cheap ROUND-TRIP flights from Polish airports.

Usage:
    from scraper.ryanair_scraper import RyanairScraper
    
    scraper = RyanairScraper()
    deals = scraper.scan_all_polish_airports(max_price=150)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from ryanair import Ryanair


@dataclass
class RyanairDeal:
    """A round-trip flight deal from Ryanair API"""
    origin: str
    destination: str
    price: float  # Total price for round-trip
    currency: str
    departure_time: datetime
    return_time: datetime = None  # Return flight time
    origin_full: str = ""
    destination_full: str = ""
    airline: str = "Ryanair"
    source: str = "ryanair_api"
    booking_url: str = ""
    
    def __post_init__(self):
        # Generate booking URL for round-trip
        if not self.booking_url and self.departure_time:
            date_out = self.departure_time.strftime('%Y-%m-%d')
            date_in = self.return_time.strftime('%Y-%m-%d') if self.return_time else ''
            
            self.booking_url = (
                f"https://www.ryanair.com/pl/pl/trip/flights/select?"
                f"adults=1&teens=0&children=0&infants=0&"
                f"dateOut={date_out}&dateIn={date_in}&"
                f"originIata={self.origin}&destinationIata={self.destination}&"
                f"isReturn=true"
            )


# Polish airports served by Ryanair
POLISH_AIRPORTS = {
    'WAW': 'Warszawa Chopin',
    'WMI': 'Warszawa Modlin',
    'KRK': 'Kraków',
    'KTW': 'Katowice',
    'GDN': 'Gdańsk',
    'WRO': 'Wrocław',
    'POZ': 'Poznań',
    'RZE': 'Rzeszów',
    'SZZ': 'Szczecin',
    'BZG': 'Bydgoszcz',
    'LCJ': 'Łódź',
}


class RyanairScraper:
    """Scraper for Ryanair cheap ROUND-TRIP flights using official API"""
    
    def __init__(self, currency: str = 'PLN'):
        self.currency = currency
        self.api = Ryanair(currency=currency)
        self.deals: List[RyanairDeal] = []
    
    def scan_airport(
        self,
        origin: str,
        max_price: float = 150,
        days_ahead_min: int = 7,
        days_ahead_max: int = 60,
        min_stay_days: int = 2,
        max_stay_days: int = 7
    ) -> List[RyanairDeal]:
        """
        Scan a single airport for cheap ROUND-TRIP flights.
        
        Args:
            origin: IATA code (e.g., 'KRK')
            max_price: Maximum TOTAL price for round-trip in PLN
            days_ahead_min: Start search X days from now
            days_ahead_max: End search X days from now
            min_stay_days: Minimum stay duration
            max_stay_days: Maximum stay duration
            
        Returns:
            List of RyanairDeal objects (round-trip)
        """
        deals = []
        
        date_from = datetime.now() + timedelta(days=days_ahead_min)
        date_to = datetime.now() + timedelta(days=days_ahead_max)
        
        # Return dates: from min_stay_days after date_from to max_stay_days after date_to
        return_date_from = date_from + timedelta(days=min_stay_days)
        return_date_to = date_to + timedelta(days=max_stay_days)
        
        try:
            # Use get_cheapest_return_flights for round-trip
            flights = self.api.get_cheapest_return_flights(
                source_airport=origin,
                date_from=date_from,
                date_to=date_to,
                return_date_from=return_date_from,
                return_date_to=return_date_to,
                max_price=max_price
            )
            
            for f in flights:
                deal = RyanairDeal(
                    origin=f.outbound.origin,
                    destination=f.outbound.destination,
                    price=f.totalPrice,  # Total round-trip price
                    currency=f.outbound.currency,
                    departure_time=f.outbound.departureTime,
                    return_time=f.inbound.departureTime if hasattr(f, 'inbound') else None,
                    origin_full=POLISH_AIRPORTS.get(f.outbound.origin, f.outbound.origin),
                    destination_full=f.outbound.destinationFull if hasattr(f.outbound, 'destinationFull') else f.outbound.destination
                )
                deals.append(deal)
                
        except Exception as e:
            print(f"  ⚠️ Error scanning {origin}: {e}")
        
        return deals
    
    def scan_all_polish_airports(
        self,
        max_price: float = 150,
        days_ahead_min: int = 7,
        days_ahead_max: int = 60,
        airports: Optional[List[str]] = None
    ) -> List[RyanairDeal]:
        """
        Scan all Polish airports for cheap Ryanair flights.
        
        Args:
            max_price: Maximum price in PLN
            days_ahead_min: Start search X days from now
            days_ahead_max: End search X days from now
            airports: Optional list of specific airports to scan
            
        Returns:
            List of RyanairDeal objects sorted by price
        """
        self.deals = []
        
        airports_to_scan = airports or list(POLISH_AIRPORTS.keys())
        
        print(f"\n✈️ RYANAIR DEAL SCANNER")
        print(f"=" * 50)
        print(f"💰 Max price: {max_price} {self.currency}")
        print(f"📅 Period: {days_ahead_min}-{days_ahead_max} days ahead")
        print(f"🛫 Airports: {', '.join(airports_to_scan)}")
        print(f"=" * 50)
        
        def _scan_worker(airport_code):
            print(f"\n📍 Scanning {airport_code} ({POLISH_AIRPORTS.get(airport_code, airport_code)})...")
            
            deals = self.scan_airport(
                airport_code,
                max_price=max_price,
                days_ahead_min=days_ahead_min,
                days_ahead_max=days_ahead_max
            )
            
            print(f"   Found {len(deals)} cheap flights ({airport_code})")
            return deals

        with ThreadPoolExecutor(max_workers=10) as executor:
            future_to_airport = {
                executor.submit(_scan_worker, airport): airport
                for airport in airports_to_scan
            }

            for future in as_completed(future_to_airport):
                try:
                    airport_deals = future.result()
                    self.deals.extend(airport_deals)
                except Exception as exc:
                    print(f"   ⚠️ Worker exception: {exc}")
        
        # Sort by price
        self.deals.sort(key=lambda d: d.price)
        
        print(f"\n{'=' * 50}")
        print(f"✅ TOTAL: {len(self.deals)} cheap flights found!")
        
        return self.deals
    
    def get_best_deals(self, limit: int = 10) -> List[RyanairDeal]:
        """Get the cheapest deals"""
        return sorted(self.deals, key=lambda d: d.price)[:limit]
    
    def print_deals(self, limit: int = 20):
        """Print deals in a nice format"""
        print(f"\n{'=' * 60}")
        print(f"🎯 TOP {min(limit, len(self.deals))} RYANAIR ROUND-TRIP DEALS")
        print(f"{'=' * 60}")
        
        for i, deal in enumerate(self.deals[:limit], 1):
            print(f"\n{i}. {deal.origin} ↔ {deal.destination}")
            print(f"   💰 {deal.price:.0f} {deal.currency} (round-trip)")
            if deal.departure_time:
                out_date = deal.departure_time.strftime('%d.%m')
            else:
                out_date = '?'
            if deal.return_time:
                in_date = deal.return_time.strftime('%d.%m')
            else:
                in_date = '?'
            print(f"   📅 {out_date} → {in_date}")
            print(f"   🔗 {deal.booking_url[:60]}...")


# === TEST ===
def test():
    print("🧪 Testing Ryanair ROUND-TRIP Scraper...")
    
    scraper = RyanairScraper()
    
    # Scan major Polish airports for round-trip deals
    deals = scraper.scan_all_polish_airports(
        max_price=300,  # Max 300 PLN for round-trip
        days_ahead_min=7,
        days_ahead_max=45,
        airports=['KRK', 'WAW', 'KTW']  # Major airports
    )
    
    # Print best deals
    scraper.print_deals(limit=15)


if __name__ == '__main__':
    test()
