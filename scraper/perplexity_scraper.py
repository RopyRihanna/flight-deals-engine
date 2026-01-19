#!/usr/bin/env python3
"""
Perplexity AI Flight Deal Scraper

Uses Perplexity's web search capabilities to find flight deals
from multiple sources without traditional scraping limitations.

Features:
- No anti-bot blocks
- Aggregates multiple sources
- Real-time web search
- Structured deal extraction
"""

import os
import re
import json
import requests
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


@dataclass
class PerplexityDeal:
    """A flight deal found by Perplexity"""
    origin: str
    destination: str
    price: float
    currency: str = "PLN"
    airline: str = ""
    dates: str = ""
    source: str = "perplexity"
    description: str = ""
    url: str = ""
    found_at: str = ""
    
    def to_dict(self) -> dict:
        return {
            'origin': self.origin,
            'destination': self.destination,
            'price': self.price,
            'currency': self.currency,
            'airline': self.airline,
            'dates': self.dates,
            'source': self.source,
            'description': self.description,
            'url': self.url,
            'found_at': self.found_at
        }


class PerplexityScraper:
    """
    Scraper that uses Perplexity AI to find flight deals.
    
    Perplexity's online models can search the web in real-time,
    making it perfect for finding deals from multiple sources.
    """
    
    BASE_URL = "https://api.perplexity.ai/chat/completions"
    
    # Models with web search capability
    MODELS = {
        'fast': 'sonar',
        'balanced': 'sonar-pro',
        'reasoning': 'sonar-reasoning'
    }
    
    def __init__(self, api_key: str = None, model: str = 'balanced'):
        self.api_key = api_key or os.getenv('PERPLEXITY_API_KEY')
        self.model = self.MODELS.get(model, self.MODELS['balanced'])
        self.deals: List[PerplexityDeal] = []
        
        if not self.api_key:
            print("⚠️ PERPLEXITY_API_KEY not set in .env")
    
    def search(self, query: str, max_tokens: int = 1000) -> str:
        """
        Search the web using Perplexity.
        
        Args:
            query: Search query
            max_tokens: Maximum response length
            
        Returns:
            Response text from Perplexity
        """
        if not self.api_key:
            return ""
        
        try:
            response = requests.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": query}],
                    "max_tokens": max_tokens,
                    "temperature": 0.2  # Lower = more factual
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('choices', [{}])[0].get('message', {}).get('content', '')
            else:
                print(f"❌ Perplexity API error: {response.status_code}")
                return ""
                
        except Exception as e:
            print(f"❌ Perplexity error: {e}")
            return ""
    
    def find_cheap_flights(
        self,
        origins: List[str] = None,
        max_price: float = 500,
        destinations: str = "ciepłe kraje",
        timeframe: str = "najbliższe 2 miesiące"
    ) -> List[PerplexityDeal]:
        """
        Find cheap flights using web search.
        
        Args:
            origins: Origin airports (default: Polish airports)
            max_price: Maximum price in PLN
            destinations: Destination description
            timeframe: When to travel
            
        Returns:
            List of found deals
        """
        origins = origins or ['Warszawa', 'Kraków', 'Katowice', 'Gdańsk', 'Wrocław']
        origins_str = ', '.join(origins)
        
        query = f"""Znajdź najtańsze loty z Polski ({origins_str}) do {destinations} w {timeframe}.

Szukaj na stronach: Ryanair, Wizz Air, Fly4free forum, SecretFlying, Google Flights.

Dla każdej znalezionej okazji podaj w formacie JSON:
- origin: kod IATA lotniska wylotu
- destination: kod IATA lotniska przylotu  
- price: cena w liczbach
- currency: PLN lub EUR
- airline: nazwa linii
- dates: przykładowe daty
- url: link do rezerwacji lub oferty

Podaj TYLKO loty do {max_price} PLN w obie strony.
Odpowiedz TYLKO tablicą JSON, bez dodatkowego tekstu."""

        print(f"\n🔍 Searching for flights to {destinations}...")
        
        response = self.search(query, max_tokens=2000)
        
        if response:
            self.deals = self._parse_deals(response)
            print(f"   ✅ Found {len(self.deals)} deals")
        
        return self.deals
    
    def find_error_fares(self) -> List[PerplexityDeal]:
        """Find error fares and mistake fares from the web."""
        
        query = """Znajdź aktualne error fares i błędy cenowe lotów z Polski lub do Polski.

Szukaj na: SecretFlying, Fly4free, FlyerTalk, TheFlightDeal.

Dla każdej okazji podaj w formacie JSON:
- origin: kod IATA
- destination: kod IATA
- price: cena
- currency: waluta
- airline: linia lotnicza
- dates: dostępne daty
- description: krótki opis błędu
- url: link

Podaj TYLKO potwierdzone, aktualne error fares.
Odpowiedz TYLKO tablicą JSON."""

        print("\n🎯 Searching for error fares...")
        
        response = self.search(query, max_tokens=2000)
        
        if response:
            self.deals = self._parse_deals(response)
            print(f"   ✅ Found {len(self.deals)} error fares")
        
        return self.deals
    
    def find_deals_by_destination(self, destination: str, max_price: float = 500) -> List[PerplexityDeal]:
        """Find deals to a specific destination."""
        
        query = f"""Znajdź najtańsze loty z Polski do {destination} w najbliższych 3 miesiącach.

Sprawdź: Ryanair, Wizz Air, Google Flights, Skyscanner.

Podaj w formacie JSON:
- origin: kod IATA (polskie lotnisko)
- destination: kod IATA ({destination})
- price: cena do {max_price} PLN
- currency: PLN
- airline: linia
- dates: daty
- url: link

Odpowiedz TYLKO tablicą JSON."""

        print(f"\n🔍 Searching for flights to {destination}...")
        
        response = self.search(query, max_tokens=1500)
        
        if response:
            self.deals = self._parse_deals(response)
            print(f"   ✅ Found {len(self.deals)} deals to {destination}")
        
        return self.deals
    
    def find_weekend_deals(self, max_price: float = 300) -> List[PerplexityDeal]:
        """Find weekend getaway deals."""
        
        query = f"""Znajdź najtańsze loty weekendowe z Polski (piątek-niedziela lub sobota-poniedziałek) 
w najbliższych 6 tygodniach.

Wylot z: Warszawa, Kraków, Katowice, Gdańsk, Wrocław
Max cena: {max_price} PLN w obie strony

Sprawdź Ryanair i Wizz Air.

Podaj w formacie JSON:
- origin: kod IATA
- destination: kod IATA
- price: cena
- currency: PLN
- airline: linia
- dates: dokładne daty (np. "24-26 stycznia")

Odpowiedz TYLKO tablicą JSON, podaj minimum 10 najlepszych okazji."""

        print("\n🎯 Searching for weekend deals...")
        
        response = self.search(query, max_tokens=2000)
        
        if response:
            self.deals = self._parse_deals(response)
            print(f"   ✅ Found {len(self.deals)} weekend deals")
        
        return self.deals
    
    def _parse_deals(self, response: str) -> List[PerplexityDeal]:
        """Parse JSON deals from Perplexity response."""
        deals = []
        
        # Try to extract JSON from response
        try:
            # Find JSON array in response
            json_match = re.search(r'\[[\s\S]*\]', response)
            if json_match:
                data = json.loads(json_match.group())
                
                for item in data:
                    if isinstance(item, dict):
                        deal = PerplexityDeal(
                            origin=item.get('origin', ''),
                            destination=item.get('destination', ''),
                            price=float(item.get('price', 0)),
                            currency=item.get('currency', 'PLN'),
                            airline=item.get('airline', ''),
                            dates=item.get('dates', ''),
                            source='perplexity',
                            description=item.get('description', ''),
                            url=item.get('url', ''),
                            found_at=datetime.now().isoformat()
                        )
                        
                        # Only add valid deals
                        if deal.origin and deal.destination and deal.price > 0:
                            deals.append(deal)
                            
        except json.JSONDecodeError:
            print("   ⚠️ Could not parse JSON from response")
            # Try to extract deals from text
            deals = self._parse_text_deals(response)
        
        return deals
    
    def _parse_text_deals(self, response: str) -> List[PerplexityDeal]:
        """Parse deals from plain text response."""
        deals = []
        
        # Clean up citation references like [1][2]
        clean_response = re.sub(r'\[\d+\]', '', response)
        
        # Pattern 1: City – ok. price PLN – airline (handles Polish format)
        # Examples: "Oslo – ok. 136 PLN", "Sofia - 79 PLN - Ryanair"
        pattern1 = r'\*?\*?([A-Za-ząćęłńóśźżĄĆĘŁŃÓŚŹŻ\-\s]+?)\s*[–\-]\s*(?:ok\.?\s*)?(\d+)\s*(PLN|EUR|zł)'
        
        for match in re.finditer(pattern1, clean_response, re.IGNORECASE):
            destination = match.group(1).strip().strip('*').strip('-').strip()
            price = float(match.group(2))
            currency = match.group(3).upper().replace('ZŁ', 'PLN')
            
            # Skip if destination looks like garbage
            if len(destination) < 2 or len(destination) > 25:
                continue
            
            # Try to extract airline from context
            airline = ''
            airline_search = re.search(r'(Ryanair|Wizz\s*Air|LOT|easyJet|Lufthansa)', 
                                       clean_response[max(0, match.start()-50):match.end()+100], 
                                       re.IGNORECASE)
            if airline_search:
                airline = airline_search.group(1)
            
            # Get IATA code for destination
            iata = self._get_iata_code(destination)
            
            if iata and price > 0:
                deal = PerplexityDeal(
                    origin='KRK',  # Default
                    destination=iata,
                    price=price,
                    currency=currency,
                    airline=airline if airline else 'Unknown',
                    source='perplexity',
                    description=f"Found via web search: {destination}",
                    found_at=datetime.now().isoformat()
                )
                deals.append(deal)
        
        # Pattern 2: IATA -> IATA for price
        pattern2 = r'(\w{3})\s*(?:→|->|−>)\s*(\w{3}).*?(\d+)\s*(PLN|EUR)'
        
        for match in re.finditer(pattern2, clean_response, re.IGNORECASE):
            deal = PerplexityDeal(
                origin=match.group(1).upper(),
                destination=match.group(2).upper(),
                price=float(match.group(3)),
                currency=match.group(4).upper(),
                source='perplexity',
                found_at=datetime.now().isoformat()
            )
            deals.append(deal)
        
        return deals
    
    def _get_iata_code(self, city_name: str) -> str:
        """Convert city name to IATA code."""
        cities = {
            'oslo': 'OSL', 'warna': 'VAR', 'sofia': 'SOF',
            'barcelona': 'BCN', 'londyn': 'STN', 'paryż': 'CDG',
            'rzym': 'FCO', 'mediolan': 'MXP', 'berlin': 'BER',
            'amsterdam': 'AMS', 'praga': 'PRG', 'budapeszt': 'BUD',
            'wiedeń': 'VIE', 'dublin': 'DUB', 'malaga': 'AGP',
            'alicante': 'ALC', 'teneryfa': 'TFS', 'palma': 'PMI',
            'lizbona': 'LIS', 'porto': 'OPO', 'ateny': 'ATH',
            'nicea': 'NCE', 'marsylia': 'MRS', 'bruksela': 'BRU',
            'kopenhaga': 'CPH', 'sztokholm': 'ARN', 'helsinki': 'HEL',
            'malta': 'MLA', 'split': 'SPU', 'dubrownik': 'DBV',
            'tirana': 'TIA', 'belgrad': 'BEG', 'bukareszt': 'OTP',
            'stambuł': 'IST', 'antalya': 'AYT', 'hurghada': 'HRG',
        }
        return cities.get(city_name.lower().strip(), '')
    
    def print_deals(self, limit: int = 20):
        """Print found deals."""
        print(f"\n{'='*60}")
        print(f"🎯 PERPLEXITY FLIGHT DEALS ({len(self.deals)} found)")
        print(f"{'='*60}")
        
        for i, deal in enumerate(self.deals[:limit], 1):
            print(f"\n{i}. {deal.origin} → {deal.destination}")
            print(f"   💰 {deal.price:.0f} {deal.currency}")
            if deal.airline:
                print(f"   ✈️ {deal.airline}")
            if deal.dates:
                print(f"   📅 {deal.dates}")
            if deal.url:
                print(f"   🔗 {deal.url[:50]}...")


def test():
    """Test Perplexity scraper"""
    print("🧪 Testing Perplexity Scraper...")
    
    scraper = PerplexityScraper(model='balanced')
    
    # Test 1: Weekend deals
    deals = scraper.find_weekend_deals(max_price=200)
    scraper.print_deals(limit=5)
    
    # Test 2: Specific destination
    # deals = scraper.find_deals_by_destination("Barcelona", max_price=400)
    # scraper.print_deals(limit=5)


if __name__ == '__main__':
    test()
