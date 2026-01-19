"""
Scraper Package

Flight scrapers using Playwright.
"""

from .unified_scraper import search_flights, FlightInfo, FlightsResult

__all__ = ['search_flights', 'FlightInfo', 'FlightsResult']
