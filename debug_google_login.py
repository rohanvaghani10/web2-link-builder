#!/usr/bin/env python3
"""Direct Playwright browser automation for Google/Blogger."""

import asyncio
from playwright.async_api import async_playwright

EMAIL = "ziratest208@gmail.com"
PASSWORD = "Nextbase@123"

async def debug_login():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=['--no-sandbox', '--disable-setuid-sandbox']
        )
        context = await browser.new_context(
            viewport={'width': 1280, 'height': 800}
        )
        page = await context.new_page()
        
        try:
            print("1. Navigating to Google sign-in...")
            await page.goto('https://accounts.google.com/signin', timeout=60000)
            await page.wait_for_load_state('networkidle')
            await page.screenshot(path='/tmp/debug_01_start.png')
            
            print("2. Looking for email field...")
            # Wait for and fill email
            email_selectors = [
                'input[type="email"]',
                'input[name="identifier"]',
                'input[inputmode="email"]',
                'input[autocomplete="username"]'
            ]
            
            email_field = None
            for selector in email_selectors:
                try:
                    email_field = await page.wait_for_selector(selector, timeout=5000)
                    if email_field:
                        print(f"   Found email field: {selector}")
                        break
                except:
                    continue
            
            if not email_field:
                print("   ERROR: Could not find email field!")
                await page.screenshot(path='/tmp/debug_error_email.png')
                return
            
            await email_field.fill(EMAIL)
            print(f"   Filled email: {EMAIL}")
            await page.wait_for_timeout(1000)
            
            print("3. Clicking Next button...")
            next_selectors = [
                '#identifierNext',
                'button:has-text("Next")',
                'button[type="button"]'
            ]
            
            for selector in next_selectors:
                try:
                    btn = await page.query_selector(selector)
                    if btn:
                        await btn.click()
                        print(f"   Clicked: {selector}")
                        break
                except Exception as e:
                    print(f"   Failed {selector}: {e}")
                    continue
            
            print("4. Waiting for navigation/transition...")
            await page.wait_for_timeout(5000)
            await page.screenshot(path='/tmp/debug_02_after_click.png')
            
            current_url = page.url
            print(f"   Current URL: {current_url}")
            
            # Check if there's any error message
            error_selectors = [
                '[data-error-type]',
                '.Ekjuhf',
                '.o6cuMc',
                'text=Couldn\'t find'
            ]
            
            for selector in error_selectors:
                try:
                    error_el = await page.wait_for_selector(selector, timeout=2000)
                    if error_el:
                        error_text = await error_el.text_content()
                        print(f"   ERROR MESSAGE: {error_text}")
                except:
                    pass
            
            print("5. Looking for password field...")
            password_selectors = [
                'input[type="password"]',
                'input[name="password"]',
                'input[autocomplete="current-password"]',
                'input[jsname="YPqjbf"]'
            ]
            
            password_field = None
            for selector in password_selectors:
                try:
                    password_field = await page.wait_for_selector(selector, timeout=5000)
                    if password_field:
                        print(f"   Found password field: {selector}")
                        break
                except:
                    continue
            
            if not password_field:
                print("   ERROR: Could not find password field!")
                print("   Checking all input fields on page...")
                
                inputs = await page.query_selector_all('input')
                print(f"   Total inputs found: {len(inputs)}")
                
                for i, inp in enumerate(inputs):
                    input_type = await inp.get_attribute('type') or 'unknown'
                    input_name = await inp.get_attribute('name') or 'unknown'
                    print(f"   Input {i}: type={input_type}, name={input_name}")
                
                await page.screenshot(path='/tmp/debug_error_password.png')
                return
            
            print("6. Entering password...")
            await password_field.fill(PASSWORD)
            await page.wait_for_timeout(1000)
            
            print("7. Clicking password Next...")
            pw_next_selectors = [
                '#passwordNext',
                'button:has-text("Next")'
            ]
            
            for selector in pw_next_selectors:
                try:
                    btn = await page.query_selector(selector)
                    if btn:
                        await btn.click()
                        print(f"   Clicked: {selector}")
                        break
                except Exception as e:
                    print(f"   Failed {selector}: {e}")
                    continue
            
            print("8. Waiting for login result...")
            await page.wait_for_timeout(5000)
            await page.screenshot(path='/tmp/debug_03_after_login.png')
            
            current_url = page.url
            print(f"   Current URL: {current_url}")
            
            # Check if logged in
            if 'myaccount.google.com' in current_url:
                print("✅ Successfully logged into Google!")
            elif 'accounts.google.com' in current_url:
                print("⚠️ Still on accounts page - may need verification")
                # Check for 2FA
                if await page.query_selector('input[type="tel"]') or 'challenge' in current_url:
                    print("   2FA/Phone verification required!")
            else:
                print(f"   Unknown state - URL: {current_url}")
            
            print("\n9. Navigating to Blogger...")
            await page.goto('https://www.blogger.com/blog/posts/', timeout=60000)
            await page.wait_for_load_state('networkidle')
            await page.wait_for_timeout(5000)
            await page.screenshot(path='/tmp/debug_04_blogger.png')
            
            page_title = await page.title()
            print(f"   Page title: {page_title}")
            print(f"   URL: {page.url}")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
            await page.screenshot(path='/tmp/debug_error.png')
            
        finally:
            print("\nScreenshots saved to /tmp/debug_*.png")
            await browser.close()

if __name__ == "__main__":
    asyncio.run(debug_login())
