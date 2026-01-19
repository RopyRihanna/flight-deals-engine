"""
Pearl Hunter Module

Automated discovery and publishing of exceptional flight deals ("pearls").
Implements multi-tier filtering: Price Cap → Quality → Pearl Score.
"""

import os
import sys
import yaml
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper.unified_scraper import search_flights as unified_search_flights
from database.db import FlightDatabase
from wordpress.publisher import WordPressPublisher
from brain.perplexity import PerplexityAI

load_dotenv()


class PearlHunter:
    """
    Pearl Hunter: Finds and publishes exceptional flight deals.
    
    A "pearl" is a deal that passes 3 filters:
    1. Price Cap (hard limit from config)
    2. Quality (stops, duration, connection times)
    3. Pearl Score (price impact + quality + timing + freshness)
    """
    
    # Scoring thresholds
    PEARL_SCORE_MINIMUM = 70
    MAX_PEARLS_PER_DAY = 10
    
    # Scan windows configuration - różne typy wyjazdów (expert-recommended)
    SCAN_WINDOWS = [
        # Weekend city break - najpopularniejsze u Polaków
        {"name": "weekend", "days_ahead": [14, 21, 28, 35, 42, 49, 56], "stay": (2, 3)},
        
        # Długi weekend (majówka, Boże Ciało)
        {"name": "long_weekend", "days_ahead": [30, 45, 60, 75, 90], "stay": (3, 5)},
        
        # Tygodniowe wakacje
        {"name": "week_vacation", "days_ahead": [45, 60, 90, 120, 150], "stay": (7, 10)},
        
        # Egzotyka (dłuższe planowanie)
        {"name": "exotic", "days_ahead": [60, 90, 120, 150, 180], "stay": (10, 14)},
    ]
    
    # Seasonal multipliers for price thresholds
    SEASONAL_MULTIPLIERS = {
        # Peak summer - accept higher prices as "deals"
        7: 1.5, 8: 1.5,
        # Winter sun destinations
        11: 1.3, 12: 1.3, 1: 1.3, 2: 1.2,
        # Shoulder season - expect lower prices
        3: 0.9, 4: 0.9, 5: 0.9, 9: 0.9, 10: 0.9,
        # Default
        6: 1.0,
    }
    
    def __init__(self, db_path: str = 'flight_deals.db'):
        """Initialize Pearl Hunter with all dependencies"""
        print("🔮 Initializing Pearl Hunter...")
        
        self.db = FlightDatabase(db_path)
        # Note: unified_scraper is stateless, no need to instantiate
        self.publisher = WordPressPublisher()
        self.perplexity = PerplexityAI()
        
        # Load configurations
        self.origins = self._load_origins()
        self.destinations = self._load_destinations()
        self.blacklist = self._load_blacklist()
        self.priority_config = self._load_yaml('priority_routes.yaml')
        
        self.pearls_found_today = 0
        self.error_fares_found = 0
        print(f"✅ Pearl Hunter ready! {len(self.origins)} origins, {len(self.destinations)} destinations")
    
    def _load_yaml(self, filename: str) -> dict:
        """Load a YAML configuration file"""
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'data',
            filename
        )
        
        if not os.path.exists(config_path):
            print(f"⚠️  Config file not found: {config_path}")
            return {}
        
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    
    def _load_origins(self) -> List[Dict]:
        """Load origin airports from config"""
        config = self._load_yaml('origins.yaml')
        origins = config.get('origins', [])
        # Sort by priority
        return sorted(origins, key=lambda x: x.get('priority', 99))
    
    def _load_destinations(self) -> Dict[str, Dict]:
        """Load destination airports with metadata"""
        config = self._load_yaml('destinations.yaml')
        return config.get('destinations', {})
    
    def _load_blacklist(self) -> Dict:
        """Load blacklist configuration"""
        return self._load_yaml('blacklist.yaml')
    
    # ==================== SCANNING ====================
    
    def generate_scan_dates(self, window: Dict) -> List[Dict]:
        """
        Generate specific dates to scan for a given window type.
        
        Args:
            window: Window configuration dict
            
        Returns:
            List of date pairs to scan
        """
        today = datetime.now()
        dates = []
        
        for days in window['days_ahead']:
            outbound = today + timedelta(days=days)
            
            # For weekends - find the nearest Friday
            if window['name'] in ['weekend', 'long_weekend']:
                days_until_friday = (4 - outbound.weekday()) % 7
                if days_until_friday == 0 and outbound.weekday() != 4:
                    days_until_friday = 7
                outbound = outbound + timedelta(days=days_until_friday)
            
            min_stay, max_stay = window['stay']
            for stay in range(min_stay, max_stay + 1):
                inbound = outbound + timedelta(days=stay)
                dates.append({
                    'outbound': outbound.strftime('%Y-%m-%d'),
                    'inbound': inbound.strftime('%Y-%m-%d'),
                    'window': window['name'],
                    'stay_days': stay
                })
        
        return dates
    
    def scan_route(
        self,
        origin: str,
        destination: str,
        outbound_date: str,
        return_date: str
    ) -> List[Dict]:
        """
        Scan a single route for flight options.
        
        Args:
            origin: Origin airport code
            destination: Destination airport code
            outbound_date: Departure date (YYYY-MM-DD)
            return_date: Return date (YYYY-MM-DD)
            
        Returns:
            List of flight options with parsed data
        """
        try:
            # Use unified scraper (SerpAPI -> Playwright fallback)
            result = unified_search_flights(
                origin=origin,
                destination=destination,
                date=outbound_date,
                return_date=return_date,
                adults=1,
                currency='PLN'
            )
            
            if result.error:
                print(f"  ⚠️  Error: {result.error}")
                return []
            
            # Log source used
            print(f"  📡 Source: {result.source}")
            
            # Convert FlightInfo objects to dicts for compatibility
            flights = []
            for f in result.flights:
                flight = {
                    'airline': f.airline,
                    'price': f.price,
                    'currency': f.currency,
                    'departure_time': f.departure_time,
                    'arrival_time': f.arrival_time,
                    'stops': f.stops,
                    'duration': f.duration,
                    'origin': origin,
                    'destination': destination,
                    'outbound_date': outbound_date,
                    'return_date': return_date,
                    'is_round_trip': True,
                    'booking_url': getattr(f, 'booking_url', ''),
                    'is_best_flight': getattr(f, 'is_best', False),
                }
                flights.append(flight)
            
            # Add typical price for scoring
            if result.typical_price:
                for flight in flights:
                    flight['google_typical_price'] = result.typical_price
            
            return flights
            
        except Exception as e:
            print(f"  ⚠️  Error scanning {origin}→{destination}: {e}")
            return []
    
    # ==================== SEASONAL & ERROR FARE DETECTION ====================
    
    def get_seasonal_threshold(self, dest_code: str, travel_month: int) -> float:
        """
        Get seasonally-adjusted price threshold.
        
        Barcelona at 350 PLN in February is normal, but 350 PLN in August is a MEGA deal.
        
        Args:
            dest_code: Destination airport code
            travel_month: Month of travel (1-12)
            
        Returns:
            Adjusted max price threshold
        """
        dest_meta = self.destinations.get(dest_code, {})
        base_price = dest_meta.get('max_price_rnd_trip_pln', 500)
        
        # Get seasonal multiplier
        multiplier = self.SEASONAL_MULTIPLIERS.get(travel_month, 1.0)
        
        # Special case: winter sun destinations get extra bump in winter
        winter_sun_codes = ['TFS', 'LPA', 'ACE', 'FUE', 'AGP', 'ALC', 'RAK', 'SSH', 'HRG', 'MLE', 'MRU']
        if dest_code in winter_sun_codes and travel_month in [11, 12, 1, 2]:
            multiplier *= 1.1  # Extra 10% for winter sun
        
        return base_price * multiplier
    
    def detect_error_fare(self, flight: Dict, dest_meta: Dict) -> Tuple[bool, str]:
        """
        Detect potential error fares (pricing mistakes that disappear quickly).
        
        Error fares are typically:
        - 60%+ cheaper than typical price
        - Less than 50% of the max_price threshold
        
        Args:
            flight: Flight dictionary
            dest_meta: Destination metadata
            
        Returns:
            (is_error_fare, reason)
        """
        price = flight.get('price', 0)
        typical_price = flight.get('google_typical_price', 0) or dest_meta.get('typical_price_rnd_trip_pln', 0)
        max_price = dest_meta.get('max_price_rnd_trip_pln', 500)
        
        # Check 1: More than 60% cheaper than typical
        if typical_price and price > 0:
            discount_pct = ((typical_price - price) / typical_price) * 100
            if discount_pct >= 60:
                self.error_fares_found += 1
                return True, f"🚨 MOŻLIWY ERROR FARE! {discount_pct:.0f}% taniej niż typowa cena"
        
        # Check 2: Less than 50% of max threshold (anomalously low)
        if price < max_price * 0.5:
            self.error_fares_found += 1
            return True, f"🚨 ANOMALNIE NISKA CENA ({price} PLN < {max_price * 0.5:.0f} PLN)"
        
        # Check 3: Exotic destinations with huge discounts
        exotic_codes = ['BKK', 'CMB', 'MLE', 'MRU', 'DXB']
        if flight.get('destination') in exotic_codes:
            if typical_price and price < typical_price * 0.5:
                self.error_fares_found += 1
                return True, f"🚨 ERROR FARE EGZOTYKA! Cena 50%+ poniżej normy"
        
        return False, None
    
    def is_priority_route(self, origin: str, destination: str) -> Tuple[bool, int]:
        """
        Check if route is in priority list for more frequent scanning.
        
        Returns:
            (is_priority, tier) - tier 1 = highest priority
        """
        if not self.priority_config:
            return False, 0
        
        priority_routes = self.priority_config.get('priority_routes', {})
        
        # Check tier 1
        for route in priority_routes.get('tier_1', []):
            if route['origin'] == origin and route['destination'] == destination:
                return True, 1
        
        # Check tier 2
        for route in priority_routes.get('tier_2', []):
            if route['origin'] == origin and route['destination'] == destination:
                return True, 2
        
        # Check tier 3 (exotic)
        for route in priority_routes.get('tier_3_exotic', []):
            if route['origin'] == origin and route['destination'] == destination:
                return True, 3
        
        return False, 0
    
    # ==================== FILTERING ====================
    
    def is_blacklisted(self, origin: str, destination: str, airline: str) -> bool:
        """Check if a route or airline is blacklisted"""
        # Check route blacklist
        route_blacklist = self.blacklist.get('routes') or []
        for rule in route_blacklist:
            if rule and rule.get('origin') == origin and rule.get('destination') == destination:
                return True
        
        # Check airline blacklist
        airline_blacklist = self.blacklist.get('airlines') or []
        for rule in airline_blacklist:
            if rule and rule.get('name', '').lower() in airline.lower():
                return True
        
        return False
    
    def filter_by_price(self, flight: Dict, dest_meta: Dict, cached_percentile: Optional[float] = -1.0) -> Tuple[bool, str]:
        """
        Filter 1: Price Cap (Hard limit with seasonal adjustment).
        
        Returns:
            (passed, reason)
        """
        price = flight.get('price', 0)
        dest_code = flight.get('destination', '')
        
        # Get travel month for seasonal adjustment
        outbound_date = flight.get('outbound_date', '')
        travel_month = 6  # Default to June if no date
        if outbound_date:
            try:
                travel_month = int(outbound_date.split('-')[1])
            except (IndexError, ValueError):
                pass
        
        # Get seasonally-adjusted threshold
        seasonal_max = self.get_seasonal_threshold(dest_code, travel_month)
        
        # Also check dynamic percentile if available
        if cached_percentile != -1.0:
            dynamic_threshold = cached_percentile
        else:
            dynamic_threshold = self.db.get_price_percentile(
                flight['origin'],
                flight['destination'],
                days=30,
                percentile=15
            )
        
        # Use the lower of seasonal and dynamic thresholds
        effective_limit = seasonal_max
        if dynamic_threshold:
            effective_limit = min(seasonal_max, dynamic_threshold)
        
        if price > effective_limit:
            return False, f"Cena {price} > limit {effective_limit:.0f} (sezon: x{self.SEASONAL_MULTIPLIERS.get(travel_month, 1.0)})"
        
        return True, f"Cena OK: {price} <= {effective_limit:.0f}"
    
    def filter_by_quality(self, flight: Dict, dest_meta: Dict) -> Tuple[bool, str]:
        """
        Filter 2: Quality (stops, duration, layover times).
        
        Returns:
            (passed, reason)
        """
        stops = flight.get('stops', 0)
        duration = flight.get('duration', 0)  # in minutes
        typical_duration = dest_meta.get('typical_duration_minutes', 180)
        trip_type = dest_meta.get('trip_type', 'city_break')
        
        # Max stops based on trip type
        if trip_type in ['city_break', 'weekend']:
            max_stops = 0  # Direct only for short trips
        elif trip_type in ['wakacje', 'przygoda']:
            max_stops = 1
        else:  # egzotyka
            max_stops = 2
        
        if stops > max_stops:
            return False, f"Za dużo przesiadek: {stops} (max: {max_stops})"
        
        # Max duration = typical + 50% (unless direct is unavailable)
        max_duration = typical_duration * 1.5
        if duration > max_duration and stops == 0:
            # Direct flights can be slightly longer
            max_duration = typical_duration * 1.8
        
        if duration > max_duration:
            return False, f"Za długi lot: {duration}min (max: {max_duration:.0f}min)"
        
        return True, "Jakość OK"
    
    def calculate_pearl_score(self, flight: Dict, dest_meta: Dict, cached_24h_price: Optional[float] = -1.0) -> Dict:
        """
        Calculate Pearl Score (0-100) with 4 components:
        - Price Impact (40%): How much cheaper than typical (uses Google data!)
        - Quality Impact (25%): Direct vs stops, duration
        - Timing Impact (20%): Weekend vs weekday departure
        - Freshness Impact (15%): Did price drop recently?
        
        Returns:
            Dict with total score, breakdown, and is_pearl flag
        """
        score = {'price': 0, 'quality': 0, 'timing': 0, 'freshness': 0}
        
        price = flight.get('price', 0)
        
        # Prefer Google's typical price over static config!
        google_typical = flight.get('google_typical_price', 0)
        config_typical = dest_meta.get('typical_price_rnd_trip_pln', price)
        typical_price = google_typical if google_typical > 0 else config_typical
        
        # Use Google's price level if available (BEST INDICATOR!)
        google_price_level = flight.get('google_price_level', 'typical')
        
        # === PRICE IMPACT (40%) ===
        if google_price_level == 'low':
            # Google says it's low - auto 30+ points!
            score['price'] = 35
            print(f"    📊 Google: price_level='low' → +35 price score")
        elif typical_price > 0:
            discount_pct = (typical_price - price) / typical_price * 100
            
            if discount_pct >= 50:
                score['price'] = 40  # Mega deal
            elif discount_pct >= 40:
                score['price'] = 35
            elif discount_pct >= 30:
                score['price'] = 28
            elif discount_pct >= 20:
                score['price'] = 20
            elif discount_pct >= 10:
                score['price'] = 12
            else:
                score['price'] = 5  # Just under limit
        
        # === QUALITY IMPACT (25%) ===
        stops = flight.get('stops', 0)
        duration = flight.get('duration', 0)
        typical_duration = dest_meta.get('typical_duration_minutes', 180)
        
        if stops == 0:
            score['quality'] = 25  # Direct flight
        elif stops == 1:
            if duration <= typical_duration * 1.5:
                score['quality'] = 18  # Acceptable 1 stop
            else:
                score['quality'] = 10  # Long 1 stop
        else:
            score['quality'] = 5  # Multiple stops
        
        # === TIMING IMPACT (20%) ===
        try:
            outbound_date = datetime.strptime(flight.get('outbound_date', ''), '%Y-%m-%d')
            departure_dow = outbound_date.weekday()  # 0=Mon, 4=Fri, 6=Sun
            
            if departure_dow in [3, 4]:  # Thursday, Friday
                score['timing'] = 20  # Perfect for weekend trips
            elif departure_dow == 5:  # Saturday
                score['timing'] = 15
            elif departure_dow == 6:  # Sunday
                score['timing'] = 12
            else:  # Mon-Wed
                score['timing'] = 8
        except (ValueError, TypeError):
            score['timing'] = 10  # Default
        
        # === FRESHNESS IMPACT (15%) ===
        # Now uses Google price_trend if available, falls back to our DB
        price_trend = flight.get('price_trend', '')
        price_trend_pct = flight.get('price_trend_pct', 0)
        consecutive_drops = flight.get('consecutive_drops', 0)
        
        if price_trend == 'falling':
            # Google shows prices are dropping!
            if consecutive_drops >= 3:
                score['freshness'] = 15  # Multi-day drop streak
                print(f"    📉 Price trend: falling ({price_trend_pct:.1f}%), {consecutive_drops} drops")
            else:
                score['freshness'] = 12
        elif price_trend_pct < -5:
            score['freshness'] = 10  # Moderate drop
        else:
            # Fallback to our DB data
            if cached_24h_price != -1.0:
                yesterday_price = cached_24h_price
            else:
                yesterday_price = self.db.get_price_24h_ago(
                    flight.get('origin', ''),
                    flight.get('destination', '')
                )
            
            if yesterday_price and yesterday_price > 0:
                if price < yesterday_price * 0.9:
                    score['freshness'] = 15  # HOT DEAL - 10%+ drop
                elif price < yesterday_price:
                    score['freshness'] = 10  # Price dropped
                else:
                    score['freshness'] = 5   # Stable price
            else:
                score['freshness'] = 8  # No historical data
        
        # === BONUS: Google's Best Flight ===
        if flight.get('is_best_flight'):
            score['quality'] = min(25, score['quality'] + 3)  # +3 bonus, max 25
            print(f"    ⭐ Google Best Flight: +3 quality bonus")
        
        # === BONUS: Green flight (lower carbon) ===
        carbon_vs_typical = flight.get('carbon_vs_typical_pct', 0)
        if carbon_vs_typical and carbon_vs_typical < -15:
            score['quality'] = min(25, score['quality'] + 2)  # +2 for eco-friendly
            print(f"    🌱 Green flight ({carbon_vs_typical:.0f}% vs typical): +2 quality")
        
        total = sum(score.values())
        
        return {
            'total': total,
            'breakdown': score,
            'is_pearl': total >= self.PEARL_SCORE_MINIMUM
        }
    
    def is_pearl(self, flight: Dict, dest_meta: Dict, cached_percentile: Optional[float] = -1.0, cached_24h_price: Optional[float] = -1.0) -> Tuple[bool, str, Optional[Dict]]:
        """
        Main filtering function: Check if a flight qualifies as a pearl.
        
        Returns:
            (is_pearl, reason, score_details)
        """
        # Pre-check: blacklist
        if self.is_blacklisted(
            flight.get('origin', ''),
            flight.get('destination', ''),
            flight.get('airline', '')
        ):
            return False, "Blacklisted route/airline", None
        
        # Filter 1: Price Cap
        price_ok, price_reason = self.filter_by_price(flight, dest_meta, cached_percentile)
        if not price_ok:
            return False, price_reason, None
        
        # Filter 2: Quality
        quality_ok, quality_reason = self.filter_by_quality(flight, dest_meta)
        if not quality_ok:
            return False, quality_reason, None
        
        # Filter 3: Pearl Score
        score_details = self.calculate_pearl_score(flight, dest_meta, cached_24h_price)
        
        if not score_details['is_pearl']:
            return False, f"Score {score_details['total']} < {self.PEARL_SCORE_MINIMUM}", score_details
        
        return True, f"🔮 PEARL! Score: {score_details['total']}", score_details
    
    # ==================== DEAL HANDLING ====================
    
    def generate_deal_hash(self, flight: Dict) -> str:
        """Generate unique hash for a deal"""
        data = f"{flight['origin']}-{flight['destination']}-{flight['outbound_date']}-{flight['return_date']}-{flight['airline']}"
        return hashlib.md5(data.encode()).hexdigest()
    
    def handle_pearl(self, flight: Dict, dest_meta: Dict, score_details: Dict) -> str:
        """
        Handle a discovered pearl: save to DB, publish to WordPress.
        
        Returns:
            Status: CREATED, PRICE_DROP, EXPIRED, UNCHANGED, SKIPPED
        """
        if self.pearls_found_today >= self.MAX_PEARLS_PER_DAY:
            return "SKIPPED (daily limit)"
        
        deal_hash = self.generate_deal_hash(flight)
        existing = self.db.get_pearl_by_hash(deal_hash)
        
        typical_price = dest_meta.get('typical_price_rnd_trip_pln', flight['price'])
        
        if not existing:
            # New pearl - enrich and publish
            print(f"  🆕 New pearl: {flight['origin']}→{flight['destination']}")
            
            # Enrich with AI description
            enriched = self.perplexity.enrich_flight_deal(flight)
            
            # Add metadata
            enriched['typical_price'] = typical_price
            enriched['pearl_score'] = score_details['total']
            enriched['deal_hash'] = deal_hash
            enriched['trip_type'] = dest_meta.get('trip_type', 'city_break')
            enriched['continent'] = dest_meta.get('continent', 'Europa')
            enriched['region'] = dest_meta.get('region', '')
            
            # Publish to WordPress
            try:
                post_id = self.publisher.create_post(enriched, status='publish')
                enriched['wp_post_id'] = post_id
                print(f"  ✅ Published to WordPress: Post #{post_id}")
            except Exception as e:
                print(f"  ⚠️  Failed to publish: {e}")
                enriched['wp_post_id'] = None
            
            # Calculate expiry (1 day before departure)
            try:
                dep_date = flight.get('departure_date') or flight.get('outbound_date', '')
                outbound = datetime.strptime(dep_date, '%Y-%m-%d')
                expires_at = (outbound - timedelta(days=1)).isoformat()
            except (ValueError, TypeError):
                expires_at = None
            
            enriched['expires_at'] = expires_at
            
            # Save to database
            self.db.save_pearl(enriched)
            self.pearls_found_today += 1
            
            return "CREATED"
        
        else:
            # Existing pearl - check price changes
            old_price = existing.get('price', 0)
            new_price = flight.get('price', 0)
            
            if new_price < old_price * 0.95:  # Price dropped by 5%+
                print(f"  📉 Price drop: {old_price} → {new_price}")
                
                # Update database
                self.db.update_pearl(deal_hash, {
                    'price': new_price,
                    'pearl_score': score_details['total']
                })
                
                # Update WordPress if we have post ID
                if existing.get('wp_post_id'):
                    try:
                        self.publisher.update_post(existing['wp_post_id'], {
                            **flight,
                            'price': new_price,
                            'price_dropped': True,
                            'previous_price': old_price
                        })
                    except Exception as e:
                        print(f"  ⚠️  Failed to update WP: {e}")
                
                return "PRICE_DROP"
            
            elif new_price > old_price * 1.15:  # Price increased by 15%+
                print(f"  📈 Price increased: {old_price} → {new_price}, archiving")
                self.db.archive_pearl(deal_hash)
                return "EXPIRED"
            
            else:
                return "UNCHANGED"
    
    # ==================== MAIN SCANNING LOOP ====================
    
    def scan_all_routes(self, priority_only: bool = True) -> Dict:
        """
        Scan all configured routes for pearls.
        
        Args:
            priority_only: If True, only scan priority 1 origins
            
        Returns:
            Summary statistics
        """
        stats = {
            'routes_scanned': 0,
            'flights_found': 0,
            'pearls_found': 0,
            'rejected': {'price': 0, 'quality': 0, 'score': 0, 'blacklist': 0}
        }
        
        print(f"\n{'='*60}")
        print(f"🔮 Pearl Hunter Scan - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print(f"{'='*60}\n")
        
        # Filter origins by priority
        origins = [o for o in self.origins if not priority_only or o.get('priority', 99) == 1]
        print(f"📍 Scanning from {len(origins)} origins")
        
        for origin_config in origins:
            origin = origin_config['code']
            print(f"\n🛫 Origin: {origin} ({origin_config.get('name', '')})")
            
            for dest_code, dest_meta in self.destinations.items():
                if origin == dest_code:
                    continue  # Skip same airport
                
                # Pre-fetch price history to avoid N+1 queries
                cached_percentile = self.db.get_price_percentile(
                    origin,
                    dest_code,
                    days=30,
                    percentile=15
                )
                cached_24h_price = self.db.get_price_24h_ago(
                    origin,
                    dest_code
                )

                # Generate scan dates for all windows
                for window in self.SCAN_WINDOWS:
                    scan_dates = self.generate_scan_dates(window)
                    
                    for date_pair in scan_dates[:3]:  # Limit to first 3 dates per window
                        stats['routes_scanned'] += 1
                        
                        print(f"  📅 {origin}→{dest_code} ({date_pair['outbound']} - {date_pair['inbound']})")
                        
                        flights = self.scan_route(
                            origin,
                            dest_code,
                            date_pair['outbound'],
                            date_pair['inbound']
                        )
                        
                        stats['flights_found'] += len(flights)
                        
                        for flight in flights:
                            is_deal, reason, score = self.is_pearl(
                                flight,
                                dest_meta,
                                cached_percentile,
                                cached_24h_price
                            )
                            
                            if is_deal:
                                status = self.handle_pearl(flight, dest_meta, score)
                                if status in ['CREATED', 'PRICE_DROP']:
                                    stats['pearls_found'] += 1
                            else:
                                # Track rejection reasons
                                if 'Cena' in reason:
                                    stats['rejected']['price'] += 1
                                elif 'przesiadek' in reason or 'długi' in reason:
                                    stats['rejected']['quality'] += 1
                                elif 'Score' in reason:
                                    stats['rejected']['score'] += 1
                                elif 'Blacklist' in reason:
                                    stats['rejected']['blacklist'] += 1
        
        print(f"\n{'='*60}")
        print(f"📊 Scan Summary:")
        print(f"   Routes scanned: {stats['routes_scanned']}")
        print(f"   Flights analyzed: {stats['flights_found']}")
        print(f"   🔮 Pearls found: {stats['pearls_found']}")
        print(f"   Rejected - Price: {stats['rejected']['price']}")
        print(f"   Rejected - Quality: {stats['rejected']['quality']}")
        print(f"   Rejected - Score: {stats['rejected']['score']}")
        print(f"{'='*60}\n")
        
        return stats
    
    def scan_single_route(self, origin: str, destination: str) -> Dict:
        """
        Scan a single route for testing/debugging.
        
        Args:
            origin: Origin airport code
            destination: Destination airport code
            
        Returns:
            Results for this route
        """
        print(f"\n🔍 Testing route: {origin} → {destination}")
        
        dest_meta = self.destinations.get(destination)
        if not dest_meta:
            print(f"⚠️  Destination {destination} not in config!")
            return {}
        
        results = {
            'route': f"{origin}→{destination}",
            'flights': [],
            'pearls': []
        }
        
        # Test with next weekend
        today = datetime.now()
        days_until_friday = (4 - today.weekday()) % 7
        if days_until_friday == 0:
            days_until_friday = 7
        
        outbound = (today + timedelta(days=days_until_friday + 7)).strftime('%Y-%m-%d')
        inbound = (today + timedelta(days=days_until_friday + 10)).strftime('%Y-%m-%d')
        
        print(f"📅 Dates: {outbound} → {inbound}")
        
        flights = self.scan_route(origin, destination, outbound, inbound)
        
        print(f"✈️  Found {len(flights)} flights\n")
        
        # Pre-fetch for single route too
        cached_percentile = self.db.get_price_percentile(origin, destination, days=30, percentile=15)
        cached_24h_price = self.db.get_price_24h_ago(origin, destination)

        for i, flight in enumerate(flights[:5], 1):  # Top 5
            is_deal, reason, score = self.is_pearl(
                flight,
                dest_meta,
                cached_percentile,
                cached_24h_price
            )
            
            print(f"{i}. {flight.get('airline', 'Unknown')}")
            print(f"   Price: {flight.get('price', 0)} PLN")
            print(f"   Stops: {flight.get('stops', 0)}")
            print(f"   Duration: {flight.get('duration', 0)} min")
            print(f"   Result: {reason}")
            if score:
                print(f"   Score breakdown: {score['breakdown']}")
            print()
            
            results['flights'].append({
                'airline': flight.get('airline'),
                'price': flight.get('price'),
                'stops': flight.get('stops'),
                'is_pearl': is_deal,
                'reason': reason
            })
            
            if is_deal:
                results['pearls'].append(flight)
        
        return results
    
    def close(self):
        """Clean up resources"""
        self.db.close()


def main():
    """Test Pearl Hunter"""
    hunter = PearlHunter()
    
    # Test single route
    hunter.scan_single_route('WAW', 'BCN')
    
    hunter.close()


if __name__ == '__main__':
    main()
