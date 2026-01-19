# Jak Włączyć REST API dla Custom Post Type "okazje"

## Krok 1: Znajdź kod rejestracji CPT

Twój CPT "okazje" jest prawdopodobnie zarejestrowany w jednym z tych miejsc:
- `functions.php` (w temacie)
- Plugin (np. Custom Post Type UI)
- `inc/post-types.php` lub podobny plik

## Krok 2: Dodaj 'show_in_rest'

Znajdź kod podobny do tego:

```php
register_post_type('okazje', array(
    'label' => 'Okazje',
    'public' => true,
    // ... inne parametry
));
```

**Dodaj te dwie linijki:**

```php
register_post_type('okazje', array(
    'label' => 'Okazje',
    'public' => true,
    'show_in_rest' => true,           // ← DODAJ TO
    'rest_base' => 'okazje',          // ← I TO
    // ... reszta parametrów
));
```

## Krok 3: Zapisz i odśwież

1. Zapisz plik
2. W WordPress admin, idź do **Settings → Permalinks**
3. Kliknij **Save Changes** (żeby odświeżyć REST routes)

## Krok 4: Przetestuj

Otwórz w przeglądarce:
```
http://flyndooor.local/wp-json/wp/v2/okazje
```

Jeśli widzisz `[]` (pusta tablica) - **DZIAŁA!** ✓  
Jeśli widzisz błąd 404 - endpoint jeszcze nie działa.

## Przykład Pełnego Kodu

Jeśli nie znalazłeś kodu rejestracji, dodaj to do `functions.php`:

```php
function enable_rest_for_okazje() {
    // If using a plugin like CPT UI, this might override it
    // Otherwise, add full registration here
    
    $args = array(
        'label' => 'Okazje',
        'public' => true,
        'show_in_rest' => true,
        'rest_base' => 'okazje',
        'supports' => array('title', 'editor', 'thumbnail'),
        'has_archive' => true,
        'menu_icon' => 'dashicons-tickets-alt',
    );
    
    register_post_type('okazje', $args);
}
add_action('init', 'enable_rest_for_okazje');
```

## Troubleshooting

**Problem:** Używam CPT UI plugin  
**Rozwiązanie:** Edytuj CPT w Settings → Custom Post Types → Edit "okazje"
- Ustaw "Show in REST API" na TRUE
- Ustaw "REST API base slug" na "okazje"

**Problem:** Nadal 404 po zapisaniu  
**Rozwiązanie:** 
1. Settings → Permalinks → Save Changes
2. Wyczyść cache jeśli używasz cachingu

---

## Test Po Włączeniu

Po włączeniu REST API, uruchom test:

```bash
python3 << 'EOF'
from wordpress.publisher import WordPressPublisher
from scraper.serpapi_flights import SerpAPIFlightScraper
from datetime import datetime, timedelta

scraper = SerpAPIFlightScraper()
tomorrow = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')

raw = scraper.search_flights(origin='WAW', destination='LHR', date_out=tomorrow, adults=1)
flights = scraper.parse_flights(raw)

if flights:
    cheapest = min(flights, key=lambda x: x.get('price', float('inf')))
    cheapest['booking_url'] = scraper.generate_booking_url(cheapest)
    
    publisher = WordPressPublisher()
    post_id = publisher.create_post(flight=cheapest, status='draft')
    
    if post_id:
        print(f"\n✅ Post utworzony w CPT 'okazje'!")
        print(f"Link: http://flyndooor.local/wp-admin/edit.php?post_type=okazje")
EOF
```

Jeśli wszystko działa, zobaczysz nowy post w **Okazje** sekcji WordPress! 🎉
