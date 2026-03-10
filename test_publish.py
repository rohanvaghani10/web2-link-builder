#!/usr/bin/env python3
"""Test publishing to multiple platforms."""

from publisher import publish_article

# Sample blog content
TITLE = "The Future of AI-Powered Marketing in 2026"
HTML_CONTENT = """
<h2>Introduction</h2>
<p>The landscape of digital marketing is undergoing a revolutionary transformation, driven by advances in artificial intelligence and machine learning. As we move through 2026, businesses are discovering new ways to connect with their audiences through intelligent automation and personalized experiences.</p>

<h2>The Rise of Predictive Analytics</h2>
<p>AI-powered predictive analytics has become the cornerstone of successful marketing strategies. Marketers can now forecast consumer behavior with unprecedented accuracy, allowing for proactive campaign adjustments rather than reactive responses.</p>

<h2>Personalization at Scale</h2>
<p>One of the most significant developments is the ability to deliver truly personalized content to millions of users simultaneously. Advanced algorithms analyze user behavior, preferences, and engagement patterns to create unique experiences for each individual.</p>

<h2>Key Benefits of AI Marketing</h2>
<ul>
<li>Improved customer targeting and segmentation</li>
<li>Real-time campaign optimization</li>
<li>Automated content creation and curation</li>
<li>Enhanced customer journey mapping</li>
<li>Predictive lead scoring</li>
</ul>

<h2>Conclusion</h2>
<p>The integration of AI into marketing workflows isn't just a trend—it's becoming essential for competitive advantage. Companies that embrace these technologies early are seeing significant returns on their investment through increased engagement, higher conversion rates, and improved customer loyalty.</p>
"""

# Credentials
EMAIL = "ziratest208@gmail.com"
PASSWORD = "Nextbase@123"

# Test platforms
platforms = [
    ("Telegraph", "", ""),  # No credentials needed
    ("Blogger", EMAIL, PASSWORD),
    ("Medium", EMAIL, PASSWORD),
    ("WordPress", EMAIL, PASSWORD),
    ("Tumblr", EMAIL, PASSWORD),
    ("LinkedIn", EMAIL, PASSWORD),
]

print("=" * 60)
print("Testing Web2 Link Builder Publisher")
print("=" * 60)

results = []

for platform, login_id, login_pass in platforms:
    print(f"\n📝 Publishing to {platform}...")
    print("-" * 40)
    
    result = publish_article(platform, TITLE, HTML_CONTENT, login_id, login_pass)
    
    if result.get('success'):
        print(f"✅ SUCCESS!")
        print(f"   URL: {result.get('url', 'N/A')}")
        if result.get('note'):
            print(f"   Note: {result.get('note')}")
        results.append((platform, True, result.get('url'), ""))
    else:
        print(f"❌ FAILED")
        print(f"   Error: {result.get('error', 'Unknown error')}")
        results.append((platform, False, "", result.get('error', 'Unknown')))

print("\n" + "=" * 60)
print("PUBLISHING SUMMARY")
print("=" * 60)

for platform, success, url, error in results:
    status = "✅" if success else "❌"
    print(f"{status} {platform}")
    if success:
        print(f"   URL: {url}")
    else:
        print(f"   Error: {error}")

print("\n" + "=" * 60)
