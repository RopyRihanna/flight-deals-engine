"""
Centralized Airport Data

Single source of truth for all airport codes, city names, and country data.
Used by: wordpress/publisher.py, brain/perplexity.py, scraper/perplexity_scraper.py
"""

from typing import Dict, Optional
from dataclasses import dataclass


@dataclass
class Airport:
    """Airport information"""
    code: str           # IATA code
    city: str           # City name (Polish)
    country: str        # Country name (Polish)
    continent: str = "Europa"


# Complete airport database
AIRPORTS: Dict[str, Airport] = {
    # ===== POLAND =====
    'WAW': Airport('WAW', 'Warszawa', 'Polska', 'Europa'),
    'WMI': Airport('WMI', 'Warszawa Modlin', 'Polska', 'Europa'),
    'KRK': Airport('KRK', 'Kraków', 'Polska', 'Europa'),
    'KTW': Airport('KTW', 'Katowice', 'Polska', 'Europa'),
    'GDN': Airport('GDN', 'Gdańsk', 'Polska', 'Europa'),
    'WRO': Airport('WRO', 'Wrocław', 'Polska', 'Europa'),
    'POZ': Airport('POZ', 'Poznań', 'Polska', 'Europa'),
    'RZE': Airport('RZE', 'Rzeszów', 'Polska', 'Europa'),
    'SZZ': Airport('SZZ', 'Szczecin', 'Polska', 'Europa'),
    'BZG': Airport('BZG', 'Bydgoszcz', 'Polska', 'Europa'),
    'LCJ': Airport('LCJ', 'Łódź', 'Polska', 'Europa'),
    'LUZ': Airport('LUZ', 'Lublin', 'Polska', 'Europa'),
    
    # ===== SPAIN =====
    'BCN': Airport('BCN', 'Barcelona', 'Hiszpania', 'Europa'),
    'MAD': Airport('MAD', 'Madryt', 'Hiszpania', 'Europa'),
    'AGP': Airport('AGP', 'Malaga', 'Hiszpania', 'Europa'),
    'PMI': Airport('PMI', 'Palma de Mallorca', 'Hiszpania', 'Europa'),
    'ALC': Airport('ALC', 'Alicante', 'Hiszpania', 'Europa'),
    'VLC': Airport('VLC', 'Walencja', 'Hiszpania', 'Europa'),
    'SVQ': Airport('SVQ', 'Sewilla', 'Hiszpania', 'Europa'),
    'IBZ': Airport('IBZ', 'Ibiza', 'Hiszpania', 'Europa'),
    'TFS': Airport('TFS', 'Teneryfa', 'Hiszpania', 'Europa'),
    'LPA': Airport('LPA', 'Gran Canaria', 'Hiszpania', 'Europa'),
    'ACE': Airport('ACE', 'Lanzarote', 'Hiszpania', 'Europa'),
    'FUE': Airport('FUE', 'Fuerteventura', 'Hiszpania', 'Europa'),
    'GRO': Airport('GRO', 'Girona', 'Hiszpania', 'Europa'),
    'REU': Airport('REU', 'Reus', 'Hiszpania', 'Europa'),
    
    # ===== ITALY =====
    'FCO': Airport('FCO', 'Rzym', 'Włochy', 'Europa'),
    'MXP': Airport('MXP', 'Mediolan Malpensa', 'Włochy', 'Europa'),
    'BGY': Airport('BGY', 'Mediolan Bergamo', 'Włochy', 'Europa'),
    'VCE': Airport('VCE', 'Wenecja', 'Włochy', 'Europa'),
    'NAP': Airport('NAP', 'Neapol', 'Włochy', 'Europa'),
    'BLQ': Airport('BLQ', 'Bolonia', 'Włochy', 'Europa'),
    'PSA': Airport('PSA', 'Piza', 'Włochy', 'Europa'),
    'CTA': Airport('CTA', 'Katania', 'Włochy', 'Europa'),
    'PMO': Airport('PMO', 'Palermo', 'Włochy', 'Europa'),
    'BRI': Airport('BRI', 'Bari', 'Włochy', 'Europa'),
    'TSF': Airport('TSF', 'Wenecja Treviso', 'Włochy', 'Europa'),
    
    # ===== UK =====
    'LHR': Airport('LHR', 'Londyn Heathrow', 'Wielka Brytania', 'Europa'),
    'STN': Airport('STN', 'Londyn Stansted', 'Wielka Brytania', 'Europa'),
    'LGW': Airport('LGW', 'Londyn Gatwick', 'Wielka Brytania', 'Europa'),
    'LTN': Airport('LTN', 'Londyn Luton', 'Wielka Brytania', 'Europa'),
    'MAN': Airport('MAN', 'Manchester', 'Wielka Brytania', 'Europa'),
    'EDI': Airport('EDI', 'Edynburg', 'Wielka Brytania', 'Europa'),
    'BRS': Airport('BRS', 'Bristol', 'Wielka Brytania', 'Europa'),
    'BHX': Airport('BHX', 'Birmingham', 'Wielka Brytania', 'Europa'),
    'GLA': Airport('GLA', 'Glasgow', 'Wielka Brytania', 'Europa'),
    'LBA': Airport('LBA', 'Leeds', 'Wielka Brytania', 'Europa'),
    'ABZ': Airport('ABZ', 'Aberdeen', 'Wielka Brytania', 'Europa'),
    
    # ===== FRANCE =====
    'CDG': Airport('CDG', 'Paryż CDG', 'Francja', 'Europa'),
    'ORY': Airport('ORY', 'Paryż Orly', 'Francja', 'Europa'),
    'NCE': Airport('NCE', 'Nicea', 'Francja', 'Europa'),
    'MRS': Airport('MRS', 'Marsylia', 'Francja', 'Europa'),
    'LYS': Airport('LYS', 'Lyon', 'Francja', 'Europa'),
    'BOD': Airport('BOD', 'Bordeaux', 'Francja', 'Europa'),
    
    # ===== GERMANY =====
    'FRA': Airport('FRA', 'Frankfurt', 'Niemcy', 'Europa'),
    'MUC': Airport('MUC', 'Monachium', 'Niemcy', 'Europa'),
    'BER': Airport('BER', 'Berlin', 'Niemcy', 'Europa'),
    'DUS': Airport('DUS', 'Düsseldorf', 'Niemcy', 'Europa'),
    'HAM': Airport('HAM', 'Hamburg', 'Niemcy', 'Europa'),
    'CGN': Airport('CGN', 'Kolonia', 'Niemcy', 'Europa'),
    'STR': Airport('STR', 'Stuttgart', 'Niemcy', 'Europa'),
    'FMM': Airport('FMM', 'Memmingen', 'Niemcy', 'Europa'),
    'NRN': Airport('NRN', 'Weeze', 'Niemcy', 'Europa'),
    
    # ===== BENELUX =====
    'AMS': Airport('AMS', 'Amsterdam', 'Holandia', 'Europa'),
    'EIN': Airport('EIN', 'Eindhoven', 'Holandia', 'Europa'),
    'BRU': Airport('BRU', 'Bruksela', 'Belgia', 'Europa'),
    'CRL': Airport('CRL', 'Bruksela Charleroi', 'Belgia', 'Europa'),
    
    # ===== CENTRAL EUROPE =====
    'VIE': Airport('VIE', 'Wiedeń', 'Austria', 'Europa'),
    'PRG': Airport('PRG', 'Praga', 'Czechy', 'Europa'),
    'BUD': Airport('BUD', 'Budapeszt', 'Węgry', 'Europa'),
    'BTS': Airport('BTS', 'Bratysława', 'Słowacja', 'Europa'),
    'ZRH': Airport('ZRH', 'Zurych', 'Szwajcaria', 'Europa'),
    'GVA': Airport('GVA', 'Genewa', 'Szwajcaria', 'Europa'),
    
    # ===== SCANDINAVIA =====
    'CPH': Airport('CPH', 'Kopenhaga', 'Dania', 'Europa'),
    'OSL': Airport('OSL', 'Oslo', 'Norwegia', 'Europa'),
    'ARN': Airport('ARN', 'Sztokholm', 'Szwecja', 'Europa'),
    'HEL': Airport('HEL', 'Helsinki', 'Finlandia', 'Europa'),
    'GOT': Airport('GOT', 'Göteborg', 'Szwecja', 'Europa'),
    
    # ===== PORTUGAL =====
    'LIS': Airport('LIS', 'Lizbona', 'Portugalia', 'Europa'),
    'OPO': Airport('OPO', 'Porto', 'Portugalia', 'Europa'),
    'FAO': Airport('FAO', 'Faro', 'Portugalia', 'Europa'),
    'FNC': Airport('FNC', 'Madera', 'Portugalia', 'Europa'),
    
    # ===== GREECE =====
    'ATH': Airport('ATH', 'Ateny', 'Grecja', 'Europa'),
    'SKG': Airport('SKG', 'Saloniki', 'Grecja', 'Europa'),
    'HER': Airport('HER', 'Kreta', 'Grecja', 'Europa'),
    'RHO': Airport('RHO', 'Rodos', 'Grecja', 'Europa'),
    'CFU': Airport('CFU', 'Korfu', 'Grecja', 'Europa'),
    'ZTH': Airport('ZTH', 'Zakynthos', 'Grecja', 'Europa'),
    
    # ===== BALKANS =====
    'TIA': Airport('TIA', 'Tirana', 'Albania', 'Europa'),
    'DBV': Airport('DBV', 'Dubrownik', 'Chorwacja', 'Europa'),
    'SPU': Airport('SPU', 'Split', 'Chorwacja', 'Europa'),
    'ZAD': Airport('ZAD', 'Zadar', 'Chorwacja', 'Europa'),
    'BEG': Airport('BEG', 'Belgrad', 'Serbia', 'Europa'),
    'SOF': Airport('SOF', 'Sofia', 'Bułgaria', 'Europa'),
    'VAR': Airport('VAR', 'Warna', 'Bułgaria', 'Europa'),
    'BOJ': Airport('BOJ', 'Burgas', 'Bułgaria', 'Europa'),
    'OTP': Airport('OTP', 'Bukareszt', 'Rumunia', 'Europa'),
    'CLJ': Airport('CLJ', 'Kluż-Napoka', 'Rumunia', 'Europa'),
    'LJU': Airport('LJU', 'Lublana', 'Słowenia', 'Europa'),
    
    # ===== BALTICS =====
    'VNO': Airport('VNO', 'Wilno', 'Litwa', 'Europa'),
    'RIX': Airport('RIX', 'Ryga', 'Łotwa', 'Europa'),
    'TLL': Airport('TLL', 'Tallin', 'Estonia', 'Europa'),
    
    # ===== IRELAND =====
    'DUB': Airport('DUB', 'Dublin', 'Irlandia', 'Europa'),
    'SNN': Airport('SNN', 'Shannon', 'Irlandia', 'Europa'),
    'ORK': Airport('ORK', 'Cork', 'Irlandia', 'Europa'),
    
    # ===== TURKEY =====
    'IST': Airport('IST', 'Stambuł', 'Turcja', 'Europa'),
    'SAW': Airport('SAW', 'Stambuł Sabiha', 'Turcja', 'Europa'),
    'AYT': Airport('AYT', 'Antalya', 'Turcja', 'Europa'),
    'ADB': Airport('ADB', 'Izmir', 'Turcja', 'Europa'),
    'DLM': Airport('DLM', 'Dalaman', 'Turcja', 'Europa'),
    
    # ===== CYPRUS / MALTA =====
    'LCA': Airport('LCA', 'Larnaka', 'Cypr', 'Europa'),
    'PFO': Airport('PFO', 'Pafos', 'Cypr', 'Europa'),
    'MLA': Airport('MLA', 'Malta', 'Malta', 'Europa'),
    
    # ===== NORTH AFRICA =====
    'CMN': Airport('CMN', 'Casablanka', 'Maroko', 'Afryka'),
    'RAK': Airport('RAK', 'Marrakesz', 'Maroko', 'Afryka'),
    'AGA': Airport('AGA', 'Agadir', 'Maroko', 'Afryka'),
    'TUN': Airport('TUN', 'Tunis', 'Tunezja', 'Afryka'),
    'HRG': Airport('HRG', 'Hurghada', 'Egipt', 'Afryka'),
    'SSH': Airport('SSH', 'Sharm el-Sheikh', 'Egipt', 'Afryka'),
    
    # ===== MIDDLE EAST =====
    'TLV': Airport('TLV', 'Tel Awiw', 'Izrael', 'Azja'),
    'AMM': Airport('AMM', 'Amman', 'Jordania', 'Azja'),
    'DXB': Airport('DXB', 'Dubaj', 'ZEA', 'Azja'),
    'JED': Airport('JED', 'Dżudda', 'Arabia Saudyjska', 'Azja'),
    'AUH': Airport('AUH', 'Abu Zabi', 'ZEA', 'Azja'),
    
    # ===== OTHER =====
    'KEF': Airport('KEF', 'Reykjavik', 'Islandia', 'Europa'),
    'VXE': Airport('VXE', 'Wyspy Zielonego Przylądka', 'Republika Zielonego Przylądka', 'Afryka'),
    'REG': Airport('REG', 'Reggio Calabria', 'Włochy', 'Europa'),
    'BBU': Airport('BBU', 'Bukareszt Baneasa', 'Rumunia', 'Europa'),
    'RVN': Airport('RVN', 'Rovaniemi', 'Finlandia', 'Europa'),
    'OSR': Airport('OSR', 'Ostrava', 'Czechy', 'Europa'),
    'BJL': Airport('BJL', 'Bandżul', 'Gambia', 'Afryka'),
    
    # ===== UK - Additional =====
    'LPL': Airport('LPL', 'Liverpool', 'Wielka Brytania', 'Europa'),
    'BOH': Airport('BOH', 'Bournemouth', 'Wielka Brytania', 'Europa'),
    'EMA': Airport('EMA', 'East Midlands', 'Wielka Brytania', 'Europa'),
    'BFS': Airport('BFS', 'Belfast', 'Wielka Brytania', 'Europa'),
    
    # ===== ITALY - Additional =====
    'CIA': Airport('CIA', 'Rzym Ciampino', 'Włochy', 'Europa'),
    'CAG': Airport('CAG', 'Cagliari', 'Włochy', 'Europa'),
    'TPS': Airport('TPS', 'Trapani', 'Włochy', 'Europa'),
    
    # ===== FRANCE - Additional =====
    'BVA': Airport('BVA', 'Paryż Beauvais', 'Francja', 'Europa'),
    
    # ===== GERMANY - Additional =====
    'NUE': Airport('NUE', 'Norymberga', 'Niemcy', 'Europa'),
}


# =====================
# HELPER FUNCTIONS
# =====================

def get_city_name(airport_code: str) -> str:
    """Get city name from airport code"""
    airport = AIRPORTS.get(airport_code.upper())
    return airport.city if airport else airport_code


def get_country_name(airport_code: str) -> str:
    """Get country name from airport code"""
    airport = AIRPORTS.get(airport_code.upper())
    return airport.country if airport else "Europa"


def get_continent(airport_code: str) -> str:
    """Get continent from airport code"""
    airport = AIRPORTS.get(airport_code.upper())
    return airport.continent if airport else "Europa"


def get_airport(airport_code: str) -> Optional[Airport]:
    """Get full airport info"""
    return AIRPORTS.get(airport_code.upper())


def get_iata_code(city_name: str) -> str:
    """Convert city name to IATA code (reverse lookup)"""
    city_lower = city_name.lower().strip()
    for code, airport in AIRPORTS.items():
        if airport.city.lower() == city_lower:
            return code
    return ""


# Polish airports list
POLISH_AIRPORTS = ['WAW', 'WMI', 'KRK', 'KTW', 'GDN', 'WRO', 'POZ', 'RZE', 'SZZ', 'BZG', 'LCJ', 'LUZ']

# Popular destinations
POPULAR_DESTINATIONS = ['BCN', 'FCO', 'LIS', 'ATH', 'PMI', 'AMS', 'PRG', 'BUD', 'VIE', 'DUB']
