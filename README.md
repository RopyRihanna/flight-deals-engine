# Flight Deals AI Publisher 🚀

Automated flight deal publishing system with **Smart AI Scoring (Hybrid Engine)**.
Everything you need to run a "Flight Deals" website on autopilot.

## 🌟 Key Features

- **Multi-Source Scraping**:
  - `Ryanair Scraper`: Direct API scanning for low-cost gems.
  - `Google Flights`: Verifies deals for major airlines.
  - `Fly4free`: Scrapes community forums for user-found deals.
  - `Perplexity AI`: Web search for broader context.

- **Smart Deal Processor (Hybrid Engine)**:
  - **Tiered Pricing**: World divided into economic zones (Low-Cost Europe, Holiday Zone, Long Haul).
  - **Fast Pass**: Ultra-low prices (e.g. Italy < 150 PLN) accepted automatically (**HOT**).
  - **Hard Ceiling**: Expensive flights rejected automatically (**COLD**).
  - **Grey Zone AI**: Prices in the middle are analyzed by **Perplexity AI** ("Is 500 PLN to Barcelona good in Jan?").

- **WordPress Integration**:
  - Auto-publishes to WordPress via REST API.
  - Fills **ACF Fields** (Advanced Custom Fields): Prices, Dates, Airlines, Booking URLs.
  - Handles duplicate prevention.

## 🏗 Architecture

```
├── run_publish_deals.py    # MAIN PIPELINE (Scrape -> Score -> Publish)
├── deal_scoring/
│   └── smart_processor.py  # The "Brain" (Tier System + Logic)
├── scraper/
│   ├── ryanair_scraper.py
│   ├── fly4free.py
│   └── perplexity_scraper.py
├── wordpress/
│   └── publisher.py        # WP REST API Client
├── brain/
│   └── perplexity.py       # AI Analysis Client
└── data/
    └── airports.py         # Airport/Country Database
```

## 🚀 Usage

### 1. Setup
```bash
pip install -r requirements.txt
cp .env.example .env
# Fill in WP_URL, WP_APP_PASSWORD, PERPLEXITY_API_KEY
```

### 2. Dry Run (Preview Logic)
```bash
python run_publish_deals.py --limit 5 --dry-run
```
*Output: Scans sources, applies Smart Scoring (shows HOT/WARM icons), previews deals.*

### 3. Publish to Live Site
```bash
python run_publish_deals.py --publish --limit 10
```

## 🧠 Smart Scoring Logic (Tiers)

| Tier | Region | HOT (Floor) | AI Zone | COLD (Ceiling) |
|---|---|---|---|---|
| **1** | Tania Europa (IT, UK, DE...) | < 150 PLN | 151-400 | > 400 |
| **2** | Wakacje (ES, GR, PT...) | < 350 PLN | 351-800 | > 800 |
| **3** | Long Haul (USA, TH, UAE...) | < 1800 PLN | 1801-2800 | > 2800 |
| **4** | Fallback | - | All Check | - |

## 🛠 Tech Stack
- **Python 3.10+**
- **Playwright** (Google Flights scraping)
- **Perplexity API** (Model: `llama-3.1-sonar-small-128k-online`)
- **WordPress REST API** + ACF
