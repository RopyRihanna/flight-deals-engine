"""
Centralized Configuration

Single source of truth for all magic numbers and settings.
"""

from typing import List
from dataclasses import dataclass


@dataclass
class ScanConfig:
    """Scanning configuration"""
    max_price: float = 500              # Maximum price in PLN
    days_ahead_min: int = 7             # Minimum days ahead for departure
    days_ahead_max: int = 60            # Maximum days ahead for departure
    max_deals_per_source: int = 50      # Max deals from each source
    max_deals_to_publish: int = 10      # Max deals to publish per run
    

@dataclass
class CronConfig:
    """Cron job settings"""
    ryanair_interval_hours: int = 6     # How often to scan Ryanair
    fly4free_interval_hours: int = 4    # How often to scan Fly4free
    daily_publish_hour: int = 14        # Hour for daily publish (14:00)


@dataclass 
class WordPressConfig:
    """WordPress publishing settings"""
    post_status: str = 'publish'        # 'draft' or 'publish'
    post_type: str = 'okazje'           # Custom post type
    category_id: int = None             # Default category


# Default instances
SCAN_CONFIG = ScanConfig()
CRON_CONFIG = CronConfig()
WP_CONFIG = WordPressConfig()


# =====================
# CONSTANTS
# =====================

# Default Polish airports to scan
DEFAULT_AIRPORTS: List[str] = ['WAW', 'KRK', 'KTW', 'GDN', 'WRO']

# All Polish airports
ALL_POLISH_AIRPORTS: List[str] = [
    'WAW', 'WMI', 'KRK', 'KTW', 'GDN', 'WRO', 
    'POZ', 'RZE', 'SZZ', 'BZG', 'LCJ', 'LUZ'
]

# Popular destinations for Google Flights scan
POPULAR_DESTINATIONS: List[str] = [
    'BCN', 'FCO', 'LIS', 'ATH', 'PMI', 'AMS', 'PRG', 'BUD'
]

# Currencies
DEFAULT_CURRENCY = 'PLN'
ALLOWED_CURRENCIES = ['PLN', 'EUR', 'GBP', 'USD']

# Airline codes
AIRLINES = {
    'FR': 'Ryanair',
    'W6': 'Wizz Air',
    'U2': 'easyJet',
    'LO': 'LOT',
    'LH': 'Lufthansa',
    'VY': 'Vueling',
    'PC': 'Pegasus',
    'HV': 'Transavia',
    'D8': 'Norwegian',
    'EW': 'Eurowings',
    'TP': 'TAP Portugal',
    'AF': 'Air France',
    'KL': 'KLM',
    'BA': 'British Airways',
    'IB': 'Iberia',
    'AZ': 'ITA Airways',
}


def get_airline_name(code: str) -> str:
    """Get airline name from 2-letter code"""
    return AIRLINES.get(code.upper(), code)
