"""
Perplexity AI Integration
Enriches flight deal content with AI-generated descriptions
"""

import os
import requests
import json
import re
from typing import Dict, Optional
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()


class PerplexityAI:
    """Perplexity AI API client for content enrichment"""
    
    BASE_URL = "https://api.perplexity.ai/chat/completions"
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv('PERPLEXITY_API_KEY')
        if not self.api_key or self.api_key == 'your_perplexity_api_key_here':
            print("⚠️  PERPLEXITY_API_KEY not set in .env")
            self.api_key = None
    
    def enrich_flight_deal(self, flight: Dict) -> Dict:
        """
        Enrich flight deal with AI-generated content
        
        Args:
            flight: Flight deal dictionary
            
        Returns:
            Enriched flight dictionary with additional fields
        """
        if not self.api_key:
            return self._fallback_enrichment(flight)
        
        origin = flight.get('origin', '')
        destination = flight.get('destination', '')
        origin_city = self._get_city_name(origin)
        dest_city = self._get_city_name(destination)
        dest_country = self._get_country_name(destination)
        price = flight.get('price', 0)
        airline = flight.get('airline', '')
        
        prompt = f"""Napisz krótki, zachęcający opis okazji lotniczej (2-3 zdania po polsku):
- Lot: {origin_city} → {dest_city}, {dest_country}
- Cena: {price} PLN (w obie strony)
- Linia: {airline}

Opis powinien zawierać:
1. Dlaczego warto odwiedzić to miejsce
2. Co można tam zobaczyć/robić
3. Zachętę do rezerwacji

Tylko opis, bez nagłówków."""

        try:
            response = requests.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "llama-3.1-sonar-small-128k-online",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 200,
                    "temperature": 0.7
                },
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                description = data.get('choices', [{}])[0].get('message', {}).get('content', '')
                
                if description:
                    flight['ai_description'] = description.strip()
                    flight['destination_country'] = dest_country
                    flight['destination_city_full'] = dest_city
                    flight['origin_city_full'] = origin_city
                    print(f"  ✓ AI enriched: {origin} → {destination}")
                    return flight
            else:
                print(f"  ⚠️ Perplexity API error: {response.status_code}")
                
        except Exception as e:
            print(f"  ⚠️ Perplexity error: {e}")
        
        return self._fallback_enrichment(flight)

    def validate_deal(self, destination: str, price: float, date: str) -> dict:
        """
        Consult Perplexity if a deal is good.
        Query: 'Is [PRICE] PLN for a flight to [DESTINATION] in [MONTH] a good deal? Answer YES or NO with one sentence reason.'
        
        Returns:
            dict: {'is_hot': bool, 'reason': str}
        """
        if not self.api_key:
            return {'is_hot': False, 'reason': "API Key missing"}

        # Extract month from date (YYYY-MM-DD)
        try:
             month = datetime.strptime(date, "%Y-%m-%d").strftime("%B")
        except:
             month = "upcoming months"

        prompt = f"Is {price} PLN for a flight to {destination} in {month} a good deal? Answer YES or NO with one sentence reason."

        try:
            response = requests.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "llama-3.1-sonar-small-128k-online",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 100,
                    "temperature": 0.2
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                answer = data.get('choices', [{}])[0].get('message', {}).get('content', '').strip()
                
                is_hot = answer.upper().startswith("YES")
                return {'is_hot': is_hot, 'reason': answer}
            
        except Exception as e:
            print(f"  ⚠️ Perplexity Validation error: {e}")

        return {'is_hot': False, 'reason': "Validation failed"}
    
    def _fallback_enrichment(self, flight: Dict) -> Dict:
        """Fallback enrichment without API"""
        origin = flight.get('origin', '')
        destination = flight.get('destination', '')
        
        flight['destination_country'] = self._get_country_name(destination)
        flight['destination_city_full'] = self._get_city_name(destination)
        flight['origin_city_full'] = self._get_city_name(origin)
        flight['origin_country'] = self._get_country_name(origin)
        
        # Generate simple description
        dest_city = flight['destination_city_full']
        dest_country = flight['destination_country']
        price = flight.get('price', 0)
        
        descriptions = {
            'BCN': f"Barcelona to jedno z najbardziej ekscytujących miast Europy! Słynna architektura Gaudiego, plaże i niesamowita kuchnia czekają. Za {price} PLN w obie strony to okazja nie do przegapienia!",
            'FCO': f"Rzym - Wieczne Miasto pełne historii, sztuki i pysznego jedzenia. Koloseum, Watykan i fontanna di Trevi na wyciągnięcie ręki. Rezerwuj teraz za {price} PLN!",
            'AGP': f"Malaga na Costa del Sol to raj dla miłośników słońca! Ponad 300 dni słonecznych rocznie, piękne plaże i autentyczna hiszpańska atmosfera. Leć już za {price} PLN!",
            'PMI': f"Palma de Mallorca - perła Balearów! Krystalicznie czysta woda, malownicze zatoki i tętniące życiem centrum. Idealna ucieczka za {price} PLN!",
            'ALC': f"Alicante - słoneczna Costa Blanca czeka! Piękne plaże, zamek Santa Barbara i pyszne tapas. Weekend w Hiszpanii już od {price} PLN!",
            'TFS': f"Teneryfa - wyspa wiecznej wiosny! Wulkan Teide, czarne plaże i egzotyczne krajobrazy. Ucieknij od zimy za {price} PLN!",
            'LPA': f"Gran Canaria - mini kontynent na Atlantyku! Wydmy Maspalomas, urokliwe wioski i idealna pogoda. Leć już za {price} PLN!",
        }
        
        flight['ai_description'] = descriptions.get(destination, 
            f"Odkryj {dest_city}, {dest_country}! Niesamowite widoki, lokalna kultura i niezapomniane wrażenia czekają. Zarezerwuj teraz za {price} PLN w obie strony!")
        
        return flight
    
    def _get_city_name(self, airport_code: str) -> str:
        """Get full city name from airport code"""
        cities = {
            # Poland
            'WAW': 'Warszawa', 'KRK': 'Kraków', 'GDN': 'Gdańsk',
            'WRO': 'Wrocław', 'POZ': 'Poznań', 'KTW': 'Katowice',
            'RZE': 'Rzeszów', 'LUZ': 'Lublin', 'SZZ': 'Szczecin',
            # Spain
            'BCN': 'Barcelona', 'MAD': 'Madryt', 'AGP': 'Malaga',
            'PMI': 'Palma de Mallorca', 'ALC': 'Alicante', 'VLC': 'Walencja',
            'SVQ': 'Sewilla', 'IBZ': 'Ibiza', 'TFS': 'Teneryfa',
            'LPA': 'Gran Canaria', 'ACE': 'Lanzarote', 'FUE': 'Fuerteventura',
            # Italy
            'FCO': 'Rzym', 'MXP': 'Mediolan', 'VCE': 'Wenecja',
            'NAP': 'Neapol', 'BLQ': 'Bolonia', 'BGY': 'Bergamo',
            # UK
            'LHR': 'Londyn', 'STN': 'Londyn Stansted', 'LGW': 'Londyn Gatwick',
            'LTN': 'Londyn Luton', 'MAN': 'Manchester', 'EDI': 'Edynburg',
            # France
            'CDG': 'Paryż', 'ORY': 'Paryż Orly', 'NCE': 'Nicea',
            # Germany
            'FRA': 'Frankfurt', 'MUC': 'Monachium', 'BER': 'Berlin',
            # Other
            'AMS': 'Amsterdam', 'BRU': 'Bruksela', 'VIE': 'Wiedeń',
            'PRG': 'Praga', 'BUD': 'Budapeszt', 'LIS': 'Lizbona',
            'ATH': 'Ateny', 'DUB': 'Dublin', 'CPH': 'Kopenhaga',
        }
        return cities.get(airport_code, airport_code)
    
    def analyze_deal_context(self, destination: str, price: float, date: str, origin: str) -> Dict:
        """
        Ask AI to classify a deal in the 'Grey Zone' (between floor and ceiling).
        Returns: {'verdict': 'HOT'|'WARM'|'COLD', 'reason': str}
        """
        if not self.api_key:
             return {'verdict': 'WARM', 'reason': 'AI API Key missing (Fallback)'}

        prompt = f"""You are a flight deal expert. Analyze this specific flight deal:
- Route: {origin} to {destination}
- Price: {price} PLN
- Date: {date}

Is this a rare deal considering seasonality, holidays, and current market trends?
Strictly return a valid JSON object with no markdown formatting:
{{
  "verdict": "HOT" or "WARM" or "COLD",
  "reason": "short explanation (max 15 words)"
}}"""

        try:
            response = requests.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "llama-3.1-sonar-small-128k-online",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 100,
                    "temperature": 0.1
                },
                timeout=15
            )

            if response.status_code == 200:
                content = response.json().get('choices', [{}])[0].get('message', {}).get('content', '').strip()
                # Try to parse JSON
                try:
                    # Clean markdown code blocks if present
                    clean_content = re.sub(r'```json\n?|```', '', content).strip()
                    data = json.loads(clean_content)
                    
                    # Normalize keys
                    verdict = data.get('verdict', 'WARM').upper()
                    if verdict not in ['HOT', 'WARM', 'COLD']: verdict = 'WARM'
                    
                    return {'verdict': verdict, 'reason': data.get('reason', 'AI analyzed')}
                except json.JSONDecodeError:
                    print(f"  ⚠️ Perplexity JSON Parse Error: {content}")
                    return {'verdict': 'WARM', 'reason': f"AI Parse Error: {content[:20]}..."}
            else:
                print(f"  ⚠️ Perplexity API Error: {response.status_code}")
                
        except Exception as e:
            print(f"  ⚠️ Perplexity Connection Error: {e}")

        return {'verdict': 'WARM', 'reason': 'AI Unavailable (Fallback)'}
    
    def _get_country_name(self, airport_code: str) -> str:
        """Get full country name from airport code"""
        countries = {
            # Poland
            'WAW': 'Polska', 'KRK': 'Polska', 'GDN': 'Polska',
            'WRO': 'Polska', 'POZ': 'Polska', 'KTW': 'Polska',
            'RZE': 'Polska', 'LUZ': 'Polska', 'SZZ': 'Polska',
            # Spain (including Canaries and Balearics)
            'BCN': 'Hiszpania', 'MAD': 'Hiszpania', 'AGP': 'Hiszpania',
            'PMI': 'Hiszpania', 'ALC': 'Hiszpania', 'VLC': 'Hiszpania',
            'SVQ': 'Hiszpania', 'IBZ': 'Hiszpania',
            'TFS': 'Hiszpania (Wyspy Kanaryjskie)', 'LPA': 'Hiszpania (Wyspy Kanaryjskie)',
            'ACE': 'Hiszpania (Wyspy Kanaryjskie)', 'FUE': 'Hiszpania (Wyspy Kanaryjskie)',
            # Italy
            'FCO': 'Włochy', 'MXP': 'Włochy', 'VCE': 'Włochy',
            'NAP': 'Włochy', 'BLQ': 'Włochy', 'BGY': 'Włochy',
            # UK
            'LHR': 'Wielka Brytania', 'STN': 'Wielka Brytania',
            'LGW': 'Wielka Brytania', 'LTN': 'Wielka Brytania',
            'MAN': 'Wielka Brytania', 'EDI': 'Wielka Brytania',
            # France
            'CDG': 'Francja', 'ORY': 'Francja', 'NCE': 'Francja',
            # Germany
            'FRA': 'Niemcy', 'MUC': 'Niemcy', 'BER': 'Niemcy',
            # Other
            'AMS': 'Holandia', 'BRU': 'Belgia', 'VIE': 'Austria',
            'PRG': 'Czechy', 'BUD': 'Węgry', 'LIS': 'Portugalia',
            'ATH': 'Grecja', 'DUB': 'Irlandia', 'CPH': 'Dania',
        }
        return countries.get(airport_code, 'Europa')


def test_perplexity():
    """Test Perplexity AI integration"""
    ai = PerplexityAI()
    
    test_flight = {
        'airline': 'Ryanair',
        'origin': 'KRK',
        'destination': 'BCN',
        'price': 336,
        'currency': 'PLN'
    }
    
    enriched = ai.enrich_flight_deal(test_flight)
    print("\n=== Enriched Flight ===")
    print(f"Origin: {enriched.get('origin_city_full')}, {enriched.get('origin_country', 'Polska')}")
    print(f"Destination: {enriched.get('destination_city_full')}, {enriched.get('destination_country')}")
    print(f"Description: {enriched.get('ai_description')}")


if __name__ == '__main__':
    test_perplexity()
