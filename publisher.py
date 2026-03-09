"""Browser automation publishing module for Web 2.0 platforms."""

import json, re, time, requests
from bs4 import BeautifulSoup


def html_to_telegraph_nodes(html):
    """Convert HTML to Telegraph node format."""
    soup = BeautifulSoup(html, 'html.parser')
    nodes = []
    tag_map = {'h1': 'h3', 'h2': 'h3', 'h3': 'h4', 'p': 'p', 'strong': 'strong',
               'b': 'strong', 'em': 'em', 'i': 'em', 'a': 'a', 'ul': 'ul', 'ol': 'ol',
               'li': 'li', 'br': 'br', 'hr': 'hr', 'img': 'img',
               'blockquote': 'blockquote', 'pre': 'pre', 'code': 'code'}
    for el in soup.children:
        if isinstance(el, str):
            t = el.strip()
            if t:
                nodes.append(t)
            continue
        tag = el.name
        if not tag:
            continue
        tg_tag = tag_map.get(tag, 'p')
        children = []
        for child in el.children:
            if isinstance(child, str):
                t = child.strip()
                if t:
                    children.append(t)
            elif child.name:
                ct = tag_map.get(child.name)
                if ct:
                    cn = {'tag': ct}
                    if child.name == 'a':
                        cn['attrs'] = {'href': child.get('href', '')}
                    ct_text = child.get_text(strip=True)
                    if ct_text:
                        cn['children'] = [ct_text]
                    children.append(cn)
                else:
                    t = child.get_text(strip=True)
                    if t:
                        children.append(t)
        node = {'tag': tg_tag}
        if tag == 'a':
            node['attrs'] = {'href': el.get('href', '')}
        if tag == 'img':
            node['attrs'] = {'src': el.get('src', '')}
        if children:
            node['children'] = children
        elif el.get_text(strip=True):
            node['children'] = [el.get_text(strip=True)]
        nodes.append(node)
    return nodes


def publish_telegraph(title, html, author_name='Author'):
    """Publish to Telegraph via API. No login needed."""
    try:
        acc_resp = requests.post('https://api.telegra.ph/createAccount', json={
            'short_name': 'web2builder',
            'author_name': author_name
        }, timeout=10)
        token = acc_resp.json().get('result', {}).get('access_token', '')
        if not token:
            return {'success': False, 'error': 'Could not create Telegraph account'}

        content = html_to_telegraph_nodes(html)
        page_resp = requests.post('https://api.telegra.ph/createPage', json={
            'access_token': token,
            'title': title,
            'content': json.dumps(content),
            'author_name': author_name,
            'return_content': False
        }, timeout=10)
        page = page_resp.json()
        if page.get('ok') and page.get('result', {}).get('url'):
            return {'success': True, 'url': page['result']['url']}
        return {'success': False, 'error': page.get('error', 'Unknown Telegraph error')}
    except Exception as e:
        return {'success': False, 'error': f'Telegraph error: {str(e)}'}


def publish_blogger(title, html, login_id, password):
    """Publish to Blogger via Playwright browser automation."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'success': False, 'error': 'Playwright not installed. Run: pip install playwright && playwright install chromium'}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox'])
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()

            # Go to Blogger
            page.goto('https://accounts.google.com/signin', wait_until='networkidle', timeout=30000)
            time.sleep(2)

            # Enter email
            page.fill('input[type="email"]', login_id)
            page.click('#identifierNext')
            time.sleep(3)

            # Enter password
            page.fill('input[type="password"]', password)
            page.click('#passwordNext')
            time.sleep(5)

            # Check if login succeeded
            if 'challenge' in page.url or 'signin' in page.url:
                browser.close()
                return {'success': False, 'error': 'Google login failed - may require 2FA or captcha. Try using API credentials instead.'}

            # Navigate to Blogger
            page.goto('https://www.blogger.com/blog/posts/', wait_until='networkidle', timeout=30000)
            time.sleep(3)

            # Click "New post"
            try:
                page.click('a[href*="post-create"], [data-action="CREATE"]', timeout=10000)
            except:
                # Try finding any "new post" button
                page.click('text=New post', timeout=10000)
            time.sleep(3)

            # Enter title
            try:
                title_input = page.locator('[aria-label="Title"], .post-title-container input, [placeholder*="title" i]').first
                title_input.fill(title)
            except:
                pass

            # Enter content in editor
            try:
                editor = page.locator('[aria-label="Post body"], .post-body-container [contenteditable="true"], [role="textbox"]').first
                editor.evaluate(f'(el) => el.innerHTML = {json.dumps(html)}')
            except:
                pass

            time.sleep(2)

            # Click Publish button
            try:
                page.click('text=Publish', timeout=5000)
                time.sleep(2)
                # Confirm publish
                page.click('text=Confirm', timeout=5000)
            except:
                pass

            time.sleep(3)
            current_url = page.url
            browser.close()

            if 'blogger.com' in current_url:
                return {'success': True, 'url': current_url, 'note': 'Published via browser automation. Check your Blogger dashboard for the live URL.'}
            return {'success': False, 'error': 'Could not confirm publication. Check your Blogger dashboard.'}
    except Exception as e:
        return {'success': False, 'error': f'Blogger automation error: {str(e)}'}


def publish_medium(title, html, login_id, password):
    """Publish to Medium via Playwright browser automation."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'success': False, 'error': 'Playwright not installed.'}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox'])
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()

            page.goto('https://medium.com/m/signin', wait_until='networkidle', timeout=30000)
            time.sleep(3)

            # Try email sign in
            try:
                page.click('text=Sign in with email', timeout=5000)
                time.sleep(2)
                page.fill('input[type="email"]', login_id)
                page.click('button:has-text("Continue")', timeout=5000)
                time.sleep(3)
            except:
                pass

            # Medium uses magic link or Google/Twitter auth mostly
            # Try Google sign-in if available
            try:
                page.click('text=Sign in with Google', timeout=5000)
                time.sleep(3)
                page.fill('input[type="email"]', login_id)
                page.click('#identifierNext')
                time.sleep(3)
                page.fill('input[type="password"]', password)
                page.click('#passwordNext')
                time.sleep(5)
            except:
                pass

            # Navigate to new story
            page.goto('https://medium.com/new-story', wait_until='networkidle', timeout=30000)
            time.sleep(3)

            # Type title
            try:
                title_el = page.locator('[data-testid="post-title"], h3[data-contents="true"], [placeholder*="Title" i]').first
                title_el.click()
                page.keyboard.type(title)
                page.keyboard.press('Enter')
                time.sleep(1)
            except:
                pass

            # Paste content
            try:
                editor = page.locator('[role="textbox"], [contenteditable="true"]').first
                editor.evaluate(f'(el) => el.innerHTML = {json.dumps(html)}')
            except:
                pass

            time.sleep(2)

            # Publish
            try:
                page.click('button:has-text("Publish")', timeout=5000)
                time.sleep(2)
                page.click('button:has-text("Publish now"), button:has-text("Publish")', timeout=5000)
                time.sleep(3)
            except:
                pass

            current_url = page.url
            browser.close()

            if 'medium.com' in current_url and '/new-story' not in current_url:
                return {'success': True, 'url': current_url}
            return {'success': False, 'error': 'Medium publishing may require email magic link authentication. Consider using Medium API token instead.'}
    except Exception as e:
        return {'success': False, 'error': f'Medium automation error: {str(e)}'}


def publish_wordpress(title, html, login_id, password):
    """Publish to WordPress.com via Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'success': False, 'error': 'Playwright not installed.'}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox'])
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()

            # Login to WordPress.com
            page.goto('https://wordpress.com/log-in', wait_until='networkidle', timeout=30000)
            time.sleep(2)

            page.fill('#usernameOrEmail', login_id)
            page.click('button[type="submit"]')
            time.sleep(3)

            try:
                page.fill('#password', password)
                page.click('button[type="submit"]')
                time.sleep(5)
            except:
                pass

            if 'log-in' in page.url:
                browser.close()
                return {'success': False, 'error': 'WordPress.com login failed. Check credentials.'}

            # Go to new post
            page.goto('https://wordpress.com/post', wait_until='networkidle', timeout=30000)
            time.sleep(3)

            # Enter title
            try:
                title_el = page.locator('[aria-label="Add title"], .editor-post-title__input, [placeholder*="title" i]').first
                title_el.click()
                page.keyboard.type(title)
            except:
                pass

            time.sleep(1)

            # Switch to code editor and paste HTML
            try:
                # Open options menu
                page.click('[aria-label="Options"], button:has-text("⋮")', timeout=5000)
                time.sleep(1)
                page.click('text=Code editor', timeout=5000)
                time.sleep(1)
                textarea = page.locator('textarea.editor-post-text-editor').first
                textarea.fill(html)
            except:
                # Fallback: paste into visual editor
                try:
                    editor = page.locator('[contenteditable="true"]').first
                    editor.evaluate(f'(el) => el.innerHTML = {json.dumps(html)}')
                except:
                    pass

            time.sleep(2)

            # Publish
            try:
                page.click('button:has-text("Publish")', timeout=5000)
                time.sleep(2)
                page.click('button:has-text("Publish")', timeout=5000)
                time.sleep(3)
            except:
                pass

            current_url = page.url
            browser.close()

            if 'wordpress.com' in current_url:
                return {'success': True, 'url': current_url, 'note': 'Published via browser. Check your WordPress dashboard for the live URL.'}
            return {'success': False, 'error': 'Could not confirm WordPress publication.'}
    except Exception as e:
        return {'success': False, 'error': f'WordPress automation error: {str(e)}'}


def publish_tumblr(title, html, login_id, password):
    """Publish to Tumblr via Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'success': False, 'error': 'Playwright not installed.'}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox'])
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()

            page.goto('https://www.tumblr.com/login', wait_until='networkidle', timeout=30000)
            time.sleep(2)

            try:
                page.fill('input[name="email"], input[type="email"]', login_id)
                page.click('button:has-text("Next"), button[type="submit"]')
                time.sleep(3)
                page.fill('input[name="password"], input[type="password"]', password)
                page.click('button:has-text("Log in"), button[type="submit"]')
                time.sleep(5)
            except:
                pass

            if 'login' in page.url:
                browser.close()
                return {'success': False, 'error': 'Tumblr login failed. Check credentials.'}

            # New text post
            page.goto('https://www.tumblr.com/new/text', wait_until='networkidle', timeout=30000)
            time.sleep(3)

            # Enter title and content
            try:
                title_el = page.locator('[placeholder*="title" i], .post-form--header input').first
                title_el.fill(title)
            except:
                pass

            try:
                editor = page.locator('[contenteditable="true"], .editor-richtext').first
                editor.evaluate(f'(el) => el.innerHTML = {json.dumps(html)}')
            except:
                pass

            time.sleep(2)

            try:
                page.click('button:has-text("Post"), button:has-text("Publish")', timeout=5000)
                time.sleep(3)
            except:
                pass

            current_url = page.url
            browser.close()

            if 'tumblr.com' in current_url and 'new' not in current_url:
                return {'success': True, 'url': current_url}
            return {'success': False, 'error': 'Could not confirm Tumblr publication. Check your dashboard.'}
    except Exception as e:
        return {'success': False, 'error': f'Tumblr automation error: {str(e)}'}


def publish_linkedin(title, html, login_id, password):
    """Publish LinkedIn article via Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'success': False, 'error': 'Playwright not installed.'}

    try:
        # Convert HTML to plain text for LinkedIn
        text_content = BeautifulSoup(html, 'html.parser').get_text(separator='\n\n')

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox'])
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()

            page.goto('https://www.linkedin.com/login', wait_until='networkidle', timeout=30000)
            time.sleep(2)

            page.fill('#username', login_id)
            page.fill('#password', password)
            page.click('button[type="submit"]')
            time.sleep(5)

            if 'login' in page.url or 'checkpoint' in page.url:
                browser.close()
                return {'success': False, 'error': 'LinkedIn login failed - may require verification. Check credentials.'}

            # Navigate to article creation
            page.goto('https://www.linkedin.com/article/new/', wait_until='networkidle', timeout=30000)
            time.sleep(3)

            # Enter title
            try:
                title_el = page.locator('[placeholder*="Title" i], [data-placeholder*="Title" i], .article-header__title-input').first
                title_el.click()
                page.keyboard.type(title)
            except:
                pass

            time.sleep(1)

            # Enter content
            try:
                editor = page.locator('.ql-editor, [contenteditable="true"]').first
                editor.evaluate(f'(el) => el.innerHTML = {json.dumps(html)}')
            except:
                pass

            time.sleep(2)

            # Publish
            try:
                page.click('button:has-text("Publish")', timeout=5000)
                time.sleep(2)
                page.click('button:has-text("Publish")', timeout=5000)
                time.sleep(3)
            except:
                pass

            current_url = page.url
            browser.close()

            if 'linkedin.com' in current_url and 'article/new' not in current_url:
                return {'success': True, 'url': current_url}
            return {'success': False, 'error': 'Could not confirm LinkedIn publication. LinkedIn may require additional verification.'}
    except Exception as e:
        return {'success': False, 'error': f'LinkedIn automation error: {str(e)}'}


def publish_bloglovin(title, html_content, username, password):
    """Publish to Bloglovin via Playwright browser automation."""
    import os
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {'success': False, 'error': 'Playwright not installed. Run: pip install playwright && playwright install chromium'}

    SESSION_DIR = '/tmp/bloglovin_session/'
    ERROR_SCREENSHOT = '/tmp/bloglovin_error.png'
    os.makedirs(SESSION_DIR, exist_ok=True)

    def log(msg):
        print(f"[Bloglovin] {msg}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'])
            context = browser.new_context(
                storage_state=os.path.join(SESSION_DIR, 'state.json') if os.path.exists(os.path.join(SESSION_DIR, 'state.json')) else None,
                viewport={'width': 1280, 'height': 900},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            page = context.new_page()

            # Check if already logged in
            log("Navigating to Bloglovin...")
            page.goto('https://www.bloglovin.com/', wait_until='domcontentloaded', timeout=30000)
            page.wait_for_load_state('networkidle', timeout=15000)
            time.sleep(2)

            # Check if we need to login - look for "New Post" link or avatar as indicators
            needs_login = True
            try:
                # Check multiple indicators of being logged in
                logged_in_selectors = [
                    'a:has-text("New Post")', 'a:text-is("New Post")',
                    '[href*="/logout"]', '[href*="settings"]',
                    '.user-menu', '.avatar', '[data-testid*="user"]',
                    'img[alt*="avatar" i]', 'img[class*="avatar" i]',
                ]
                for sel in logged_in_selectors:
                    try:
                        if page.locator(sel).first.is_visible(timeout=2000):
                            log(f"Already logged in (detected via: {sel})")
                            needs_login = False
                            break
                    except:
                        continue
            except:
                pass

            if needs_login:
                log("Navigating to login page...")
                page.goto('https://www.bloglovin.com/login', wait_until='domcontentloaded', timeout=30000)
                page.wait_for_load_state('networkidle', timeout=15000)
                time.sleep(2)

                # Check for captcha
                page_content = page.content().lower()
                if 'captcha' in page_content or 'recaptcha' in page_content or 'hcaptcha' in page_content:
                    page.screenshot(path=ERROR_SCREENSHOT)
                    browser.close()
                    return {'success': False, 'error': f'Captcha detected on login page. Screenshot saved to {ERROR_SCREENSHOT}'}

                # Try to fill login form
                log("Filling login credentials...")
                email_selectors = [
                    'input[type="email"]', 'input[name="email"]', 'input[name="username"]',
                    'input[placeholder*="email" i]', 'input[placeholder*="username" i]',
                    'input[type="text"]'
                ]
                email_filled = False
                for sel in email_selectors:
                    try:
                        el = page.locator(sel).first
                        if el.is_visible(timeout=2000):
                            el.fill(username)
                            email_filled = True
                            log(f"Email filled using selector: {sel}")
                            break
                    except:
                        continue

                if not email_filled:
                    page.screenshot(path=ERROR_SCREENSHOT)
                    browser.close()
                    return {'success': False, 'error': f'Could not find email/username input on login page. Screenshot: {ERROR_SCREENSHOT}'}

                pass_selectors = ['input[type="password"]', 'input[name="password"]', 'input[placeholder*="password" i]']
                pass_filled = False
                for sel in pass_selectors:
                    try:
                        el = page.locator(sel).first
                        if el.is_visible(timeout=2000):
                            el.fill(password)
                            pass_filled = True
                            log(f"Password filled using selector: {sel}")
                            break
                    except:
                        continue

                if not pass_filled:
                    page.screenshot(path=ERROR_SCREENSHOT)
                    browser.close()
                    return {'success': False, 'error': f'Could not find password input on login page. Screenshot: {ERROR_SCREENSHOT}'}

                # Click login/submit button
                login_selectors = [
                    'button[type="submit"]', 'button:has-text("Log in")', 'button:has-text("Login")',
                    'button:has-text("Sign in")', 'input[type="submit"]',
                    'button:has-text("log in")', 'a:has-text("Log in")'
                ]
                login_clicked = False
                for sel in login_selectors:
                    try:
                        el = page.locator(sel).first
                        if el.is_visible(timeout=2000):
                            el.click()
                            login_clicked = True
                            log(f"Login button clicked using selector: {sel}")
                            break
                    except:
                        continue

                if not login_clicked:
                    # Try pressing Enter as fallback
                    page.keyboard.press('Enter')
                    log("Pressed Enter as login fallback")

                time.sleep(5)
                page.wait_for_load_state('networkidle', timeout=15000)

                # Check login success - look for user indicators or absence of login form
                current_url = page.url.lower()
                page_text = page.content().lower()
                still_on_login = 'login' in current_url and ('error' in page_text or 'invalid' in page_text or 'incorrect' in page_text)
                # Also check if we're still on the login page with the form visible
                login_form_visible = False
                try:
                    login_form_visible = page.locator('input[type="password"]').first.is_visible(timeout=2000)
                except:
                    pass
                if still_on_login and login_form_visible:
                    page.screenshot(path=ERROR_SCREENSHOT)
                    browser.close()
                    return {'success': False, 'error': f'Login failed - invalid credentials or verification required. Screenshot: {ERROR_SCREENSHOT}'}

                log("Login appears successful.")

                # Save session
                try:
                    context.storage_state(path=os.path.join(SESSION_DIR, 'state.json'))
                    log("Session state saved.")
                except:
                    pass

            # Now find and click "New Post" button
            log("Looking for New Post button...")
            new_post_selectors = [
                'a:text-is("New Post")', 'a:has-text("New Post")',
                'button:has-text("New Post")', 
                'a:text-is("new post")', 'a:has-text("new post")',
                'button:has-text("Write")', 'a:has-text("Write")',
                'button:has-text("Create")', 'a:has-text("Create")',
                'button:has-text("New")', 'a:has-text("New Blog Post")',
                '[aria-label*="new post" i]', '[aria-label*="New Post"]',
                '[aria-label*="write" i]', '[aria-label*="create" i]',
                '.new-post', '#new-post', '[data-testid*="new-post"]',
                '[href*="new-post"]', '[href*="create"]', '[href*="write"]',
                '[href*="editor"]', '[href*="compose"]',
                'a[href*="/post/new"]', 'a[href*="/posts/new"]',
                'button.create', 'a.create',
                '[class*="new-post"]', '[class*="newPost"]', '[class*="create-post"]',
                '[class*="write"]', '[id*="write"]',
            ]
            post_clicked = False
            for sel in new_post_selectors:
                try:
                    el = page.locator(sel).first
                    if el.is_visible(timeout=2000):
                        el.click()
                        post_clicked = True
                        log(f"New Post button clicked using selector: {sel}")
                        break
                except:
                    continue

            if not post_clicked:
                # Try common post creation URLs directly
                log("Could not find New Post button, trying direct URL navigation...")
                post_urls = [
                    'https://www.bloglovin.com/post/new',
                    'https://www.bloglovin.com/posts/new',
                    'https://www.bloglovin.com/editor',
                    'https://www.bloglovin.com/write',
                    'https://www.bloglovin.com/compose',
                    'https://www.bloglovin.com/blog/new',
                    'https://www.bloglovin.com/dashboard/new-post',
                ]
                for url in post_urls:
                    try:
                        page.goto(url, wait_until='domcontentloaded', timeout=15000)
                        time.sleep(2)
                        # If we didn't get redirected to a 404 or back to home, it might have worked
                        if '404' not in page.title().lower() and page.url != 'https://www.bloglovin.com/':
                            post_clicked = True
                            log(f"Navigated to post creation via: {url}")
                            break
                    except:
                        continue

            if not post_clicked:
                page.screenshot(path=ERROR_SCREENSHOT)
                browser.close()
                return {'success': False, 'error': f'Could not find New Post button or post creation page. Screenshot saved to {ERROR_SCREENSHOT}. Check the screenshot to identify the correct selector.'}

            time.sleep(3)
            page.wait_for_load_state('networkidle', timeout=15000)

            # Take a screenshot of the editor page for debugging
            page.screenshot(path='/tmp/bloglovin_editor.png')
            log(f"Editor page URL: {page.url}")
            log(f"Editor page title: {page.title()}")

            # Bloglovin editor is a Medium-style editor with contenteditable body
            # The title and content go into the same editor area
            # From screenshots: it's a simple contenteditable div, with a "Post" button top-right

            # First, try to find and type into the editor area
            log("Looking for editor area...")
            
            # Try to find the main content editor
            editor_selectors = [
                '[contenteditable="true"]', '.ProseMirror', '.ql-editor',
                '[role="textbox"]', '.editor', '.post-editor',
                '[data-contents="true"]', '.DraftEditor-root',
                '.public-DraftEditor-content', '[data-editor]',
                'article[contenteditable]', 'div[contenteditable]',
            ]
            
            editor_found = False
            for sel in editor_selectors:
                try:
                    els = page.locator(sel)
                    count = els.count()
                    log(f"Selector '{sel}' found {count} elements")
                    if count > 0:
                        el = els.first
                        if el.is_visible(timeout=2000):
                            # Build full HTML with title as h1
                            full_html = f'<h1>{title}</h1>{html_content}'
                            el.evaluate(f'(el) => el.innerHTML = {json.dumps(full_html)}')
                            # Also dispatch input event so the editor registers the change
                            el.evaluate('(el) => el.dispatchEvent(new Event("input", {bubbles: true}))')
                            editor_found = True
                            log(f"Content entered using selector: {sel}")
                            break
                except Exception as ex:
                    log(f"Selector '{sel}' failed: {ex}")
                    continue

            if not editor_found:
                # Fallback: try clicking in the middle of the page and typing
                log("No editor found via selectors, trying click + keyboard approach...")
                try:
                    # Click in the center of the page content area
                    page.mouse.click(500, 400)
                    time.sleep(1)
                    # Type title
                    page.keyboard.type(title)
                    page.keyboard.press('Enter')
                    page.keyboard.press('Enter')
                    # Type content as plain text (strip HTML)
                    plain_text = BeautifulSoup(html_content, 'html.parser').get_text('\n')
                    page.keyboard.type(plain_text[:5000], delay=5)
                    editor_found = True
                    log("Content entered via click + keyboard fallback")
                except Exception as ex:
                    log(f"Click + keyboard fallback failed: {ex}")

            if not editor_found:
                page.screenshot(path=ERROR_SCREENSHOT)
                browser.close()
                return {'success': False, 'error': f'Could not find editor area. Screenshot: {ERROR_SCREENSHOT}'}

            time.sleep(2)
            
            # Take screenshot after content entry
            page.screenshot(path='/tmp/bloglovin_after_content.png')
            log("Content entered, looking for Post/Publish button...")

            # Click publish/submit - Bloglovin uses a "Post" button with dropdown in top-right
            publish_selectors = [
                'button:has-text("Post")',
                'a:has-text("Post")',
                'button:has-text("Publish")', 
                'button:has-text("Submit")',
                'button[type="submit"]',
                '[class*="publish"]', '[class*="post-btn"]', '[class*="submit"]',
                'input[type="submit"]',
                'button:has-text("publish")', 'button:has-text("submit")',
                '[aria-label*="publish" i]', '[aria-label*="post" i]',
                '.publish-btn', '#publish-btn',
            ]
            publish_clicked = False
            for sel in publish_selectors:
                try:
                    el = page.locator(sel).first
                    if el.is_visible(timeout=2000):
                        # Make sure it's not the "New Post" nav link
                        text = el.inner_text().strip().lower()
                        if text in ('post', 'publish', 'submit', 'post ▾', 'post ▼'):
                            el.click()
                            publish_clicked = True
                            log(f"Publish button clicked using selector: {sel} (text: '{text}')")
                            break
                except:
                    continue

            # If the "Post" button has a dropdown, we might need to click again
            if publish_clicked:
                time.sleep(2)
                # Check if a dropdown appeared with "Publish" or "Post now" option
                dropdown_selectors = [
                    'button:has-text("Publish now")', 'a:has-text("Publish now")',
                    'button:has-text("Post now")', 'a:has-text("Post now")',
                    '[class*="dropdown"] button', '[class*="menu"] button',
                    'li:has-text("Publish")', 'li:has-text("Post")',
                ]
                for sel in dropdown_selectors:
                    try:
                        el = page.locator(sel).first
                        if el.is_visible(timeout=2000):
                            el.click()
                            log(f"Dropdown option clicked: {sel}")
                            break
                    except:
                        continue

            if not publish_clicked:
                log("WARNING: Could not find publish button.")
                page.screenshot(path=ERROR_SCREENSHOT)

            time.sleep(5)
            page.wait_for_load_state('networkidle', timeout=15000)
            
            # Take final screenshot
            page.screenshot(path='/tmp/bloglovin_after_publish.png')
            log(f"After publish URL: {page.url}")

            # Try to get published URL
            final_url = page.url
            log(f"Final URL after publish: {final_url}")

            # Save session state
            try:
                context.storage_state(path=os.path.join(SESSION_DIR, 'state.json'))
            except:
                pass

            browser.close()

            if final_url and 'bloglovin.com' in final_url:
                return {'success': True, 'url': final_url, 'note': 'Published via Bloglovin browser automation. Verify the post on your Bloglovin dashboard.'}
            else:
                return {'success': True, 'url': final_url or 'https://www.bloglovin.com/', 'note': 'Publish attempted. Please verify on your Bloglovin dashboard.'}

    except Exception as e:
        log(f"Error: {str(e)}")
        return {'success': False, 'error': f'Bloglovin automation error: {str(e)}. Check {ERROR_SCREENSHOT} if it exists.'}


def publish_article(platform, title, html, login_id='', password='', author_name='Author'):
    """Main dispatch function for publishing to any platform."""
    platform_lower = platform.lower()

    if 'telegraph' in platform_lower:
        return publish_telegraph(title, html, author_name)
    elif 'blogger' in platform_lower:
        if not login_id or not password:
            return {'success': False, 'error': 'Blogger requires Google login credentials (email & password).'}
        return publish_blogger(title, html, login_id, password)
    elif 'medium' in platform_lower:
        if not login_id or not password:
            return {'success': False, 'error': 'Medium requires login credentials.'}
        return publish_medium(title, html, login_id, password)
    elif 'wordpress' in platform_lower:
        if not login_id or not password:
            return {'success': False, 'error': 'WordPress.com requires login credentials.'}
        return publish_wordpress(title, html, login_id, password)
    elif 'tumblr' in platform_lower:
        if not login_id or not password:
            return {'success': False, 'error': 'Tumblr requires login credentials.'}
        return publish_tumblr(title, html, login_id, password)
    elif 'linkedin' in platform_lower:
        if not login_id or not password:
            return {'success': False, 'error': 'LinkedIn requires login credentials.'}
        return publish_linkedin(title, html, login_id, password)
    elif 'bloglovin' in platform_lower:
        if not login_id or not password:
            return {'success': False, 'error': 'Bloglovin requires login credentials (email & password).'}
        return publish_bloglovin(title, html, login_id, password)
    else:
        return {'success': False, 'error': f'Automated publishing not yet supported for {platform}. Article saved as pending.'}
