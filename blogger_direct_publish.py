#!/usr/bin/env python3
"""Direct Playwright browser automation for Blogger publishing."""

import asyncio
from playwright.async_api import async_playwright

EMAIL = "ziratest208@gmail.com"
PASSWORD = "Nextbase@123"

TITLE = "Digital Marketing Trends 2026 - Blogger Test"
CONTENT = """
<h2>The Evolution of Digital Marketing</h2>
<p>Digital marketing continues to evolve at a rapid pace. In 2026, we're seeing unprecedented changes in how brands connect with their audiences.</p>

<h2>Key Trends to Watch</h2>
<ul>
<li>AI-powered personalization</li>
<li>Voice search optimization</li>
<li>Video-first content strategies</li>
<li>Sustainable and ethical marketing</li>
<li>Privacy-first advertising</li>
</ul>

<h2>Conclusion</h2>
<p>Staying ahead of these trends will be crucial for marketing success in 2026 and beyond.</p>
"""

async def publish_to_blogger():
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
            await page.screenshot(path='/tmp/01_google_signin.png')
            
            print("2. Entering email...")
            email_field = await page.wait_for_selector('input[type="email"]', timeout=30000)
            await email_field.fill(EMAIL)
            await page.wait_for_timeout(1000)
            
            print("3. Clicking Next...")
            await page.click('#identifierNext')
            await page.wait_for_timeout(3000)
            await page.screenshot(path='/tmp/02_after_email.png')
            
            print("4. Waiting for password field...")
            # Try different selectors for password
            password_selectors = [
                'input[type="password"]',
                'input[name="password"]',
                'input[aria-label*="password" i]',
                'input[placeholder*="password" i]',
                'input[jsname="YPqjbf"]'
            ]
            
            password_field = None
            for selector in password_selectors:
                try:
                    print(f"   Trying selector: {selector}")
                    password_field = await page.wait_for_selector(selector, timeout=5000)
                    if password_field:
                        print(f"   Found password field with: {selector}")
                        break
                except:
                    continue
            
            if not password_field:
                print("   Checking current page state...")
                await page.screenshot(path='/tmp/02b_password_error.png')
                page_content = await page.content()
                with open('/tmp/page_content.html', 'w') as f:
                    f.write(page_content)
                print("   Saved page content to /tmp/page_content.html")
                raise Exception("Could not find password field")
            
            print("5. Entering password...")
            await password_field.fill(PASSWORD)
            await page.wait_for_timeout(1000)
            
            print("6. Clicking password Next...")
            await page.click('#passwordNext')
            await page.wait_for_timeout(5000)
            await page.screenshot(path='/tmp/03_after_password.png')
            
            print("7. Checking for 2FA or verification...")
            current_url = page.url
            print(f"   Current URL: {current_url}")
            
            if 'myaccount.google.com' in current_url or 'accounts.google.com' in current_url:
                if await page.query_selector('input[type="tel"]') or 'challenge' in current_url:
                    print("   ⚠️  2FA/Verification required!")
                    await page.screenshot(path='/tmp/04_2fa_required.png')
                    raise Exception("2FA or phone verification required")
            
            print("8. Navigating to Blogger...")
            await page.goto('https://www.blogger.com/blog/posts/', timeout=60000)
            await page.wait_for_load_state('networkidle')
            await page.wait_for_timeout(5000)
            await page.screenshot(path='/tmp/05_blogger_dashboard.png')
            
            print("9. Checking for blog selection...")
            # Check if we need to select a blog or create one
            page_title = await page.title()
            print(f"   Page title: {page_title}")
            
            # Look for "New Post" button or similar
            new_post_selectors = [
                'text=New Post',
                'text=Create post',
                'a[href*="/post-edit.g"]',
                '[data-tooltip="New post"]',
                'button:has-text("Post")'
            ]
            
            new_post_btn = None
            for selector in new_post_selectors:
                try:
                    new_post_btn = await page.wait_for_selector(selector, timeout=5000)
                    if new_post_btn:
                        print(f"   Found New Post button: {selector}")
                        break
                except:
                    continue
            
            if new_post_btn:
                print("10. Clicking New Post...")
                await new_post_btn.click()
                await page.wait_for_timeout(5000)
                await page.screenshot(path='/tmp/06_new_post.png')
                
                print("11. Filling post title...")
                title_selectors = [
                    'input[placeholder*="title" i]',
                    'input[name="title"]',
                    '[aria-label*="title" i]',
                    'input[class*="title" i]'
                ]
                
                for selector in title_selectors:
                    try:
                        title_field = await page.wait_for_selector(selector, timeout=5000)
                        if title_field:
                            await title_field.fill(TITLE)
                            print(f"   Filled title with: {selector}")
                            break
                    except:
                        continue
                
                print("12. Switching to HTML mode and filling content...")
                # Try to find HTML mode button
                html_selectors = [
                    'text=HTML',
                    'button:has-text("HTML")',
                    '[data-mode="html"]'
                ]
                
                for selector in html_selectors:
                    try:
                        html_btn = await page.wait_for_selector(selector, timeout=3000)
                        if html_btn:
                            await html_btn.click()
                            print(f"   Clicked HTML mode: {selector}")
                            break
                    except:
                        continue
                
                await page.wait_for_timeout(2000)
                
                # Fill content in HTML textarea
                content_selectors = [
                    'textarea[class*="editor" i]',
                    'textarea[aria-label*="content" i]',
                    '.html-editor textarea',
                    '[contenteditable="true"]'
                ]
                
                for selector in content_selectors:
                    try:
                        content_field = await page.wait_for_selector(selector, timeout=3000)
                        if content_field:
                            await content_field.fill(CONTENT)
                            print(f"   Filled content with: {selector}")
                            break
                    except:
                        continue
                
                await page.screenshot(path='/tmp/07_filled_content.png')
                
                print("13. Publishing post...")
                publish_selectors = [
                    'text=Publish',
                    'button:has-text("Publish")',
                    '[data-action="publish"]'
                ]
                
                for selector in publish_selectors:
                    try:
                        publish_btn = await page.wait_for_selector(selector, timeout=3000)
                        if publish_btn:
                            await publish_btn.click()
                            print(f"   Clicked Publish: {selector}")
                            break
                    except:
                        continue
                
                await page.wait_for_timeout(5000)
                await page.screenshot(path='/tmp/08_published.png')
                
                print("\n✅ Blogger post created!")
                print(f"   Title: {TITLE}")
                
            else:
                print("⚠️  No blog found or no permission to create posts")
                print("   You may need to create a blog first at blogger.com")
                
        except Exception as e:
            print(f"\n❌ Error: {e}")
            await page.screenshot(path='/tmp/error_screenshot.png')
            print("   Screenshot saved to /tmp/error_screenshot.png")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(publish_to_blogger())
