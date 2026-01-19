"""
Azair Scraper

Azair is a simple flight aggregator that shows LCC prices including Wizz Air.
No anti-bot protection - direct HTTP requests work perfectly.

Usage:
    from scraper.azair_scraper import AzairScraper
    
    scraper = AzairScraper()
    deals = scraper.search_cheap_flights('WAW', max_price=200)
"""

import requests
from bs4 import BeautifulSoup
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional
import re


@dataclass
class AzairDeal:
    """A flight deal from Azair"""
    origin: str
    destination: str
    price: float
    currency: str = "PLN"
    departure_date: str = ""
    return_date: str = ""
    airline: str = ""
    duration: str = ""
    source: str = "azair"
    booking_url: str = ""


# Polish airports
POLISH_AIRPORTS = {
    'WAW': 'Warszawa [WAW]',
    'WMI': 'Modlin [WMI]',
    'KRK': 'Kraków [KRK]',
    'KTW': 'Katowice [KTW]',
    'GDN': 'Gdańsk [GDN]',
    'WRO': 'Wrocław [WRO]',
    'POZ': 'Poznań [POZ]',
    'RZE': 'Rzeszów [RZE]',
    'SZZ': 'Szczecin [SZZ]',
    'LCJ': 'Łódź [LCJ]',
}


class AzairScraper:
    """Scraper for Azair - simple aggregator with Wizz Air and other LCC"""
    
    BASE_URL = "https://www.azair.eu/azfin.php"
    
    def __init__(self, currency: str = 'PLN'):
        self.currency = currency
        self.deals: List[AzairDeal] = []
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'pl-PL,pl;q=0.9'
        })
    
    def search_cheap_flights(
        self,
        origin: str,
        destination: str = "anywhere",
        max_price: float = 200,
        days_range: int = 60,
        min_days: int = 2,
        max_days: int = 7,
        oneway: bool = False
    ) -> List[AzairDeal]:
        """
        Search for cheap flights on Azair.
        
        Args:
            origin: IATA code (e.g., 'WAW') or full name
            destination: IATA code or 'anywhere' for all destinations
            max_price: Maximum price in PLN
            days_range: How many days ahead to search
            min_days: Minimum trip duration
            max_days: Maximum trip duration
            oneway: True for one-way, False for return
            
        Returns:
            List of AzairDeal objects
        """
        # Format origin
        if origin in POLISH_AIRPORTS:
            src_airport = POLISH_AIRPORTS[origin]
        else:
            src_airport = origin
        
        # Calculate dates
        dep_date = datetime.now().strftime('%Y-%m-%d')
        arr_month = (datetime.now() + timedelta(days=days_range)).strftime('%Y-%m-01')
        
        # Build params
        params = {
            'searchtype': 'flexi',
            'tp': '0',
            'isOneway': 'oneway' if oneway else 'return',
            'srcAirport': src_airport,
            'srcTypedText': origin.lower(),
            'srcFreeTypedText': '',
            'srcMC': '',
            'dstAirport': '' if destination == 'anywhere' else destination,
            'anywhere': 'true' if destination == 'anywhere' else '',
            'dstTypedText': '',
            'dstFreeTypedText': '',
            'dstMC': '',
            'depmonth': dep_date[:7],
            'arrmonth': arr_month[:7],
            'minDaysStay': str(min_days),
            'maxDaysStay': str(max_days),
            'adults': '1',
            'children': '0',
            'infants': '0',
            'maxCh498': str(int(max_price)),
            'currency': self.currency,
            'lang': 'pl'
        }
        
        print(f"  🔍 Searching Azair: {origin} → {destination}...")
        
        try:
            response = self.session.get(self.BASE_URL, params=params, timeout=30)
            response.raise_for_status()
            
            deals = self._parse_results(response.text, origin)
            print(f"  ✅ Found {len(deals)} deals")
            
            return deals
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
            return []
    
    def _parse_results(self, html: str, origin: str) -> List[AzairDeal]:
        """Parse Azair search results HTML"""
        deals = []
        soup = BeautifulSoup(html, 'html.parser')
        
        # Azair uses table rows for results
        # Look for result rows
        result_rows = soup.select('div.result, tr.result, div.list, p.result')
        
        # Also try finding price spans
        if not result_rows:
            # Alternative: find all elements containing price info
            result_rows = soup.find_all(['div', 'tr', 'p'], class_=lambda x: x and 'found' in str(x).lower())
        
        # Parse text-based results (Azair often shows plain text)
        text = soup.get_text()
        
        # Look for price patterns like "199 PLN" or "€49"
        price_pattern = r'(\d+(?:[.,]\d{2})?)\s*(PLN|EUR|zł|€)'
        prices = re.findall(price_pattern, text)
        
        # Look for route patterns like "WAW → BCN" or "WAW - Barcelona"
        route_pattern = r'([A-Z]{3})\s*[→\-–]\s*([A-Z]{3}|\w+)'
        routes = re.findall(route_pattern, text)
        
        # Look for airline names
        airlines_found = []
        for airline in ['Wizz Air', 'Ryanair', 'easyJet', 'Vueling', 'W6', 'FR', 'U2']:
            if airline.lower() in text.lower():
                airlines_found.append(airline)
        
        # Try to extract structured results
        # Find all links that look like booking links
        links = soup.find_all('a', href=True)
        for link in links:
            href = link.get('href', '')
            link_text = link.get_text()
            
            # Check if it's a booking/result link
            if any(airline.lower() in href.lower() for airline in ['wizzair', 'ryanair', 'book']):
                # Extract price from nearby text
                parent_text = link.parent.get_text() if link.parent else link_text
                price_match = re.search(r'(\d+(?:[.,]\d{2})?)\s*(PLN|EUR)', parent_text)
                
                if price_match:
                    price = float(price_match.group(1).replace(',', '.'))
                    currency = price_match.group(2)
                    
                    # Extract destination from link or text
                    dest_match = re.search(r'([A-Z]{3})', link_text)
                    dest = dest_match.group(1) if dest_match else 'Unknown'
                    
                    # Determine airline
                    airline = 'Wizz Air' if 'wizz' in href.lower() else 'Ryanair' if 'ryanair' in href.lower() else ''
                    
                    deal = AzairDeal(
                        origin=origin,
                        destination=dest,
                        price=price,
                        currency=currency,
                        airline=airline,
                        booking_url=href if href.startswith('http') else f"https://www.azair.eu/{href}"
                    )
                    deals.append(deal)
        
        # If no structured results, try to parse the summary line
        summary = soup.select_one('.summary, .found, #foundflights')
        if summary:
            summary_text = summary.get_text()
            print(f"    Summary: {summary_text[:100]}...")
        
        return deals
    
    def scan_from_airport(
        self,
        origin: str,
        max_price: float = 200,
        days_range: int = 45
    ) -> List[AzairDeal]:
        """
        Scan all destinations from an airport.
        """
        print(f"\n✈️ AZAIR DEAL SCANNER")
        print(f"=" * 50)
        print(f"💰 Max price: {max_price} {self.currency}")
        print(f"🛫 Origin: {origin}")
        print(f"🎯 Destination: Anywhere")
        print(f"=" * 50)
        
        deals = self.search_cheap_flights(
            origin=origin,
            destination='anywhere',
            max_price=max_price,
            days_range=days_range
        )
        
        self.deals = sorted(deals, key=lambda d: d.price)
        
        print(f"\n{'=' * 50}")
        print(f"✅ TOTAL: {len(self.deals)} cheap flights found!")
        
        return self.deals
    
    def print_deals(self, limit: int = 15):
        """Print deals in a nice format"""
        print(f"\n{'=' * 60}")
        print(f"🌐 TOP {min(limit, len(self.deals))} AZAIR DEALS (incl. Wizz Air)")
        print(f"{'=' * 60}")
        
        if not self.deals:
            print("No deals found.")
            return
        
        for i, deal in enumerate(self.deals[:limit], 1):
            print(f"\n{i}. {deal.origin} → {deal.destination}")
            print(f"   💰 {deal.price:.0f} {deal.currency}")
            if deal.airline:
                print(f"   ✈️ {deal.airline}")
            if deal.departure_date:
                print(f"   📅 {deal.departure_date}")
            if deal.booking_url:
                print(f"   🔗 {deal.booking_url[:50]}...")


# === TEST ===
def test():
    print("🧪 Testing Azair Scraper...")
    print("🌐 Azair shows Wizz Air, Ryanair, easyJet and more\n")
    
    scraper = AzairScraper()
    
    # Scan from Warsaw
    deals = scraper.scan_from_airport(
        origin='WAW',
        max_price=200,
        days_range=45
    )
    
    scraper.print_deals(limit=10)


if __name__ == '__main__':
    test()
