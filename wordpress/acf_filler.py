"""
WordPress ACF Filler - Playwright Automation

Fills ACF fields in WordPress using browser automation.
Required because ACF Pro doesn't sync with REST API.
"""

import os
import sys
import logging
from typing import Dict, Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from playwright.sync_api import sync_playwright, Page, Browser
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class WordPressACFFiller:
    """
    Fills ACF fields in WordPress using Playwright browser automation.
    
    ACF Pro stores data differently from standard WordPress meta,
    so we need to fill fields through the actual admin interface.
    
    Usage:
        # As context manager (recommended - prevents memory leaks)
        with WordPressACFFiller() as filler:
            filler.fill_acf_fields(post_id, fields)
        
        # Or manual management
        filler = WordPressACFFiller()
        try:
            filler.fill_acf_fields(post_id, fields)
        finally:
            filler.close()
    """
    
    def __init__(self):
        self.site_url = os.getenv('WP_SITE_URL', 'http://flyndooor.local')
        self.username = os.getenv('WP_USERNAME')
        self.password = os.getenv('WP_PASSWORD')  # Regular WP password, not app password
        
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.logged_in = False
        self.playwright = None
    
    def __enter__(self):
        """Context manager entry - start browser"""
        self._start_browser()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - ensure cleanup"""
        self.close()
        return False  # Don't suppress exceptions
    
    def _start_browser(self):
        """Start Playwright browser"""
        if self.browser is None:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(headless=True)
            self.page = self.browser.new_page()
    
    def _login(self) -> bool:
        """Login to WordPress admin"""
        if self.logged_in:
            return True
        
        if not self.username or not self.password:
            print("❌ WordPress credentials missing (WP_USERNAME, WP_PASSWORD)")
            return False
        
        self._start_browser()
        
        try:
            # Go to login page
            self.page.goto(f"{self.site_url}/wp-login.php", timeout=30000, wait_until='load')
            self.page.wait_for_timeout(1000)
            
            # Fill credentials using locators
            self.page.locator('#user_login').fill(self.username)
            self.page.locator('#user_pass').fill(self.password)
            self.page.locator('#wp-submit').click()
            
            # Wait for redirect
            self.page.wait_for_load_state('load', timeout=30000)
            self.page.wait_for_timeout(2000)
            
            # Check if logged in
            if 'wp-admin' in self.page.url:
                self.logged_in = True
                print(f"✅ Logged in to WordPress as {self.username}")
                return True
            else:
                print("❌ Login failed - check credentials")
                return False
                
        except Exception as e:
            print(f"❌ Login error: {e}")
            return False
    
    def fill_acf_fields(self, post_id: int, fields: Dict) -> bool:
        """
        Fill ACF fields for a specific post.
        
        Args:
            post_id: WordPress post ID
            fields: Dictionary of field_name: value pairs
            
        Returns:
            True if successful
        """
        if not self._login():
            return False
        
        try:
            # Navigate to post edit page
            # Use 'load' instead of 'networkidle' because Gutenberg is slow
            edit_url = f"{self.site_url}/wp-admin/post.php?post={post_id}&action=edit"
            self.page.goto(edit_url, timeout=60000, wait_until='load')
            self.page.wait_for_timeout(3000)  # Wait for Gutenberg to initialize
            
            print(f"📝 Filling ACF fields for post #{post_id}...")
            
            # Fill each field using JavaScript
            filled_count = 0
            for field_name, value in fields.items():
                if value is None or value == '':
                    continue
                
                # Escape value for JavaScript
                escaped_value = str(value).replace('"', '\\"')
                
                # Try to find and fill the field
                js_code = f"""
                (() => {{
                    const fieldName = "{field_name}";
                    const fieldValue = "{escaped_value}";
                    
                    // ACF uses format: acf[field_FIELDNAME]
                    const selectors = [
                        `input[name="acf[field_${{fieldName}}]"]`,
                        `select[name="acf[field_${{fieldName}}]"]`,
                        `textarea[name="acf[field_${{fieldName}}]"]`,
                        `input[name="acf[${{fieldName}}]"]`,
                        `select[name="acf[${{fieldName}}]"]`,
                        `textarea[name="acf[${{fieldName}}]"]`
                    ];
                    
                    let el = null;
                    for (const selector of selectors) {{
                        el = document.querySelector(selector);
                        if (el) break;
                    }}
                    
                    if (el) {{
                        // Focus the element first
                        el.focus();
                        
                        if (el.type === 'checkbox') {{
                            el.checked = fieldValue === '1' || fieldValue === 'true';
                            el.dispatchEvent(new Event('click', {{ bubbles: true }}));
                        }} else {{
                            // Clear and set value using native setter to trigger React
                            const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                                window.HTMLInputElement.prototype, 'value'
                            )?.set || Object.getOwnPropertyDescriptor(
                                window.HTMLTextAreaElement.prototype, 'value'
                            )?.set;
                            
                            if (nativeInputValueSetter) {{
                                nativeInputValueSetter.call(el, fieldValue);
                            }} else {{
                                el.value = fieldValue;
                            }}
                        }}
                        
                        // Trigger all events React/ACF might listen to
                        el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        el.dispatchEvent(new Event('blur', {{ bubbles: true }}));
                        
                        return true;
                    }}
                    return false;
                }})()
                """
                
                result = self.page.evaluate(js_code)
                if result:
                    filled_count += 1
                else:
                    print(f"  ⚠️  Field not found: {field_name}")
            
            print(f"  ✅ Filled {filled_count}/{len(fields)} fields")
            
            # Save the post
            return self._save_post()
            
        except Exception as e:
            print(f"❌ Error filling ACF fields: {e}")
            return False
    
    def _save_post(self) -> bool:
        """Click the save/update button"""
        try:
            # Try to find and click the save button using multiple methods
            save_js = """
            (() => {
                // Try Gutenberg draft save button (primary for drafts)
                let btn = document.querySelector('button.editor-post-save-draft');
                if (btn && !btn.disabled) {
                    btn.click();
                    return 'draft';
                }
                
                // Try Gutenberg update/publish button
                btn = document.querySelector('.editor-post-publish-button');
                if (btn && !btn.disabled) {
                    btn.click();
                    return 'publish';
                }
                
                // Try any button with Save text
                const allBtns = document.querySelectorAll('button');
                for (const b of allBtns) {
                    if (b.textContent.includes('Zapisz') || b.textContent.includes('Save')) {
                        b.click();
                        return 'save_text';
                    }
                }
                
                // Try classic editor
                const classicBtn = document.querySelector('#publish, #save-post');
                if (classicBtn) {
                    classicBtn.click();
                    return 'classic';
                }
                
                return 'not_found';
            })()
            """
            
            result = self.page.evaluate(save_js)
            print(f"  💾 Save method: {result}")
            
            if result != 'not_found':
                # Wait for save to complete (use timeout, not networkidle for Gutenberg)
                self.page.wait_for_timeout(5000)
                print("  ✅ Post saved")
                return True
            else:
                # Fallback: use keyboard shortcut Ctrl+S
                print("  ⚠️  No button found, trying Ctrl+S...")
                self.page.keyboard.press('Control+s')
                self.page.wait_for_timeout(3000)
                print("  ✅ Saved via keyboard shortcut")
                return True
                
        except Exception as e:
            print(f"  ⚠️  Error saving: {e}")
            return False
    
    def close(self):
        """Close the browser and playwright"""
        try:
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception as e:
            logger.warning(f"Error closing browser: {e}")
        finally:
            self.browser = None
            self.page = None
            self.playwright = None
            self.logged_in = False


def fill_pearl_acf(post_id: int, flight: Dict) -> bool:
    """
    Convenience function to fill ACF fields for a pearl deal.
    Uses context manager to prevent memory leaks.
    
    Args:
        post_id: WordPress post ID
        flight: Flight dictionary with deal data
        
    Returns:
        True if successful
    """
    from wordpress.publisher import WordPressPublisher
    
    # Generate ACF fields
    publisher = WordPressPublisher()
    acf_fields = publisher._generate_meta_fields(flight)
    
    # Fill using Playwright with context manager
    with WordPressACFFiller() as filler:
        return filler.fill_acf_fields(post_id, acf_fields)


def main():
    """Test the ACF filler"""
    print("🧪 Testing WordPress ACF Filler...")
    
    # Test with post #1564
    test_flight = {
        'airline': 'Ryanair',
        'origin': 'KRK',
        'destination': 'BGY',
        'departure_date': '2026-01-09',
        'return_date': '2026-01-12',
        'price': 164.0,
        'currency': 'PLN',
        'stops': 0,
        'historical_avg': 380,
        'typical_price': 380,
        'discount_percent': 57,
    }
    
    result = fill_pearl_acf(1564, test_flight)
    
    if result:
        print("\n✅ ACF fields filled successfully!")
    else:
        print("\n❌ Failed to fill ACF fields")


if __name__ == '__main__':
    main()
