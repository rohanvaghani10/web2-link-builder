#!/usr/bin/env python3
"""Test publishing with provided credentials."""

from publisher import publish_article

# Article content
TITLE = "Digital Marketing Trends 2026: What You Need to Know"
HTML_CONTENT = """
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

# Your credentials
EMAIL = "ziratest208@gmail.com"
PASSWORD = "Nextbase@123"

print("="*60)
print("Testing with provided credentials")
print(f"Email: {EMAIL}")
print("="*60)

# Test Telegraph (always works)
print("\n1. Testing Telegraph (no credentials)...")
result = publish_article("telegraph", TITLE, HTML_CONTENT)
print(f"   {'✅ SUCCESS' if result['success'] else '❌ FAILED'}")
if result['success']:
    print(f"   URL: {result['url']}")

# Test Blogger with provided credentials
print("\n2. Testing Blogger (with provided Google credentials)...")
print("   Note: This may fail if 2FA is enabled or account needs verification")
result = publish_article("blogger", TITLE, HTML_CONTENT, EMAIL, PASSWORD)
print(f"   {'✅ SUCCESS' if result['success'] else '❌ FAILED'}")
if result['success']:
    print(f"   URL: {result['url']}")
else:
    print(f"   Error: {result.get('error', 'Unknown')}")
    print("   \n   Troubleshooting:")
    print("   - Ensure this Google account has a Blogger blog created")
    print("   - Try disabling 2FA temporarily")
    print("   - Check if account needs security verification")

print("\n" + "="*60)
