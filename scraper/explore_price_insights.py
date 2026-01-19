"""
Explore Google Flights Price Insights
Find selectors and extract typical/low/high price data
"""

import asyncio
from playwright.async_api import async_playwright
from fast_flights import FlightData, TFSData, Passengers


async def find_price_insights():
    # Build URL for KRK -> BCN
    flight_data = [
        FlightData(date='2026-03-15', from_airport='KRK', to_airport='BCN'),
        FlightData(date='2026-03-22', from_airport='BCN', to_airport='KRK')
    ]
    tfs = TFSData.from_interface(
        flight_data=flight_data, 
        trip='round-trip', 
        passengers=Passengers(adults=1), 
        seat='economy'
    )
    url = f'https://www.google.com/travel/flights?tfs={tfs.as_b64().decode()}&hl=en&curr=PLN&tfu=EgQIABABIgA'
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()
        await page.add_init_script('Object.defineProperty(navigator, "webdriver", {get: () => undefined})')
        
        await page.goto(url, wait_until='networkidle', timeout=60000)
        
        # Consent
        try:
            btn = page.locator('button:has-text("Accept all")').first
            if await btn.is_visible(timeout=3000):
                await btn.click()
                await page.wait_for_timeout(2000)
        except:
            pass
        
        await page.wait_for_timeout(8000)
        
        # Screenshot
        await page.screenshot(path='price_insights_debug.png', full_page=True)
        print('Screenshot saved: price_insights_debug.png')
        
        # Try to extract price insights via JS
        insights = await page.evaluate("""
            () => {
                const result = {};
                const body = document.body.innerText;
                
                // Look for price level text
                if (body.includes('Prices are currently low')) {
                    result.price_level = 'low';
                } else if (body.includes('Prices are currently high')) {
                    result.price_level = 'high';
                } else if (body.includes('Prices are typical') || body.includes('Prices are currently typical')) {
                    result.price_level = 'typical';
                }
                
                // Look for typical range - format: zł450 – zł650 or PLN 450 - 650
                const rangeMatch = body.match(/(?:zł|PLN\\s*)(\\d{2,5})\\s*[–\\-]\\s*(?:zł|PLN\\s*)?(\\d{2,5})/i);
                if (rangeMatch) {
                    result.typical_low = parseInt(rangeMatch[1]);
                    result.typical_high = parseInt(rangeMatch[2]);
                }
                
                // Look for specific text patterns
                const patterns = [
                    /Prices are currently (\\w+)/i,
                    /Usually costs between.{0,20}(\\d+).{0,10}(\\d+)/i,
                    /Typical price.{0,20}(\\d+)/i,
                    /The cheapest.{0,30}(\\d+)/i,
                    /from\\s+(?:zł|PLN)\\s*(\\d+)/i
                ];
                
                patterns.forEach((pattern, i) => {
                    const match = body.match(pattern);
                    if (match) {
                        result['pattern_' + i] = match[0].substring(0, 100);
                    }
                });
                
                // Get lowest visible price
                const priceMatches = body.match(/(?:zł|PLN)\\s*(\\d{2,5})/gi) || [];
                if (priceMatches.length > 0) {
                    const prices = priceMatches.map(p => parseInt(p.replace(/[^\\d]/g, ''))).filter(p => p > 50 && p < 50000);
                    if (prices.length > 0) {
                        result.lowest_visible = Math.min(...prices);
                        result.price_count = prices.length;
                    }
                }
                
                return result;
            }
        """)
        
        print()
        print('=' * 50)
        print('EXTRACTED PRICE INSIGHTS')
        print('=' * 50)
        for key, value in insights.items():
            print(f'  {key}: {value}')
        
        await browser.close()
        return insights


if __name__ == '__main__':
    asyncio.run(find_price_insights())
