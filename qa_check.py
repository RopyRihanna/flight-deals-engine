import requests
import os
import sys
# Add parent directory to path to import data.airports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from data.airports import get_city_name
from dotenv import load_dotenv

load_dotenv()

WP_URL = os.getenv('WP_SITE_URL', 'http://flyndooor.local')
WP_USER = os.getenv('WP_USERNAME', 'flyndoor')
WP_PASS = os.getenv('WP_APP_PASSWORD')

def analyze_posts():
    print("Fetching posts...")
    try:
        response = requests.get(
            f'{WP_URL}/wp-json/wp/v2/okazje',
            params={'per_page': 10, 'status': 'publish'},
            auth=(WP_USER, WP_PASS),
            timeout=10
        )
        response.raise_for_status()
    except Exception as e:
        print(f"Error fetching posts: {e}")
        return

    posts = response.json()
    
    print("\n| ID Próbki | Status | Źródło Błędu (jeśli występuje) | Sugestia Poprawki |")
    print("|-----------|--------|--------------------------------|-------------------|")

    for post in posts:
        post_id = post['id']
        title = post['title']['rendered']
        
        # Determine where data lives (acf directly or in meta)
        # The REST API might return 'acf' as a top-level key if the plugin is active
        # Or 'meta' if standard.
        
        data_source = {}
        if 'acf' in post and isinstance(post['acf'], dict) and post['acf']:
             data_source = post['acf']
        elif 'meta' in post:
             data_source = post['meta']
        
        # Normalize keys if necessary (ACF keys might be 'miasto_wylotu', meta might be same)
        
        origin_city = data_source.get('miasto_wylotu')
        dest_city = data_source.get('miasto_przylotu')
        origin_code = data_source.get('lotnisko_wylotu')
        dest_code = data_source.get('lotnisko_przylotu')
        price = data_source.get('cena')
        currency = data_source.get('waluta')
        
        status = "OK"
        error_source = ""
        suggestion = ""
        
        # Rule 1: Completeness
        if not origin_city or not dest_city or not price:
            status = "CRITICAL ERROR"
            error_source = "Brak danych ACF (Puste pola)"
            suggestion = "Sprawdź działanie wtyczki REST ACF / update_post_meta"
        
        # Rule 2: Mapping Consistency (only if data exists)
        if status == "OK" and origin_code:
            expected_origin = get_city_name(origin_code)
            # Allow loose matching or containment
            if expected_origin.lower() not in origin_city.lower() and origin_city.lower() not in expected_origin.lower():
                status = "ERROR"
                error_source = f"Niezgodność mapowania: {origin_code} -> {origin_city} (Oczekiwano: {expected_origin})"
                suggestion = "Zaktualizuj mapowanie w data/airports.py lub scraperze"

        if status == "OK" and dest_code:
            expected_dest = get_city_name(dest_code)
            if expected_dest.lower() not in dest_city.lower() and dest_city.lower() not in expected_dest.lower():
                status = "ERROR"
                error_source = f"Niezgodność mapowania: {dest_code} -> {dest_city} (Oczekiwano: {expected_dest})"
                suggestion = "Zweryfikuj kod IATA we wsadzie"

        # Rule 3: Title Consistency
        if status == "OK":
            # Title usually format: "Origin → Destination za Price PLN..."
            # Simple check if cities are in title
            if origin_city and origin_city not in title:
                 # It might be in title, but variations (Kraków vs Krakow). Skip strict check for now or loosely check.
                 pass

        print(f"| #{post_id} ({title[:30]}...) | {status} | {error_source} | {suggestion} |")

if __name__ == "__main__":
    analyze_posts()
