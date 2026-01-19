# Jak skonfigurować WordPress Application Password

## Krok 1: Zaloguj się do WordPress Admin
Otwórz: `http://flyndooor.local/wp-admin`

## Krok 2: Przejdź do Użytkownicy → Profil
Lub bezpośrednio: `http://flyndooor.local/wp-admin/profile.php`

## Krok 3: Znajdź sekcję "Application Passwords"
Przewiń w dół do sekcji **Application Passwords** (na końcu strony)

## Krok 4: Utwórz nowe hasło
1. W polu "New Application Password Name" wpisz: **Flight Deals Agent**
2. Kliknij **Add New Application Password**
3. **Skopiuj wygenerowane hasło** (format: `xxxx xxxx xxxx xxxx xxxx xxxx`)

## Krok 5: Dodaj do .env
Otwórz plik `.env` i uzupełnij:

```bash
WP_SITE_URL=http://flyndooor.local
WP_USERNAME=twoja_nazwa_uzytkownika
WP_APP_PASSWORD=skopiowane_haslo_aplikacji
```

**UWAGA:** Hasło aplikacji to NIE jest Twoje normalne hasło do WordPress!

## Krok 6: Przetestuj połączenie
```bash
python3 wordpress/publisher.py
```

Powinieneś zobaczyć:
```
✓ Connected to WordPress: Twoja Strona
✓ Authenticated as: Twoje Imię
```

## Troubleshooting

### Błąd: "Connection failed"
- Sprawdź czy LocalWP jest uruchomiony
- Sprawdź czy adres to dokładnie `http://flyndooor.local` (bez https)

### Błąd: "Authentication failed"
- Sprawdź czy skopiowałeś cale hasło aplikacji (wraz ze spacjami)
- W .env usuń spacje z hasła: `xxxx xxxx` → `xxxxxxxxxxx`

### Application Passwords nie są widoczne
WordPress musi mieć HTTPS lub być na localhost. LocalWP automatycznie obsługuje to.
