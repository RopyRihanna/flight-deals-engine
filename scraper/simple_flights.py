import asyncio
import re
from typing import List, Optional, Dict
from dataclasses import dataclass
from playwright.async_api import async_playwright

@dataclass
class SimpleFlight:
    airline: str
    price: int
    currency: str
    duration: str
    stops: int
    raw: str

async def scrape_google_search(origin: str, destination: str, date: str) -> List[SimpleFlight]:
    """
    Scrapes Google Search results for flights.
    Query: "flights from {origin} to {destination} {date}"
    """
    flights = []
    
    async with async_playwright() as p:
        # Use stealth args
        browser = await p.chromium.launch(
            headless=True, # Try headless first, if blocked we might need False
            args=['--disable-blink-features=AutomationControlled']
        )
        context = await browser.new_context(
            locale='en-US',
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        page = await context.new_page()
        
        # Anti-detect
        await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => false})")
        
        # Build query
        query = f"flights from {origin} to {destination} {date}"
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}&hl=en&gl=us"
        
        print(f"Loading: {url}")
        await page.goto(url, wait_until='domcontentloaded')
        
        # Consent
        try:
            btn = page.locator('button:has-text("Accept all"), button:has-text("I agree")').first
            if await btn.is_visible(timeout=3000):
                await btn.click()
                await page.wait_for_timeout(2000)
        except:
            pass
            
        await page.wait_for_timeout(4000)
        
        # TEXT EXTRACTION STRATEGY
        # We look for blocks of text that look like flight cards
        
        # 1. Get all text from body
        text_content = await page.text_content('body')
        
        # 2. Heuristic Regex
        # Looking for patterns like: "Ryanair\n2 hr 30 min\nNonstop\n$123"
        # Or side-by-side in text: "Ryanair 100 PLN"
        
        # Common airlines regex
        airline_pattern = r"(Ryanair|Wizz|LOT|Lufthansa|British Airways|EasyJet|KLM|Air France|Swiss|Norwegian|SAS)"
        
        # Find all airlines
        # We iterate through the text looking for airline names, then check context
        # This is a bit naive but robust against DOM changes
        
        # Better: Javascript extraction of visual blocks
        flights_found = await page.evaluate("""
            () => {
                const results = [];
                const AIRLINES = ['Ryanair', 'Wizz', 'LOT', 'Lufthansa', 'British Airways', 'EasyJet', 'KLM', 'Air France', 'Swiss', 'Norwegian', 'SAS'];
                
                // Helper to clean price
                const getPrice = (str) => {
                    const match = str.match(/(\\d+[\\s,]?\\d*)\\s*(PLN|USD|EUR|zł)/i) || str.match(/(PLN|USD|EUR|zł)\\s*(\\d+[\\s,]?\\d*)/i);
                    if (!match) return null;
                    const val = match[1].match(/\\d/) ? match[1] : match[2];
                    const curr = match[1].match(/\\d/) ? match[2] : match[1];
                    return {val: parseInt(val.replace(/\\s|,/g, '')), curr: curr};
                };

                // Scan all elements that might be cards
                // We look for elements containing an airline name AND a price
                const elements = document.querySelectorAll('div, span, li, tr');
                
                elements.forEach(el => {
                    // Filter for appropriate length (not too long, not too short)
                    if (el.innerText.length < 20 || el.innerText.length > 300) return;
                    if (el.children.length > 5) return; // Too generic container
                    
                    const text = el.innerText;
                    
                    // Check Airline
                    let airline = null;
                    for (const a of AIRLINES) {
                        if (text.includes(a)) {
                            airline = a;
                            break;
                        }
                    }
                    if (!airline) return;
                    
                    // Check Price
                    const priceObj = getPrice(text);
                    if (!priceObj) return;
                    
                    // Check Duration (optional but good confirmation)
                    const hasDuration = /\\d+\\s*hr/.test(text);
                    if (!hasDuration && !text.includes('min')) return;

                    // Dedupe logic handled later
                    results.push({
                        airline: airline,
                        price: priceObj.val,
                        currency: priceObj.curr,
                        raw: text,
                        duration: (text.match(/\\d+\\s*hr\\s*(\\d+\\s*min)?/i) || [''])[0],
                        stops: text.toLowerCase().includes('nonstop') ? 0 : 1
                    });
                });
                
                return results;
            }
        """)
        
        # Deduplicate results (keep lowest price for each airline)
        import math
        seen = {}
        for f in flights_found:
            # Create a simple hash based on airline and approximate price
            k = f['airline']
            if k not in seen or f['price'] < seen[k]['price']:
                seen[k] = f

        for k, f in seen.items():
            flights.append(SimpleFlight(
                airline=f['airline'],
                price=f['price'],
                currency=f['currency'],
                duration=f['duration'],
                stops=f['stops'],
                raw=f['raw'].replace('\n', ' | ')
            ))
            
        await browser.close()
        
    return flights

if __name__ == "__main__":
    results = asyncio.run(scrape_google_search("Warsaw", "London", "February 15 2025"))
    print(f"Found {len(results)} flights:")
    for f in results:
        print(f"{f.airline}: {f.price} {f.currency} ({f.duration})")
