# Web2 Link Builder - Setup & Usage Guide

## 🚀 Quick Start

### 1. Installation

```bash
# Install Python dependencies
pip install -r requirements.txt playwright

# Install browser dependencies (Linux only)
playwright install chromium
playwright install-deps chromium
```

### 2. Publishing Platforms

#### ✅ Telegraph (API - No Auth Required)
- **Status**: Works perfectly
- **Credentials**: None needed
- **Result**: Instant anonymous publishing

#### ⚠️ Blogger (Browser Automation)
- **Status**: Requires valid Google account with Blogger enabled
- **Credentials**: Google email + password
- **Notes**: May require 2FA disable or app-specific password

#### ⚠️ Medium (Browser Automation)
- **Status**: Requires Medium account
- **Credentials**: Medium email + password OR Google OAuth
- **Notes**: Medium uses magic links; API token recommended

#### ⚠️ WordPress.com (Browser Automation)
- **Status**: Requires WordPress.com account
- **Credentials**: WordPress.com email + password
- **Notes**: Free plan has limitations

#### ⚠️ Tumblr (Browser Automation)
- **Status**: Requires Tumblr account
- **Credentials**: Tumblr email + password
- **Notes**: Yahoo/Oath login supported

#### ⚠️ LinkedIn (Browser Automation)
- **Status**: Requires LinkedIn account
- **Credentials**: LinkedIn email + password
- **Notes**: Often requires verification; API recommended

#### ⚠️ Bloglovin (Browser Automation)
- **Status**: Requires Bloglovin account
- **Credentials**: Bloglovin email + password

## 📋 Usage

### Basic Test
```bash
python3 test_publish.py
```

### Multi-Platform Publisher
```bash
python3 multi_platform_publisher.py
```

### Use in Your Code
```python
from publisher import publish_article

# Telegraph (no credentials needed)
result = publish_article('telegraph', 'My Title', '<h1>Content</h1>')

# Blogger (with Google credentials)
result = publish_article(
    'blogger', 
    'My Title', 
    '<h1>Content</h1>',
    'your@gmail.com',
    'your_password'
)
```

## 🔧 Troubleshooting

### Browser Automation Issues

**Error**: `libnspr4.so: cannot open shared object file`
**Fix**: Run `playwright install-deps chromium`

**Error**: `Timeout 30000ms exceeded` on login
**Causes**:
- Invalid credentials
- 2FA/verification required
- Account doesn't exist on platform

**Error**: `Google login failed - may require 2FA`
**Fix**: 
1. Use app-specific password
2. Temporarily disable 2FA for automation
3. Use OAuth/API tokens instead

### Platform-Specific Tips

**Blogger**:
- Create a blog at https://blogger.com first
- Ensure Google account has Blogger enabled
- Consider using Blogger API with OAuth instead

**Medium**:
- Get API token from https://medium.com/me/settings/security
- Use token as "credential" in format: `user_id:api_token`

**WordPress**:
- Use Application Passwords for automation
- Go to Profile → Application Passwords

## 📊 Publishing Results

The tool generates a JSON report after publishing:
```json
{
  "total": 7,
  "successful": 1,
  "failed": 6,
  "success_rate": "14.3%",
  "details": [...]
}
```

## 🔒 Security Notes

- Credentials are used for browser automation only
- No credentials are stored (unless using the web UI with DB)
- Telegraph publishing is anonymous
- Consider using API tokens instead of passwords where available

## 🛠️ Improvements Made

1. ✅ Installed all dependencies
2. ✅ Fixed Playwright browser dependencies
3. ✅ Created multi-platform publisher script
4. ✅ Added error handling and reporting
5. ✅ Documented platform requirements

## 📁 Files

- `publisher.py` - Core publishing module
- `server.py` - Flask web API
- `test_publish.py` - Simple test script
- `multi_platform_publisher.py` - Advanced multi-platform publisher
