"""
Unit Tests for Pearl Hunter

Tests cover:
- Data models (FlightDeal, Pearl, PearlScore)
- Database operations (save_pearl, SQL injection protection)
- Scraper parsing
- Publisher URL generation
"""

import pytest
import sys
import os
import sqlite3
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ==================== MODEL TESTS ====================

class TestFlightDeal:
    """Tests for FlightDeal dataclass"""
    
    def test_flight_deal_creation(self):
        """Test basic FlightDeal creation"""
        from core.models import FlightDeal
        
        deal = FlightDeal(
            origin='KRK',
            destination='BGY',
            price=164.0,
            currency='PLN',
            airline='Ryanair',
            departure_date='2026-01-09'
        )
        
        assert deal.origin == 'KRK'
        assert deal.destination == 'BGY'
        assert deal.price == 164.0
        assert deal.is_round_trip == False
    
    def test_flight_deal_round_trip(self):
        """Test round-trip detection"""
        from core.models import FlightDeal
        
        deal = FlightDeal(
            origin='WAW',
            destination='BCN',
            price=250.0,
            currency='PLN',
            airline='Wizz Air',
            departure_date='2026-01-15',
            return_date='2026-01-18'
        )
        
        assert deal.is_round_trip == True
    
    def test_flight_deal_to_dict(self):
        """Test FlightDeal serialization"""
        from core.models import FlightDeal
        
        deal = FlightDeal(
            origin='GDN',
            destination='LTN',
            price=99.0,
            currency='PLN',
            airline='Ryanair',
            departure_date='2026-02-01'
        )
        
        data = deal.to_dict()
        
        assert 'origin' in data
        assert 'destination' in data
        assert 'is_round_trip' in data
        assert data['price'] == 99.0
    
    def test_flight_deal_from_dict(self):
        """Test FlightDeal deserialization"""
        from core.models import FlightDeal
        
        data = {
            'origin': 'POZ',
            'destination': 'STN',
            'price': 150.0,
            'currency': 'PLN',
            'airline': 'Ryanair',
            'departure_date': '2026-03-01',
            'stops': 0
        }
        
        deal = FlightDeal.from_dict(data)
        
        assert deal.origin == 'POZ'
        assert deal.stops == 0


class TestPearlScore:
    """Tests for PearlScore dataclass"""
    
    def test_pearl_score_total(self):
        """Test total score calculation"""
        from core.models import PearlScore
        
        score = PearlScore(
            price_impact=35,
            quality_impact=25,
            timing_impact=15,
            freshness_impact=10
        )
        
        assert score.total == 85
        assert score.is_pearl == True
    
    def test_pearl_score_not_pearl(self):
        """Test is_pearl threshold"""
        from core.models import PearlScore
        
        score = PearlScore(
            price_impact=20,
            quality_impact=15,
            timing_impact=10,
            freshness_impact=5
        )
        
        assert score.total == 50
        assert score.is_pearl == False


class TestDestination:
    """Tests for Destination dataclass"""
    
    def test_destination_from_dict(self):
        """Test Destination creation from YAML-style dict"""
        from core.models import Destination
        
        data = {
            'name': 'Barcelona',
            'country': 'Hiszpania',
            'continent': 'Europa',
            'trip_type': 'city_break',
            'max_price_rnd_trip_pln': 400,
            'typical_price_rnd_trip_pln': 350
        }
        
        dest = Destination.from_dict('BCN', data)
        
        assert dest.code == 'BCN'
        assert dest.name == 'Barcelona'
        assert dest.max_price_rnd_trip_pln == 400


# ==================== DATABASE TESTS ====================

class TestFlightDatabase:
    """Tests for FlightDatabase"""
    
    @pytest.fixture
    def db(self):
        """Create in-memory database for testing"""
        from database.db import FlightDatabase
        db = FlightDatabase(':memory:')
        yield db
        db.close()
    
    def test_add_price_record(self, db):
        """Test adding price record"""
        record = {
            'airline': 'Ryanair',
            'origin': 'WAW',
            'destination': 'BCN',
            'departure_date': '2026-01-15',
            'price': 250.0,
            'currency': 'PLN',
            'flight_number': 'FR1234'
        }
        
        db.add_price_record(record)
        
        # Verify it was added
        avg = db.get_average_price('WAW', 'BCN')
        assert avg == 250.0
    
    def test_save_pearl(self, db):
        """Test saving a pearl"""
        pearl = {
            'deal_hash': 'a' * 32,  # Valid MD5 hash
            'origin': 'KRK',
            'destination': 'BGY',
            'outbound_date': '2026-01-09',
            'return_date': '2026-01-12',
            'price': 164.0,
            'typical_price': 380.0,
            'pearl_score': 85,
            'airline': 'Ryanair',
            'stops': 0
        }
        
        pearl_id = db.save_pearl(pearl)
        
        assert pearl_id > 0
    
    def test_get_pearl_by_hash(self, db):
        """Test retrieving pearl by hash"""
        deal_hash = 'b' * 32
        pearl = {
            'deal_hash': deal_hash,
            'origin': 'WAW',
            'destination': 'BCN',
            'outbound_date': '2026-01-15',
            'return_date': '2026-01-18',
            'price': 250.0,
            'typical_price': 400.0,
            'pearl_score': 78,
            'airline': 'Wizz Air'
        }
        
        db.save_pearl(pearl)
        retrieved = db.get_pearl_by_hash(deal_hash)
        
        assert retrieved is not None
        assert retrieved['price'] == 250.0
    
    def test_sql_injection_protection(self, db):
        """Test that SQL injection is blocked"""
        # First save a pearl
        deal_hash = 'c' * 32
        pearl = {
            'deal_hash': deal_hash,
            'origin': 'GDN',
            'destination': 'LTN',
            'outbound_date': '2026-02-01',
            'return_date': '2026-02-04',
            'price': 150.0,
            'typical_price': 300.0,
            'pearl_score': 80,
            'airline': 'Ryanair'
        }
        db.save_pearl(pearl)
        
        # Try malicious update with SQL injection
        malicious_updates = {
            'price': 100.0,
            'evil_field; DROP TABLE pearls; --': 'attack'
        }
        
        # Should only update whitelisted fields
        result = db.update_pearl(deal_hash, malicious_updates)
        
        assert result == True
        
        # Verify table still exists and pearl is intact
        retrieved = db.get_pearl_by_hash(deal_hash)
        assert retrieved is not None
        assert retrieved['price'] == 100.0
    
    def test_invalid_hash_rejected(self, db):
        """Test that invalid hash is rejected"""
        result = db.update_pearl('invalid_hash', {'price': 100})
        assert result == False
    
    def test_pearl_updatable_fields_whitelist(self, db):
        """Test that whitelist exists and has expected fields"""
        expected_fields = {'price', 'pearl_score', 'status'}
        assert expected_fields.issubset(db.PEARL_UPDATABLE_FIELDS)


# ==================== SCRAPER TESTS ====================

class TestSerpAPIFlightScraper:
    """Tests for SerpAPI scraper"""
    
    def test_parse_flights_empty(self):
        """Test parsing empty response"""
        from scraper.serpapi_flights import SerpAPIFlightScraper
        
        # Mock the API key check
        with patch.dict(os.environ, {'SERPAPI_KEY': 'test_key'}):
            scraper = SerpAPIFlightScraper()
            
            result = scraper.parse_flights({})
            assert result == []
    
    def test_parse_flights_with_data(self):
        """Test parsing valid response"""
        from scraper.serpapi_flights import SerpAPIFlightScraper
        
        mock_response = {
            'best_flights': [
                {
                    'flights': [
                        {
                            'airline': 'Ryanair',
                            'flight_number': 'FR1234',
                            'departure_airport': {'id': 'WAW', 'time': '2026-01-15T08:00'},
                            'arrival_airport': {'id': 'BCN', 'time': '2026-01-15T11:00'}
                        }
                    ],
                    'price': 250,
                    'total_duration': 180
                }
            ]
        }
        
        with patch.dict(os.environ, {'SERPAPI_KEY': 'test_key'}):
            scraper = SerpAPIFlightScraper()
            flights = scraper.parse_flights(mock_response)
            
            assert len(flights) == 1
            assert flights[0]['airline'] == 'Ryanair'
            assert flights[0]['price'] == 250.0
            assert flights[0]['stops'] == 0
    
    def test_parse_flights_with_stops(self):
        """Test parsing flight with connections"""
        from scraper.serpapi_flights import SerpAPIFlightScraper
        
        mock_response = {
            'other_flights': [
                {
                    'flights': [
                        {'airline': 'LOT', 'departure_airport': {'id': 'WAW'}, 'arrival_airport': {'id': 'FRA'}},
                        {'airline': 'Lufthansa', 'departure_airport': {'id': 'FRA'}, 'arrival_airport': {'id': 'BCN'}}
                    ],
                    'price': 350,
                    'total_duration': 300
                }
            ]
        }
        
        with patch.dict(os.environ, {'SERPAPI_KEY': 'test_key'}):
            scraper = SerpAPIFlightScraper()
            flights = scraper.parse_flights(mock_response)
            
            assert len(flights) == 1
            assert flights[0]['stops'] == 1


# ==================== PUBLISHER TESTS ====================

class TestWordPressPublisher:
    """Tests for WordPress publisher"""
    
    def test_generate_booking_url_ryanair(self):
        """Test Ryanair booking URL generation"""
        from wordpress.publisher import WordPressPublisher
        
        with patch.dict(os.environ, {
            'WP_SITE_URL': 'http://test.local',
            'WP_USERNAME': 'test',
            'WP_APP_PASSWORD': 'test'
        }):
            publisher = WordPressPublisher()
            
            flight = {
                'airline': 'Ryanair',
                'origin': 'KRK',
                'destination': 'BGY',
                'departure_date': '2026-01-09',
                'return_date': '2026-01-12'
            }
            
            url = publisher._generate_booking_url(flight)
            
            assert 'ryanair.com' in url
            assert 'isReturn=true' in url
            assert 'dateIn=2026-01-12' in url
    
    def test_generate_booking_url_wizzair(self):
        """Test Wizz Air booking URL generation"""
        from wordpress.publisher import WordPressPublisher
        
        with patch.dict(os.environ, {
            'WP_SITE_URL': 'http://test.local',
            'WP_USERNAME': 'test',
            'WP_APP_PASSWORD': 'test'
        }):
            publisher = WordPressPublisher()
            
            flight = {
                'airline': 'Wizz Air',
                'origin': 'WAW',
                'destination': 'BCN',
                'departure_date': '2026-01-15',
                'return_date': '2026-01-18'
            }
            
            url = publisher._generate_booking_url(flight)
            
            assert 'wizzair.com' in url
            assert 'WAW' in url
            assert 'BCN' in url
    
    def test_get_city_name(self):
        """Test airport code to city name conversion"""
        from wordpress.publisher import WordPressPublisher
        
        with patch.dict(os.environ, {
            'WP_SITE_URL': 'http://test.local',
            'WP_USERNAME': 'test',
            'WP_APP_PASSWORD': 'test'
        }):
            publisher = WordPressPublisher()
            
            assert publisher._get_city_name('WAW') == 'Warszawa'
            assert publisher._get_city_name('KRK') == 'Kraków'
            assert publisher._get_city_name('BCN') == 'Barcelona'
    
    def test_session_pooling_configured(self):
        """Test that session pooling is configured"""
        from wordpress.publisher import WordPressPublisher
        
        with patch.dict(os.environ, {
            'WP_SITE_URL': 'http://test.local',
            'WP_USERNAME': 'test',
            'WP_APP_PASSWORD': 'test'
        }):
            publisher = WordPressPublisher()
            
            assert publisher.session is not None
            assert hasattr(publisher.session, 'get')
            assert hasattr(publisher.session, 'post')


# ==================== ACF FILLER TESTS ====================

class TestWordPressACFFiller:
    """Tests for ACF Filler"""
    
    def test_context_manager(self):
        """Test that ACF Filler has context manager"""
        from wordpress.acf_filler import WordPressACFFiller
        
        filler = WordPressACFFiller()
        
        assert hasattr(filler, '__enter__')
        assert hasattr(filler, '__exit__')
    
    def test_close_cleans_up(self):
        """Test that close() cleans up resources"""
        from wordpress.acf_filler import WordPressACFFiller
        
        filler = WordPressACFFiller()
        filler.close()
        
        assert filler.browser is None
        assert filler.page is None
        assert filler.playwright is None


# ==================== LOGGING TESTS ====================

class TestLogging:
    """Tests for structured logging"""
    
    def test_configure_logging(self):
        """Test logging configuration"""
        from core.logging_config import configure_logging, get_logger
        
        configure_logging(log_level='DEBUG')
        logger = get_logger('test')
        
        assert logger is not None
    
    def test_log_functions(self):
        """Test convenience logging functions"""
        from core.logging_config import (
            log_pearl_found, 
            log_scan_started, 
            log_scan_completed
        )
        
        # These should not raise
        log_pearl_found('KRK', 'BGY', 164.0, 85, 'Ryanair')
        log_scan_started(12, 62)
        log_scan_completed(100, 5, 120.5)


# ==================== RUN TESTS ====================

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
