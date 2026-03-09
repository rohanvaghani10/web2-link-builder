#!/usr/bin/env python3
"""Web 2.0 Tier Link Builder SaaS — v2 Backend"""

import os, json, re, random, hashlib, time, sqlite3, csv, io
from urllib.parse import quote_plus, urlparse
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, session, g, Response
from flask_cors import CORS
import bcrypt, requests
from bs4 import BeautifulSoup
from publisher import publish_article as do_publish

# ─── App Setup ───────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.db')

app = Flask(__name__, static_folder='.', static_url_path='')
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(32).hex())
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = 86400 * 7
CORS(app, supports_credentials=True)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
}

PLATFORMS = [
    'WordPress.com', 'Medium', 'LinkedIn', 'GitHub Pages', 'Google Sites',
    'Blogger', 'Tumblr', 'Weebly', 'Wix', 'Strikingly', 'LiveJournal', 'Telegraph', 'Bloglovin'
]

ANTHROPIC_API_KEY = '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'
LLM_URL = 'https://api.anthropic.com/v1/messages'
LLM_HEADERS = {'x-api-key': ANTHROPIC_API_KEY, 'Content-Type': 'application/json', 'anthropic-version': '2023-06-01'}
LLM_MODEL = 'claude-sonnet-4-20250514'
SEARXNG_URL = 'http://localhost:8888/search'

# ─── Database ────────────────────────────────────────────────────────────────
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA journal_mode=WAL')
        g.db.execute('PRAGMA foreign_keys=ON')
    return g.db

@app.teardown_appcontext
def close_db(exc):
    db = g.pop('db', None)
    if db:
        db.close()

def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            website_name TEXT NOT NULL DEFAULT '',
            website_url TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS platform_accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            platform TEXT NOT NULL,
            label TEXT NOT NULL DEFAULT '',
            credential TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            platform TEXT NOT NULL DEFAULT '',
            title TEXT NOT NULL DEFAULT '',
            keyword TEXT NOT NULL DEFAULT '',
            html TEXT NOT NULL DEFAULT '',
            word_count INTEGER DEFAULT 0,
            anchor_text TEXT DEFAULT '',
            link_url TEXT DEFAULT '',
            published_url TEXT DEFAULT '',
            status TEXT DEFAULT 'draft',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS tracked_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            article_id INTEGER,
            platform TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL DEFAULT '',
            anchor_text TEXT DEFAULT '',
            keyword TEXT DEFAULT '',
            is_live INTEGER DEFAULT 0,
            last_checked TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE SET NULL
        );
    ''')
    # Add columns if missing (for upgrades)
    try:
        db.execute("ALTER TABLE articles ADD COLUMN anchor_text TEXT DEFAULT ''")
    except:
        pass
    try:
        db.execute("ALTER TABLE articles ADD COLUMN link_url TEXT DEFAULT ''")
    except:
        pass
    db.commit()
    db.close()

# ─── Auth Helpers ────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        uid = session.get('user_id')
        if not uid:
            return jsonify({'error': 'Authentication required'}), 401
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
        if not user:
            session.clear()
            return jsonify({'error': 'Authentication required'}), 401
        g.user = user
        return f(*args, **kwargs)
    return decorated

def user_dict(row):
    return {
        'id': row['id'], 'username': row['username'],
        'website_name': row['website_name'], 'website_url': row['website_url'],
        'created_at': row['created_at'],
    }

# ─── Serve Frontend ─────────────────────────────────────────────────────────
@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

# ─── Auth Endpoints ──────────────────────────────────────────────────────────
@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json or {}
    username = (data.get('username') or '').strip().lower()
    password = (data.get('password') or '').strip()
    website_name = (data.get('website_name') or '').strip()
    website_url = (data.get('website_url') or '').strip()

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    if len(username) < 3:
        return jsonify({'error': 'Username must be at least 3 characters'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    if not website_name or not website_url:
        return jsonify({'error': 'Website name and URL are required'}), 400

    if not website_url.startswith(('http://', 'https://')):
        website_url = 'https://' + website_url

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    db = get_db()
    try:
        cur = db.execute(
            'INSERT INTO users (username, password_hash, website_name, website_url) VALUES (?,?,?,?)',
            (username, pw_hash, website_name, website_url))
        db.commit()
        uid = cur.lastrowid
        session.permanent = True
        session['user_id'] = uid
        user = db.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
        return jsonify({'success': True, 'user': user_dict(user)}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Username already taken'}), 409

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json or {}
    username = (data.get('username') or '').strip().lower()
    password = (data.get('password') or '').strip()

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400

    db = get_db()
    user = db.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    if not user or not bcrypt.checkpw(password.encode(), user['password_hash'].encode()):
        return jsonify({'error': 'Invalid username or password'}), 401

    session.permanent = True
    session['user_id'] = user['id']
    return jsonify({'success': True, 'user': user_dict(user)})

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/auth/me', methods=['GET'])
@login_required
def me():
    return jsonify({'user': user_dict(g.user)})

@app.route('/api/auth/update', methods=['PUT'])
@login_required
def update_profile():
    data = request.json or {}
    website_name = (data.get('website_name') or '').strip()
    website_url = (data.get('website_url') or '').strip()
    if website_url and not website_url.startswith(('http://', 'https://')):
        website_url = 'https://' + website_url
    db = get_db()
    if website_name:
        db.execute('UPDATE users SET website_name=? WHERE id=?', (website_name, g.user['id']))
    if website_url:
        db.execute('UPDATE users SET website_url=? WHERE id=?', (website_url, g.user['id']))
    db.commit()
    user = db.execute('SELECT * FROM users WHERE id=?', (g.user['id'],)).fetchone()
    return jsonify({'success': True, 'user': user_dict(user)})

# ─── Platform Accounts ──────────────────────────────────────────────────────
@app.route('/api/accounts', methods=['GET'])
@login_required
def get_accounts():
    db = get_db()
    rows = db.execute(
        'SELECT id, platform, label, credential, created_at FROM platform_accounts WHERE user_id=? ORDER BY created_at DESC',
        (g.user['id'],)).fetchall()
    accounts = [dict(r) for r in rows]
    for a in accounts:
        c = a['credential']
        a['credential_preview'] = (c[:8] + '…' + c[-4:]) if len(c) > 16 else '••••••••'
    return jsonify({'accounts': accounts})

@app.route('/api/accounts', methods=['POST'])
@login_required
def add_account():
    data = request.json or {}
    platform = (data.get('platform') or '').strip()
    label = (data.get('label') or '').strip()
    credential = (data.get('credential') or '').strip()
    if not platform:
        return jsonify({'error': 'Platform is required'}), 400
    db = get_db()
    cur = db.execute(
        'INSERT INTO platform_accounts (user_id, platform, label, credential) VALUES (?,?,?,?)',
        (g.user['id'], platform, label, credential))
    db.commit()
    return jsonify({'success': True, 'id': cur.lastrowid}), 201

@app.route('/api/accounts/<int:aid>', methods=['GET'])
@login_required
def get_account(aid):
    db = get_db()
    row = db.execute('SELECT * FROM platform_accounts WHERE id=? AND user_id=?', (aid, g.user['id'])).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'account': {'id': row['id'], 'platform': row['platform'], 'label': row['label'], 'credential': row['credential']}})

@app.route('/api/accounts/<int:aid>', methods=['PUT'])
@login_required
def update_account(aid):
    data = request.json or {}
    db = get_db()
    row = db.execute('SELECT * FROM platform_accounts WHERE id=? AND user_id=?', (aid, g.user['id'])).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    label = data.get('label', row['label'])
    credential = data.get('credential', row['credential'])
    db.execute('UPDATE platform_accounts SET label=?, credential=? WHERE id=?', (label, credential, aid))
    db.commit()
    return jsonify({'success': True})

@app.route('/api/accounts/<int:aid>', methods=['DELETE'])
@login_required
def delete_account(aid):
    db = get_db()
    db.execute('DELETE FROM platform_accounts WHERE id=? AND user_id=?', (aid, g.user['id']))
    db.commit()
    return jsonify({'success': True})

# ─── Search (SERP via SearXNG) ──────────────────────────────────────────────
@app.route('/api/search', methods=['POST'])
@login_required
def search_keyword():
    data = request.json or {}
    keyword = (data.get('keyword') or '').strip()
    if not keyword:
        return jsonify({'error': 'No keyword provided'}), 400

    results = []

    # SearXNG
    try:
        resp = requests.get(SEARXNG_URL, params={
            'q': keyword, 'format': 'json', 'categories': 'general',
            'engines': 'google,bing,duckduckgo', 'pageno': 1
        }, timeout=15)
        seen = set()
        for r in resp.json().get('results', []):
            u = r.get('url', '')
            if u and u not in seen and 'google.com' not in u:
                seen.add(u)
                results.append({'title': r.get('title', ''), 'url': u, 'snippet': r.get('content', '')})
            if len(results) >= 10:
                break
    except Exception as e:
        print(f"SearXNG failed: {e}")

    # Google fallback
    if len(results) < 5:
        try:
            url = f"https://www.google.com/search?q={quote_plus(keyword)}&num=10&hl=en"
            resp = requests.get(url, headers=HEADERS, timeout=10)
            soup = BeautifulSoup(resp.text, 'html.parser')
            for g_el in soup.select('div.g, div[data-sokoban-container]'):
                title_el = g_el.select_one('h3')
                link_el = g_el.select_one('a[href^="http"]')
                snippet_el = g_el.select_one('div[data-sncf], div.VwiC3b, span.aCOpRe')
                if title_el and link_el:
                    href = link_el.get('href', '')
                    if href and 'google.com' not in href:
                        results.append({
                            'title': title_el.get_text(strip=True), 'url': href,
                            'snippet': snippet_el.get_text(strip=True) if snippet_el else ''})
                if len(results) >= 10:
                    break
        except Exception as e:
            print(f"Google failed: {e}")

    # DuckDuckGo fallback
    if len(results) < 5:
        try:
            url = f"https://html.duckduckgo.com/html/?q={quote_plus(keyword)}"
            resp = requests.get(url, headers=HEADERS, timeout=10)
            soup = BeautifulSoup(resp.text, 'html.parser')
            for r in soup.select('.result'):
                title_el = r.select_one('.result__title a')
                snippet_el = r.select_one('.result__snippet')
                if title_el:
                    href = title_el.get('href', '')
                    if 'uddg=' in href:
                        from urllib.parse import parse_qs, urlparse as up
                        href = parse_qs(up(href).query).get('uddg', [href])[0]
                    results.append({
                        'title': title_el.get_text(strip=True), 'url': href,
                        'snippet': snippet_el.get_text(strip=True) if snippet_el else ''})
                if len(results) >= 10:
                    break
        except Exception as e:
            print(f"DDG failed: {e}")

    # Store in session for cross-step access
    session['serp_results'] = results[:10]
    session['serp_keyword'] = keyword

    return jsonify({'keyword': keyword, 'results': results[:10]})

# ─── Generate Titles (LLM) ──────────────────────────────────────────────────
@app.route('/api/generate-titles', methods=['POST'])
@login_required
def generate_titles_llm():
    data = request.json or {}
    keyword = data.get('keyword', '')
    serp_results = data.get('serp_results', session.get('serp_results', []))

    serp_context = ""
    for i, r in enumerate(serp_results[:10], 1):
        serp_context += f"{i}. {r.get('title', '')} - {r.get('snippet', '')}\n"

    prompt = f"""Based on the following Google SERP top 10 results for the keyword "{keyword}", generate exactly 5 unique, SEO-optimized article titles. The titles should be different from the existing results but target the same topic/intent.

SERP Results:
{serp_context}

Requirements:
- Each title should be unique and compelling
- Include the keyword or a close variation naturally
- Mix different formats (how-to, listicle, guide, comparison, question)
- Make them click-worthy but not clickbait
- Return ONLY the 5 titles, one per line, numbered 1-5
- No explanations or extra text"""

    try:
        resp = requests.post(LLM_URL, json={
            "model": LLM_MODEL,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": prompt}]
        }, headers=LLM_HEADERS, timeout=60)
        content = resp.json()['content'][0]['text']
        # Parse titles from response
        titles = []
        for line in content.strip().split('\n'):
            line = line.strip()
            if not line:
                continue
            # Remove numbering like "1. " or "1) "
            cleaned = re.sub(r'^\d+[\.\)]\s*', '', line).strip()
            if cleaned:
                titles.append(cleaned)
        titles = titles[:5]
        if not titles:
            titles = [f"The Ultimate Guide to {keyword}", f"How to Master {keyword} in 2026",
                      f"Top 10 {keyword} Tips That Actually Work", f"{keyword}: Everything You Need to Know",
                      f"Why {keyword} Matters More Than Ever"]
        return jsonify({'keyword': keyword, 'titles': titles})
    except Exception as e:
        print(f"LLM title generation failed: {e}")
        # Fallback titles
        kw = keyword.title()
        return jsonify({'keyword': keyword, 'titles': [
            f"The Ultimate Guide to {kw}: Everything You Need to Know",
            f"How to Use {kw} Like a Pro — Step-by-Step Guide",
            f"{kw}: 10 Expert Tips That Actually Work",
            f"Why {kw} Is the Future — A Deep Dive",
            f"Best {kw} Strategies for 2026"
        ]})

# ─── Generate Article (LLM) ─────────────────────────────────────────────────
@app.route('/api/generate-article', methods=['POST'])
@login_required
def generate_article_llm():
    data = request.json or {}
    title = data.get('title', '')
    keyword = data.get('keyword', '')
    word_count = data.get('word_count', 800)
    anchor_text = data.get('anchor_text', '')
    link_url = data.get('link_url', '')
    serp_results = data.get('serp_results', session.get('serp_results', []))

    serp_context = ""
    for i, r in enumerate(serp_results[:10], 1):
        serp_context += f"{i}. Title: {r.get('title', '')}\n   URL: {r.get('url', '')}\n   Snippet: {r.get('snippet', '')}\n\n"

    anchor_instruction = ""
    if anchor_text and link_url:
        anchor_instruction = f"\n\nIMPORTANT: Naturally embed this anchor link in the article:\n- Anchor text: \"{anchor_text}\"\n- Link URL: {link_url}\n- Use HTML: <a href=\"{link_url}\">{anchor_text}</a>\n- Place it naturally within a relevant paragraph, not forced."

    prompt = f"""Write a unique, well-researched article with the following details:

Title: {title}
Target Keyword: {keyword}
Target Word Count: approximately {word_count} words

Here are the top 10 Google SERP results for reference (use these to understand the topic but write ORIGINAL content):
{serp_context}

Requirements:
- Write in HTML format with proper h2, h3, p, ul/ol, strong tags
- Start with the content directly (do NOT include the title as h1)
- Make it SEO-optimized with the keyword used naturally throughout
- Include an engaging introduction and conclusion
- Use subheadings (h2) to break up the content
- Make it informative, unique, and not a copy of any SERP result
- Target approximately {word_count} words{anchor_instruction}
- Return ONLY the HTML content, no markdown, no code fences"""

    try:
        print(f"[LLM] Calling {LLM_URL} with model {LLM_MODEL}")
        resp = requests.post(LLM_URL, json={
            "model": LLM_MODEL,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt}]
        }, headers=LLM_HEADERS, timeout=120)
        print(f"[LLM] Response status: {resp.status_code}")
        resp_json = resp.json()
        if 'error' in resp_json:
            print(f"[LLM] API error: {resp_json['error']}")
            return jsonify({'error': f'LLM API error: {resp_json["error"]}'}), 500
        print(f"[LLM] Response keys: {list(resp_json.keys())}")
        html_content = resp_json['content'][0]['text']
        
        # Clean up: remove code fences if present
        html_content = re.sub(r'^```html?\s*\n?', '', html_content.strip())
        html_content = re.sub(r'\n?```\s*$', '', html_content.strip())
        
        text_only = BeautifulSoup(html_content, 'html.parser').get_text()
        actual_words = len(text_only.split())
        link_count = html_content.count('<a href=')

        return jsonify({
            'title': title, 'html': html_content, 'word_count': actual_words,
            'link_count': link_count, 'keyword': keyword
        })
    except Exception as e:
        print(f"LLM article generation failed: {e}")
        return jsonify({'error': f'Article generation failed: {str(e)}'}), 500

# ─── SERP Title & Description Generation ────────────────────────────────────
@app.route('/api/generate-serp', methods=['POST'])
@login_required
def generate_serp():
    data = request.json or {}
    article_title = data.get('title', '')
    keyword = data.get('keyword', '')
    field = data.get('field', 'title')  # 'title' or 'description'

    if field == 'title':
        prompt = f"""Generate an SEO-optimized SERP title for this article:

Article Title: {article_title}
Target Keyword: {keyword}

Requirements:
- Maximum 60 characters
- Include the target keyword naturally
- Make it compelling and click-worthy
- Return ONLY the title text, nothing else"""
    else:
        prompt = f"""Generate an SEO-optimized meta description for this article:

Article Title: {article_title}
Target Keyword: {keyword}

Requirements:
- Maximum 155 characters
- Include the target keyword naturally
- Make it compelling with a clear value proposition
- Include a subtle call-to-action
- Return ONLY the description text, nothing else"""

    try:
        resp = requests.post(LLM_URL, json={
            "model": LLM_MODEL,
            "max_tokens": 256,
            "messages": [{"role": "user", "content": prompt}]
        }, headers=LLM_HEADERS, timeout=30)
        text = resp.json()['content'][0]['text'].strip().strip('"\'')
        return jsonify({'text': text, 'field': field})
    except Exception as e:
        print(f"SERP generation failed: {e}")
        return jsonify({'error': str(e)}), 500

# ─── Analyze ─────────────────────────────────────────────────────────────────
@app.route('/api/analyze', methods=['POST'])
@login_required
def analyze_content():
    data = request.json or {}
    urls = (data.get('urls') or [])[:5]
    keyword = data.get('keyword', '')
    analysis = []
    all_headings = []
    total_words = 0

    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=8)
            soup = BeautifulSoup(resp.text, 'html.parser')
            for tag in soup(['script', 'style', 'nav', 'footer', 'header']):
                tag.decompose()
            text = soup.get_text(separator=' ', strip=True)
            words = len(text.split())
            total_words += words
            headings = []
            for h in soup.select('h1, h2, h3'):
                ht = h.get_text(strip=True)
                if ht and len(ht) > 3:
                    headings.append(ht)
                    all_headings.append(ht)
            title = soup.title.get_text(strip=True) if soup.title else ''
            meta_desc = ''
            meta = soup.find('meta', attrs={'name': 'description'})
            if meta:
                meta_desc = meta.get('content', '')
            analysis.append({'url': url, 'title': title, 'meta_description': meta_desc,
                             'word_count': words, 'headings': headings[:10]})
        except Exception as e:
            analysis.append({'url': url, 'error': str(e)})

    avg_words = total_words // max(len(analysis), 1)
    return jsonify({'keyword': keyword, 'analysis': analysis, 'avg_word_count': avg_words,
                    'common_headings': all_headings[:20], 'recommended_length': max(avg_words, 800)})

# ─── Publish ─────────────────────────────────────────────────────────────────
def html_to_telegraph_nodes(html):
    soup = BeautifulSoup(html, 'html.parser')
    nodes = []
    tag_map = {'h1': 'h3', 'h2': 'h3', 'h3': 'h4', 'p': 'p', 'strong': 'strong',
               'b': 'strong', 'em': 'em', 'i': 'em', 'a': 'a', 'ul': 'ul', 'ol': 'ol',
               'li': 'li', 'br': 'br', 'hr': 'hr', 'img': 'img',
               'blockquote': 'blockquote', 'pre': 'pre', 'code': 'code'}
    for el in soup.children:
        if isinstance(el, str):
            t = el.strip()
            if t: nodes.append(t)
            continue
        tag = el.name
        if not tag: continue
        tg_tag = tag_map.get(tag, 'p')
        children = []
        for child in el.children:
            if isinstance(child, str):
                t = child.strip()
                if t: children.append(t)
            elif child.name:
                ct = tag_map.get(child.name)
                if ct:
                    cn = {'tag': ct}
                    if child.name == 'a': cn['attrs'] = {'href': child.get('href', '')}
                    ct_text = child.get_text(strip=True)
                    if ct_text: cn['children'] = [ct_text]
                    children.append(cn)
                else:
                    t = child.get_text(strip=True)
                    if t: children.append(t)
        node = {'tag': tg_tag}
        if tag == 'a': node['attrs'] = {'href': el.get('href', '')}
        if tag == 'img': node['attrs'] = {'src': el.get('src', '')}
        if children: node['children'] = children
        elif el.get_text(strip=True): node['children'] = [el.get_text(strip=True)]
        nodes.append(node)
    return json.dumps(nodes)

@app.route('/api/publish', methods=['POST'])
@login_required
def publish_article():
    data = request.json or {}
    platform = (data.get('platform') or '').lower()
    title = data.get('title', '')
    html = data.get('html', '')
    keyword = data.get('keyword', '')
    anchor_text = data.get('anchor_text', '')
    link_url = data.get('link_url', '')
    account_id = data.get('account_id')

    # Get credential from account if provided
    credential = ''
    if account_id:
        db = get_db()
        acc = db.execute('SELECT * FROM platform_accounts WHERE id=? AND user_id=?',
                         (account_id, g.user['id'])).fetchone()
        if acc:
            credential = acc['credential']

    # Get login credentials from request
    platform_login_id = data.get('platform_login_id', '')
    platform_login_pass = data.get('platform_login_pass', '')

    # Store article first
    db = get_db()
    text_only = BeautifulSoup(html, 'html.parser').get_text()
    wc = len(text_only.split())
    cur = db.execute(
        'INSERT INTO articles (user_id, platform, title, keyword, html, word_count, anchor_text, link_url, published_url, status) '
        'VALUES (?,?,?,?,?,?,?,?,?,?)',
        (g.user['id'], platform, title, keyword, html, wc, anchor_text, link_url, '', 'publishing'))
    article_id = cur.lastrowid
    db.commit()

    # Try to get credentials from platform_accounts if not provided
    if not platform_login_id or not platform_login_pass:
        if credential and ':' in credential:
            parts = credential.split(':', 1)
            if not platform_login_id:
                platform_login_id = parts[0].strip()
            if not platform_login_pass:
                platform_login_pass = parts[1].strip()

    author_name = g.user['website_name'] or 'Author'

    # Use the publisher module
    result = do_publish(platform, title, html, platform_login_id, platform_login_pass, author_name)

    if result.get('success') and result.get('url'):
        pub_url = result['url']
        db.execute("UPDATE articles SET published_url=?, status='published' WHERE id=?", (pub_url, article_id))
        db.execute("INSERT INTO tracked_links (user_id, article_id, platform, url, keyword, anchor_text, is_live) VALUES (?,?,?,?,?,?,1)",
                   (g.user['id'], article_id, platform, pub_url, keyword, anchor_text))
        db.commit()
        return jsonify({'success': True, 'url': pub_url, 'platform': platform, 'article_id': article_id, 'note': result.get('note', '')})
    elif not result.get('success') and result.get('error'):
        db.execute("UPDATE articles SET status='publish_failed' WHERE id=?", (article_id,))
        db.commit()
        return jsonify({'success': False, 'error': result['error'], 'article_id': article_id})

    # Fallback: unsupported platform
    db.execute("UPDATE articles SET status='pending_publish' WHERE id=?", (article_id,))
    db.commit()
    return jsonify({'success': True, 'pending': True, 'article_id': article_id,
                    'message': f'Article saved as pending for {data.get("platform", "this platform")}. Automated publishing not yet supported.'})

    # --- Legacy code below kept for reference but won't execute ---
    if False and 'telegraph' in platform:
        try:
            acc_resp = requests.post('https://api.telegra.ph/createAccount', json={
                'short_name': 'web2builder',
                'author_name': g.user['website_name'] or 'Author'
            }, timeout=10)
            token = acc_resp.json().get('result', {}).get('access_token', '')
            if not token:
                return jsonify({'success': False, 'error': 'Could not create Telegraph account'})
            content = html_to_telegraph_nodes(html)
            page_resp = requests.post('https://api.telegra.ph/createPage', json={
                'access_token': token, 'title': title, 'content': content,
                'author_name': g.user['website_name'] or 'Author', 'return_content': False
            }, timeout=10)
            page = page_resp.json()
            if page.get('ok') and page.get('result', {}).get('url'):
                pub_url = page['result']['url']
                # Update the last saved article
                db = get_db()
                db.execute("UPDATE articles SET published_url=?, status='published' WHERE user_id=? AND title=? ORDER BY id DESC LIMIT 1",
                           (pub_url, g.user['id'], title))
                db.execute("INSERT INTO tracked_links (user_id, platform, url, keyword, anchor_text, is_live) VALUES (?,?,?,?,?,1)",
                           (g.user['id'], platform, pub_url, keyword, anchor_text))
                db.commit()
                return jsonify({'success': True, 'url': pub_url, 'platform': 'Telegraph'})
            return jsonify({'success': False, 'error': page.get('error', 'Unknown error')})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

    # Blogger
    elif 'blogger' in platform:
        if not credential:
            return jsonify({'success': True, 'pending': True,
                            'message': 'Article saved as pending_publish. Browser automation will handle publishing.'})
        try:
            parts = credential.split(':', 1)
            blog_id, access_token = parts[0].strip(), (parts[1].strip() if len(parts) > 1 else '')
            resp = requests.post(f'https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts/',
                headers={'Authorization': f'Bearer {access_token}', 'Content-Type': 'application/json'},
                json={'kind': 'blogger#post', 'title': title, 'content': html}, timeout=15)
            result = resp.json()
            if result.get('url'):
                db = get_db()
                db.execute("UPDATE articles SET published_url=?, status='published' WHERE user_id=? AND title=? ORDER BY id DESC LIMIT 1",
                           (result['url'], g.user['id'], title))
                db.commit()
                return jsonify({'success': True, 'url': result['url'], 'platform': 'Blogger'})
            return jsonify({'success': False, 'error': result.get('error', {}).get('message', 'Failed')})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

    # WordPress.com
    elif 'wordpress' in platform:
        if not credential:
            return jsonify({'success': True, 'pending': True,
                            'message': 'Article saved as pending_publish. Browser automation will handle publishing.'})
        try:
            parts = credential.split(':', 1)
            site, token = parts[0].strip(), (parts[1].strip() if len(parts) > 1 else '')
            resp = requests.post(f'https://public-api.wordpress.com/rest/v1.1/sites/{site}/posts/new',
                headers={'Authorization': f'Bearer {token}'},
                json={'title': title, 'content': html, 'status': 'publish'}, timeout=15)
            result = resp.json()
            if result.get('URL'):
                db = get_db()
                db.execute("UPDATE articles SET published_url=?, status='published' WHERE user_id=? AND title=? ORDER BY id DESC LIMIT 1",
                           (result['URL'], g.user['id'], title))
                db.commit()
                return jsonify({'success': True, 'url': result['URL'], 'platform': 'WordPress.com'})
            return jsonify({'success': False, 'error': result.get('message', 'Failed')})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

    # Medium
    elif 'medium' in platform:
        if not credential:
            return jsonify({'success': True, 'pending': True,
                            'message': 'Article saved as pending_publish. Browser automation will handle publishing.'})
        try:
            user_resp = requests.get('https://api.medium.com/v1/me',
                headers={'Authorization': f'Bearer {credential}'}, timeout=10)
            user_id = user_resp.json().get('data', {}).get('id', '')
            if not user_id:
                return jsonify({'success': False, 'error': 'Invalid Medium token'})
            resp = requests.post(f'https://api.medium.com/v1/users/{user_id}/posts',
                headers={'Authorization': f'Bearer {credential}', 'Content-Type': 'application/json'},
                json={'title': title, 'contentFormat': 'html',
                      'content': f'<h1>{title}</h1>{html}', 'publishStatus': 'public'}, timeout=15)
            result = resp.json().get('data', {})
            if result.get('url'):
                db = get_db()
                db.execute("UPDATE articles SET published_url=?, status='published' WHERE user_id=? AND title=? ORDER BY id DESC LIMIT 1",
                           (result['url'], g.user['id'], title))
                db.commit()
                return jsonify({'success': True, 'url': result['url'], 'platform': 'Medium'})
            return jsonify({'success': False, 'error': 'Failed to publish'})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)})

    # Others — save as pending_publish for browser automation
    else:
        return jsonify({'success': True, 'pending': True,
                        'message': f'Article saved as pending_publish for {data.get("platform", "this platform")}. Browser automation will handle publishing.'})


@app.route('/api/publish-article/<int:article_id>', methods=['POST'])
@login_required
def publish_article_by_id(article_id):
    """Publish an article using browser automation or API."""
    db = get_db()
    article = db.execute('SELECT * FROM articles WHERE id=? AND user_id=?', (article_id, g.user['id'])).fetchone()
    if not article:
        return jsonify({'error': 'Article not found'}), 404

    data = request.json or {}
    platform = data.get('platform', article['platform'])
    login_id = data.get('login_id', '')
    login_pass = data.get('login_pass', '')
    title = article['title']
    html = article['html']

    # Try to get credentials from platform_accounts if not provided
    if not login_id or not login_pass:
        acc = db.execute(
            'SELECT * FROM platform_accounts WHERE user_id=? AND LOWER(platform) LIKE ?',
            (g.user['id'], f'%{platform.lower()}%')).fetchone()
        if acc and acc['credential']:
            cred = acc['credential']
            # Try to parse as "login_id:password"
            if ':' in cred:
                parts = cred.split(':', 1)
                if not login_id:
                    login_id = parts[0].strip()
                if not login_pass:
                    login_pass = parts[1].strip()

    author_name = g.user['website_name'] or 'Author'

    # Update status to publishing
    db.execute("UPDATE articles SET status='publishing' WHERE id=?", (article_id,))
    db.commit()

    # Do the publish
    result = do_publish(platform, title, html, login_id, login_pass, author_name)

    if result.get('success') and result.get('url'):
        db.execute("UPDATE articles SET status='published', published_url=? WHERE id=?",
                   (result['url'], article_id))
        db.execute("INSERT INTO tracked_links (user_id, article_id, platform, url, keyword, anchor_text, is_live) VALUES (?,?,?,?,?,?,1)",
                   (g.user['id'], article_id, platform, result['url'], article['keyword'], article['anchor_text']))
        db.commit()
        return jsonify({'success': True, 'url': result['url'], 'platform': platform, 'note': result.get('note', '')})
    else:
        db.execute("UPDATE articles SET status='publish_failed' WHERE id=?", (article_id,))
        db.commit()
        return jsonify({'success': False, 'error': result.get('error', 'Unknown publishing error')})

def _save_article_and_link(title, keyword, html, platform, url, status='published', anchor_text='', link_url=''):
    db = get_db()
    text_only = BeautifulSoup(html, 'html.parser').get_text()
    wc = len(text_only.split())
    cur = db.execute(
        'INSERT INTO articles (user_id, platform, title, keyword, html, word_count, anchor_text, link_url, published_url, status) '
        'VALUES (?,?,?,?,?,?,?,?,?,?)',
        (g.user['id'], platform, title, keyword, html, wc, anchor_text, link_url, url, status))
    article_id = cur.lastrowid
    if url:
        db.execute(
            'INSERT INTO tracked_links (user_id, article_id, platform, url, keyword, anchor_text, is_live) VALUES (?,?,?,?,?,?,1)',
            (g.user['id'], article_id, platform, url, keyword, anchor_text))
    db.commit()

# ─── Check Live ──────────────────────────────────────────────────────────────
@app.route('/api/check-live', methods=['POST'])
@login_required
def check_live():
    data = request.json or {}
    url = data.get('url', '')
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
        is_live = resp.status_code == 200
        db = get_db()
        db.execute('UPDATE tracked_links SET is_live=?, last_checked=CURRENT_TIMESTAMP WHERE url=? AND user_id=?',
                   (1 if is_live else 0, url, g.user['id']))
        db.commit()
        return jsonify({'live': is_live, 'status_code': resp.status_code, 'url': url})
    except Exception as e:
        return jsonify({'live': False, 'error': str(e), 'url': url})

# ─── Link Tracker ────────────────────────────────────────────────────────────
@app.route('/api/links', methods=['GET'])
@login_required
def get_links():
    db = get_db()
    rows = db.execute(
        'SELECT l.*, a.title as article_title FROM tracked_links l '
        'LEFT JOIN articles a ON l.article_id = a.id '
        'WHERE l.user_id=? ORDER BY l.created_at DESC',
        (g.user['id'],)).fetchall()
    return jsonify({'links': [dict(r) for r in rows]})

@app.route('/api/links', methods=['POST'])
@login_required
def add_link():
    data = request.json or {}
    url = (data.get('url') or '').strip()
    platform = (data.get('platform') or '').strip()
    keyword = (data.get('keyword') or '').strip()
    anchor_text = (data.get('anchor_text') or '').strip()
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    db = get_db()
    db.execute('INSERT INTO tracked_links (user_id, platform, url, anchor_text, keyword) VALUES (?,?,?,?,?)',
               (g.user['id'], platform, url, anchor_text, keyword))
    db.commit()
    return jsonify({'success': True}), 201

@app.route('/api/links/<int:lid>', methods=['DELETE'])
@login_required
def delete_link(lid):
    db = get_db()
    db.execute('DELETE FROM tracked_links WHERE id=? AND user_id=?', (lid, g.user['id']))
    db.commit()
    return jsonify({'success': True})

@app.route('/api/links/export', methods=['GET'])
@login_required
def export_links():
    db = get_db()
    rows = db.execute(
        'SELECT l.platform, l.url, l.keyword, l.anchor_text, l.is_live, l.last_checked, l.created_at, a.title as article_title '
        'FROM tracked_links l LEFT JOIN articles a ON l.article_id=a.id '
        'WHERE l.user_id=? ORDER BY l.created_at DESC', (g.user['id'],)).fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Platform', 'URL', 'Keyword', 'Anchor Text', 'Live', 'Last Checked', 'Created', 'Article Title'])
    for r in rows:
        writer.writerow([r['platform'], r['url'], r['keyword'], r['anchor_text'],
                         'Yes' if r['is_live'] else 'No', r['last_checked'] or '', r['created_at'], r['article_title'] or ''])
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment; filename=links_export.csv'})

# ─── Stats ───────────────────────────────────────────────────────────────────
@app.route('/api/stats', methods=['GET'])
@login_required
def get_stats():
    db = get_db()
    uid = g.user['id']
    total_links = db.execute('SELECT COUNT(*) c FROM tracked_links WHERE user_id=?', (uid,)).fetchone()['c']
    live_links = db.execute('SELECT COUNT(*) c FROM tracked_links WHERE user_id=? AND is_live=1', (uid,)).fetchone()['c']
    total_articles = db.execute('SELECT COUNT(*) c FROM articles WHERE user_id=?', (uid,)).fetchone()['c']
    platforms = db.execute('SELECT platform, COUNT(*) c FROM tracked_links WHERE user_id=? GROUP BY platform ORDER BY c DESC', (uid,)).fetchall()
    recent = db.execute(
        "SELECT DATE(created_at) d, COUNT(*) c FROM tracked_links WHERE user_id=? AND created_at >= DATE('now', '-30 days') GROUP BY d ORDER BY d",
        (uid,)).fetchall()
    return jsonify({
        'total_links': total_links, 'live_links': live_links, 'dead_links': total_links - live_links,
        'total_articles': total_articles,
        'by_platform': [dict(r) for r in platforms],
        'daily_activity': [dict(r) for r in recent],
    })

# ─── Articles ────────────────────────────────────────────────────────────────
@app.route('/api/articles', methods=['GET'])
@login_required
def get_articles():
    db = get_db()
    rows = db.execute(
        'SELECT id, platform, title, keyword, word_count, published_url, status, created_at '
        'FROM articles WHERE user_id=? ORDER BY created_at DESC', (g.user['id'],)).fetchall()
    return jsonify({'articles': [dict(r) for r in rows]})

# ─── Health ──────────────────────────────────────────────────────────────────
@app.route('/api/health')
def health():
    return jsonify({'status': 'ok', 'version': '2.1'})

# ─── Init & Run ──────────────────────────────────────────────────────────────
if __name__ == '__main__':
    init_db()
    print("🔗 Web 2.0 Link Builder SaaS v2.1 running on http://localhost:8083")
    app.run(host='0.0.0.0', port=8083, debug=False)
