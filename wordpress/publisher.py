"""
WordPress Publisher Module

Publishes flight deals to WordPress site via REST API
"""

import requests
from typing import Dict, Optional, List
import os
import sys
from dotenv import load_dotenv
from datetime import datetime
from data.airports import get_city_name

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from brain.perplexity import PerplexityAI
    PERPLEXITY_AVAILABLE = True
except ImportError:
    PERPLEXITY_AVAILABLE = False

load_dotenv()


class WordPressPublisher:
    """Handles publishing flight deals to WordPress"""
    
    def __init__(self, site_url: str = None, username: str = None, app_password: str = None):
        """
        Initialize WordPress publisher with connection pooling.
        
        Args:
            site_url: WordPress site URL (e.g., 'http://flyndooor.local')
            username: WordPress username
            app_password: WordPress Application Password
        """
        self.site_url = site_url or os.getenv('WP_SITE_URL', 'http://flyndooor.local')
        self.username = username or os.getenv('WP_USERNAME')
        self.app_password = app_password or os.getenv('WP_APP_PASSWORD')
        
        # Remove trailing slash
        self.site_url = self.site_url.rstrip('/')
        
        # REST API endpoint for custom post type 'okazje'
        self.api_url = f"{self.site_url}/wp-json/wp/v2"
        self.post_type = "okazje"  # Custom post type
        
        # Setup connection pooling with retry
        self.session = self._create_session()
        
        if not self.username or not self.app_password:
            print("⚠️  WordPress credentials not set. Set WP_USERNAME and WP_APP_PASSWORD in .env")
    
    def _create_session(self) -> requests.Session:
        """Create a session with connection pooling and retry configuration"""
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        
        session = requests.Session()
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "POST", "PUT", "DELETE", "OPTIONS", "TRACE"]
        )
        
        # Create adapter with connection pooling
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,
            pool_maxsize=10
        )
        
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    def get_existing_routes(self) -> set:
        """
        Fetch existing deal routes from WordPress to prevent duplicates.
        Returns a set of (origin, destination) tuples.
        """
        routes = set()
        
        if not self.username or not self.app_password:
            return routes
        
        try:
            # Fetch recent deals - max 100 per page, get all recent ones
            page = 1
            per_page = 100
            
            while True:
                response = self.session.get(
                    f"{self.api_url}/{self.post_type}",
                    params={'per_page': per_page, 'page': page, 'status': 'publish'},
                    auth=(self.username, self.app_password),
                    timeout=15
                )
                
                if response.status_code == 400:
                    # No more pages
                    break
                    
                response.raise_for_status()
                posts = response.json()
                
                if not posts:
                    break
                
                for post in posts:
                    # Try to extract route from title (format: "Origin → Destination za X PLN")
                    title = post.get('title', {}).get('rendered', '')
                    if '→' in title:
                        parts = title.split('→')
                        if len(parts) >= 2:
                            origin = parts[0].strip()
                            # Extract destination (before "za")
                            dest_part = parts[1].split(' za ')[0].strip()
                            routes.add((origin, dest_part))
                    
                    # Also try ACF fields if available
                    acf = post.get('acf', {})
                    if acf:
                        origin_code = acf.get('lotnisko_wylotu', '')
                        dest_code = acf.get('lotnisko_przylotu', '')
                        if origin_code and dest_code:
                            routes.add((origin_code, dest_code))
                
                # Check if there are more pages
                total_pages = int(response.headers.get('X-WP-TotalPages', 1))
                if page >= total_pages:
                    break
                page += 1
            
            print(f"📋 Found {len(routes)} existing routes in WordPress")
            
        except Exception as e:
            print(f"⚠️ Could not fetch existing routes: {e}")
        
        return routes
    
    def create_post(
        self,
        flight: Dict,
        status: str = 'draft',
        category_id: Optional[int] = None
    ) -> Optional[int]:
        """
        Create a WordPress post for a flight deal
        
        Args:
            flight: Flight dictionary with deal info
            status: Post status ('draft' or 'publish')
            category_id: WordPress category ID
            
        Returns:
            Post ID if successful, None otherwise
        """
        if not self.username or not self.app_password:
            print("❌ Cannot create post: WordPress credentials missing")
            return None
        
        # Generate post title and content
        title = self._generate_title(flight)
        content = self._generate_content(flight)
        
        # Prepare post data
        post_data = {
            'title': title,
            'content': content,
            'status': status,
            'format': 'standard'
        }
        
        # Add category if provided
        if category_id:
            post_data['categories'] = [category_id]
        
        # Add ACF fields with real flight data
        acf_fields = self._generate_meta_fields(flight)
        if acf_fields:
            post_data['acf'] = acf_fields  # ACF REST API uses 'acf' key
        
        try:
            # Use CPT endpoint directly with session pooling
            response = self.session.post(
                f"{self.api_url}/{self.post_type}",
                json=post_data,
                auth=(self.username, self.app_password),
                timeout=15
            )
            response.raise_for_status()
            
            post_id = response.json().get('id')
            post_url = f"{self.site_url}/wp-admin/post.php?post={post_id}&action=edit"
            print(f"✓ Created WordPress '{self.post_type}' #{post_id}: {title}")
            print(f"  Edit: {post_url}")
            
            # Save ACF fields using REST API first (more reliable with custom plugin)
            if post_id and acf_fields:
                saved_via_rest = self._save_acf_fields(post_id, acf_fields)
                if saved_via_rest:
                    print(f"  ✓ ACF fields saved via REST API")
                else:
                    # Fallback to Playwright if REST fails
                    print(f"  ⚠️ REST API failed, trying Playwright fallback")
                    try:
                        from wordpress.acf_filler import WordPressACFFiller
                        with WordPressACFFiller() as filler:
                            if filler.fill_acf_fields(post_id, acf_fields):
                                print(f"  ✓ ACF fields saved via Playwright")
                    except Exception as e:
                        print(f"  ❌ Playwright fallback also failed: {e}")
            
            return post_id
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error creating WordPress post: {e}")
            return None
    
    def update_post(self, post_id: int, flight: Dict) -> bool:
        """
        Update an existing WordPress post with new flight data
        
        Args:
            post_id: WordPress post ID
            flight: Updated flight dictionary
            
        Returns:
            True if successful, False otherwise
        """
        if not self.username or not self.app_password:
            return False
        
        content = self._generate_content(flight)
        
        try:
            response = self.session.post(
                f"{self.api_url}/{self.post_type}/{post_id}",
                json={'content': content},
                auth=(self.username, self.app_password),
                timeout=10
            )
            response.raise_for_status()
            print(f"✓ Updated WordPress '{self.post_type}' #{post_id}")
            return True
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error updating WordPress post: {e}")
            return False
    
    def delete_post(self, post_id: int) -> bool:
        """
        Delete a WordPress post (or move to trash)
        
        Args:
            post_id: WordPress post ID
            
        Returns:
            True if successful, False otherwise
        """
        if not self.username or not self.app_password:
            return False
        
        try:
            response = self.session.delete(
                f"{self.api_url}/{self.post_type}/{post_id}",
                auth=(self.username, self.app_password),
                timeout=10
            )
            response.raise_for_status()
            print(f"✓ Deleted WordPress '{self.post_type}' #{post_id}")
            return True
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Error deleting WordPress post: {e}")
            return False
    
    def _save_acf_fields(self, post_id: int, acf_fields: Dict) -> bool:
        """
        Save ACF fields to a post using WordPress meta.
        ACF stores custom fields as post meta with the field name as key.
        """
        try:
            # Build meta update payload - ACF fields are stored as regular meta
            meta_payload = {}
            for field_name, value in acf_fields.items():
                if value is not None and value != '':
                    # Convert booleans to ACF format (1/0 or string)
                    if isinstance(value, bool):
                        meta_payload[field_name] = '1' if value else '0'
                    else:
                        meta_payload[field_name] = str(value)
            
            # Update post with meta fields
            response = self.session.post(
                f"{self.api_url}/{self.post_type}/{post_id}",
                json={'meta': meta_payload},
                auth=(self.username, self.app_password),
                timeout=10
            )
            
            if response.status_code == 200:
                print(f"  ✓ ACF fields saved to post #{post_id}")
                return True
            else:
                # Try alternative: update individual meta via /meta endpoint
                print(f"  ⚠️ Meta update returned {response.status_code}, trying acf key...")
                
                # Try with 'acf' key
                response2 = self.session.post(
                    f"{self.api_url}/{self.post_type}/{post_id}",
                    json={'acf': acf_fields},
                    auth=(self.username, self.app_password),
                    timeout=10
                )
                
                if response2.status_code == 200:
                    print(f"  ✓ ACF fields saved via acf key")
                    return True
                    
                print(f"  ⚠️ ACF fields may need manual setup - check WordPress")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"  ⚠️ Error saving ACF fields: {e}")
            return False
    
    def _generate_meta_fields(self, flight: Dict) -> Dict:
        """
        Generate WordPress ACF fields from flight data.
        Maps all required fields for 'okazje' CPT.
        Uses Perplexity AI for content enrichment when available.
        """
        # Enrich flight data with Perplexity AI
        if PERPLEXITY_AVAILABLE:
            ai = PerplexityAI()
            flight = ai.enrich_flight_deal(flight)
        
        # Extract flight data with fallbacks for different field names
        price = flight.get('price', 0)
        currency = flight.get('currency', 'PLN')
        origin = flight.get('origin', '')
        destination = flight.get('destination', '')
        airline = flight.get('airline', '')
        # Handle both departure_date and outbound_date
        departure_date = flight.get('departure_date') or flight.get('outbound_date', '')
        departure_time = flight.get('departure_time', '')
        return_date = flight.get('return_date', '')  # For round-trip
        is_roundtrip = flight.get('is_roundtrip', bool(return_date)) or flight.get('is_round_trip', bool(return_date))
        stops = flight.get('stops', 0)
        
        # Ensure departure_date and return_date are in flight dict for booking URL
        flight['departure_date'] = departure_date
        flight['return_date'] = return_date
        
        # Generate working booking URL
        booking_url = self._generate_booking_url(flight)
        
        # Get full city and country names (from AI enrichment or fallback)
        origin_city = flight.get('origin_city_full') or self._get_city_name(origin)
        destination_city = flight.get('destination_city_full') or self._get_city_name(destination)
        origin_country = flight.get('origin_country') or self._get_country_name(origin)
        destination_country = flight.get('destination_country') or self._get_country_name(destination)
        
        # Get AI description or generate fallback
        ai_description = flight.get('ai_description', '')
        
        # Determine continent
        continent = self._get_continent(destination)
        
        # Calculate discount if we have historical average
        discount_percent = flight.get('discount_percent', 0)
        regular_price = flight.get('historical_avg', flight.get('typical_price', price))
        
        # Build ACF fields dict matching exactly WordPress field names
        # Field names verified from WordPress ACF configuration
        acf_fields = {
            # Podstawowe informacje (Basic Information)
            'miasto_wylotu': origin_city,
            'miasto_przylotu': destination_city,
            'lotnisko_wylotu': origin,  # Airport code
            'lotnisko_przylotu': destination,  # Airport code
            'data_wylotu': departure_date,  # YYYY-MM-DD
            'data_powrotu': return_date if is_roundtrip else '',  # Round-trip return date
            
            # Cena i rezerwacja (Price and Reservation)
            'cena': str(int(price)) if price else '',
            'cena_regularna': str(int(regular_price)) if regular_price and regular_price != price else '',
            'rabat': str(int(discount_percent)) if discount_percent else '',  # NOT 'procent_rabatu'
            'waluta': currency,
            'link_rezerwacji': booking_url,  # NOT 'link_do_rezerwacji'
            
            # Szczegóły przewoźnika (Carrier Details)
            'linia_lotnicza': airline,
            'typ_lotu': 'bezposredni' if stops == 0 else 'z_przesiadka',
            'klasa_podrozy': 'ekonomiczna',
            
            # Dodatkowe opcje (Additional Options)
            'bagaz_podreczny': '1' if flight.get('hand_luggage', True) else '0',
            'bagaz_rejestrowany': '1' if flight.get('checked_luggage', False) else '0',
            'wyroznienie': '1' if flight.get('featured', False) else '0',  # NOT 'wyrozniona_oferta'
            'data_wygasniecia': flight.get('expires_at', ''),  # NOT 'data_wygasniecia_oferty'
            'pokaz_mape': '0',
            
            # Informacje o kierunku (Direction Info)
            'kontynent': continent.lower() if continent else 'europa',
        }
        
        return acf_fields
    
    def _get_country_name(self, airport_code: str) -> str:
        """Get full country name from airport code"""
        countries = {
            # Poland
            'WAW': 'Polska', 'KRK': 'Polska', 'GDN': 'Polska',
            'WRO': 'Polska', 'POZ': 'Polska', 'KTW': 'Polska',
            # Spain
            'BCN': 'Hiszpania', 'MAD': 'Hiszpania', 'AGP': 'Hiszpania',
            'PMI': 'Hiszpania', 'ALC': 'Hiszpania', 'VLC': 'Hiszpania',
            'TFS': 'Hiszpania (Wyspy Kanaryjskie)', 'LPA': 'Hiszpania (Wyspy Kanaryjskie)',
            # Italy
            'FCO': 'Włochy', 'MXP': 'Włochy', 'VCE': 'Włochy', 'NAP': 'Włochy',
            # UK
            'LHR': 'Wielka Brytania', 'STN': 'Wielka Brytania', 'LGW': 'Wielka Brytania',
            # France
            'CDG': 'Francja', 'ORY': 'Francja', 'NCE': 'Francja',
            # Germany
            'FRA': 'Niemcy', 'MUC': 'Niemcy', 'BER': 'Niemcy',
            # Other
            'AMS': 'Holandia', 'BRU': 'Belgia', 'VIE': 'Austria',
            'PRG': 'Czechy', 'BUD': 'Węgry', 'LIS': 'Portugalia',
            'ATH': 'Grecja', 'DUB': 'Irlandia',
        }
        return countries.get(airport_code, 'Europa')
    
    def _generate_booking_url(self, flight: Dict) -> str:
        """
        Generate a WORKING booking URL for the specific airline.
        Supports both one-way and round-trip flights.
        """
        airline = flight.get('airline', '').lower()
        origin = flight.get('origin', '')
        destination = flight.get('destination', '')
        date_out = flight.get('departure_date', '')
        date_in = flight.get('return_date', '')
        is_roundtrip = bool(date_in)
        
        # Ryanair - direct search URL (supports round-trip)
        if 'ryanair' in airline:
            if is_roundtrip:
                return (
                    f"https://www.ryanair.com/pl/pl/trip/flights/select?"
                    f"adults=1&teens=0&children=0&infants=0&"
                    f"dateOut={date_out}&dateIn={date_in}&"
                    f"isConnectedFlight=false&isReturn=true&"
                    f"discount=0&promoCode=&originIata={origin}&destinationIata={destination}"
                )
            else:
                return (
                    f"https://www.ryanair.com/pl/pl/trip/flights/select?"
                    f"adults=1&teens=0&children=0&infants=0&"
                    f"dateOut={date_out}&dateIn=&"
                    f"isConnectedFlight=false&isReturn=false&"
                    f"discount=0&promoCode=&originIata={origin}&destinationIata={destination}"
                )
        
        # Wizz Air - direct search URL (supports round-trip)
        elif 'wizz' in airline:
            if is_roundtrip:
                return (
                    f"https://wizzair.com/pl-pl/booking/select-flight/"
                    f"{origin}/{destination}/{date_out}/{date_in}/1/0/0/null"
                )
            else:
                return (
                    f"https://wizzair.com/pl-pl/booking/select-flight/"
                    f"{origin}/{destination}/{date_out}/null/1/0/0/null"
                )
        
        # LOT Polish Airlines
        elif 'lot' in airline.lower() or 'polish' in airline.lower():
            if is_roundtrip:
                return (
                    f"https://www.lot.com/pl/pl/booking?"
                    f"departureCity={origin}&arrivalCity={destination}&"
                    f"departureDate={date_out}&returnDate={date_in}&"
                    f"tripType=roundTrip&adults=1&children=0&infants=0"
                )
            else:
                return (
                    f"https://www.lot.com/pl/pl/booking?"
                    f"departureCity={origin}&arrivalCity={destination}&"
                    f"departureDate={date_out}&tripType=oneWay&adults=1&children=0&infants=0"
                )
        
        # EasyJet
        elif 'easyjet' in airline:
            if is_roundtrip:
                return (
                    f"https://www.easyjet.com/pl/search?"
                    f"origin={origin}&destination={destination}&"
                    f"oDate={date_out}&rDate={date_in}&isOneWay=false&adults=1"
                )
            else:
                return (
                    f"https://www.easyjet.com/pl/search?"
                    f"origin={origin}&destination={destination}&"
                    f"oDate={date_out}&isOneWay=true&adults=1"
                )
        
        # Default: Google Flights search (always works, supports round-trip)
        else:
            if is_roundtrip:
                return (
                    f"https://www.google.com/travel/flights?q=Flights+from+{origin}+to+"
                    f"{destination}+departing+{date_out}+returning+{date_in}&curr=PLN&hl=pl"
                )
            else:
                return (
                    f"https://www.google.com/travel/flights?"
                    f"q=Flights+from+{origin}+to+{destination}+on+{date_out}&curr=PLN&hl=pl"
                )
    
    def _get_city_name(self, airport_code: str) -> str:
        """Convert airport code to city name using centralized airport data"""
        return get_city_name(airport_code)
    
    def _get_continent(self, airport_code: str) -> str:
        """Determine continent from airport code"""
        # European airports
        european_airports = [
            'LHR', 'STN', 'LGW', 'LTN', 'LCY',  # London
            'CDG', 'ORY', 'NCE', 'LYS', 'MRS',  # France
            'BCN', 'MAD', 'AGP', 'PMI', 'ALC',  # Spain
            'FCO', 'MXP', 'VCE', 'NAP', 'BLQ',  # Italy
            'AMS', 'BRU', 'DUS', 'FRA', 'MUC',  # Netherlands, Belgium, Germany
            'CPH', 'ARN', 'OSL', 'HEL',  # Scandinavia
            'DUB', 'EDI', 'MAN', 'BHX',  # Ireland, UK
            'LIS', 'OPO', 'FAO',  # Portugal
            'ATH', 'SKG',  # Greece
            'PRG', 'BUD', 'VIE', 'WAW', 'KRK',  # Central Europe
        ]
        
        if airport_code in european_airports:
            return 'Europa'
        elif airport_code in ['JFK', 'LAX', 'ORD', 'MIA', 'SFO', 'EWR', 'BOS', 'DCA']:
            return 'Ameryka Północna'
        elif airport_code in ['DXB', 'DOH', 'AUH', 'TLV', 'CAI']:
            return 'Azja'  # or 'Bliski Wschód'
        elif airport_code in ['BKK', 'SIN', 'HKG', 'NRT', 'ICN', 'PVG']:
            return 'Azja'
        else:
            return 'Europa'  # Default to Europe
    
    def _generate_title(self, flight: Dict) -> str:
        """Generate post title from flight data with full city names"""
        origin = flight.get('origin', '')
        destination = flight.get('destination', '')
        price = flight.get('price', 0)
        currency = flight.get('currency', 'PLN')
        airline = flight.get('airline', 'Unknown')
        
        # Convert IATA codes to city names
        origin_city = self._get_city_name(origin)
        dest_city = self._get_city_name(destination)
        
        return f"{origin_city} → {dest_city} za {price:.0f} {currency} | {airline}"
    
    def _generate_content(self, flight: Dict) -> str:
        """Generate post content from flight data"""
        airline = flight.get('airline', 'Unknown')
        origin = flight.get('origin', '')
        destination = flight.get('destination', '')
        departure_date = flight.get('departure_date', 'N/A')
        departure_time = flight.get('departure_time', '')
        price = flight.get('price', 0)
        currency = flight.get('currency', 'PLN')
        booking_url = flight.get('booking_url', '#')
        stops = flight.get('stops', 0)
        
        stops_text = "Bezpośredni lot" if stops == 0 else f"{stops} przesiadka" if stops == 1 else f"{stops} przesiadki"
        
        content = f"""
<!-- wp:heading -->
<h2>Szczegóły lotu</h2>
<!-- /wp:heading -->

<!-- wp:list -->
<ul>
<li><strong>Linia lotnicza:</strong> {airline}</li>
<li><strong>Trasa:</strong> {origin} → {destination}</li>
<li><strong>Data wylotu:</strong> {departure_date} o {departure_time}</li>
<li><strong>Cena:</strong> <strong>{price:.0f} {currency}</strong></li>
<li><strong>Przesiadki:</strong> {stops_text}</li>
</ul>
<!-- /wp:list -->

<!-- wp:buttons -->
<div class="wp-block-buttons">
<div class="wp-block-button">
<a class="wp-block-button__link" href="{booking_url}" target="_blank" rel="noopener">🔗 Sprawdź dostępność i zarezerwuj</a>
</div>
</div>
<!-- /wp:buttons -->

<!-- wp:paragraph -->
<p><em>Ceny mogą się zmieniać. Zawsze sprawdzaj aktualną cenę przed rezerwacją.</em></p>
<!-- /wp:paragraph -->

<!-- wp:paragraph -->
<p><small>Ostatnia aktualizacja: {datetime.now().strftime('%Y-%m-%d %H:%M')}</small></p>
<!-- /wp:paragraph -->
"""
        return content.strip()
    
    def test_connection(self) -> bool:
        """
        Test connection to WordPress REST API
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Try to get site info
            response = self.session.get(
                f"{self.site_url}/wp-json",
                timeout=5
            )
            response.raise_for_status()
            
            site_info = response.json()
            site_name = site_info.get('name', 'Unknown')
            print(f"✓ Connected to WordPress: {site_name}")
            print(f"  URL: {self.site_url}")
            
            # Test authentication if credentials provided
            if self.username and self.app_password:
                auth_response = self.session.get(
                    f"{self.api_url}/users/me",
                    auth=(self.username, self.app_password),
                    timeout=5
                )
                
                if auth_response.status_code == 200:
                    user_data = auth_response.json()
                    print(f"✓ Authenticated as: {user_data.get('name', self.username)}")
                    return True
                else:
                    print(f"⚠️  Authentication failed (status {auth_response.status_code})")
                    print("  Make sure WP_USERNAME and WP_APP_PASSWORD are correct")
                    return False
            else:
                print("⚠️  No credentials provided - can't test authentication")
                return True
                
        except requests.exceptions.RequestException as e:
            print(f"❌ Connection failed: {e}")
            print(f"  Make sure WordPress is running at {self.site_url}")
            return False


def main():
    """Test WordPress publisher"""
    publisher = WordPressPublisher()
    
    print("=" * 60)
    print("WordPress Publisher Test")
    print("=" * 60)
    
    # Test connection
    if publisher.test_connection():
        print("\n✅ WordPress connection OK!")
        
        # Example: Create a test post
        test_flight = {
            'airline': 'Ryanair',
            'origin': 'WAW',
            'destination': 'STN',
            'departure_date': '2026-01-15',
            'departure_time': '08:30',
            'price': 99.0,
            'currency': 'PLN',
            'stops': 0,
            'booking_url': 'https://www.google.com/flights'
        }
        
        print("\n🧪 To create a test post, uncomment the code below and add credentials to .env")
        # Uncomment to test:
        # post_id = publisher.create_post(test_flight, status='draft')
        # if post_id:
        #     print(f"✓ Test post created! Check your WordPress admin: {publisher.site_url}/wp-admin/")
    else:
        print("\n❌ WordPress connection failed")
        print("\nTroubleshooting:")
        print("1. Make sure LocalWP is running")
        print("2. Check the site URL is correct: http://flyndooor.local")
        print("3. Add credentials to .env:")
        print("   WP_SITE_URL=http://flyndooor.local")
        print("   WP_USERNAME=your_username")
        print("   WP_APP_PASSWORD=your_app_password")


if __name__ == '__main__':
    main()
