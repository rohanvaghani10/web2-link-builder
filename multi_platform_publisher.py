#!/usr/bin/env python3
"""
Multi-Platform Blog Publisher - Web2 Link Builder
Uses Telegraph API (no auth) + Browser automation for other platforms
"""

import json
import time
from publisher import publish_article

class MultiPlatformPublisher:
    """Publish articles to multiple Web 2.0 platforms."""
    
    def __init__(self):
        self.results = []
    
    def publish(self, title, html_content, platform_credentials):
        """
        Publish to multiple platforms.
        
        platform_credentials format:
        {
            'telegraph': {'enabled': True},  # No credentials needed
            'blogger': {'email': '...@gmail.com', 'password': '...'},
            'medium': {'email': '...', 'password': '...'},
            'wordpress': {'email': '...', 'password': '...'},
            'tumblr': {'email': '...', 'password': '...'},
            'linkedin': {'email': '...', 'password': '...'},
            'bloglovin': {'email': '...', 'password': '...'},
        }
        """
        self.results = []
        
        for platform, creds in platform_credentials.items():
            if not creds.get('enabled', True):
                continue
                
            print(f"\n{'='*50}")
            print(f"📝 Publishing to {platform.upper()}")
            print('='*50)
            
            login_id = creds.get('email', '')
            login_pass = creds.get('password', '')
            
            try:
                result = publish_article(platform, title, html_content, login_id, login_pass)
                
                if result.get('success'):
                    print(f"✅ SUCCESS!")
                    print(f"   URL: {result.get('url', 'N/A')}")
                    if result.get('note'):
                        print(f"   Note: {result.get('note')}")
                    self.results.append({
                        'platform': platform,
                        'success': True,
                        'url': result.get('url'),
                        'note': result.get('note', '')
                    })
                else:
                    error = result.get('error', 'Unknown error')
                    print(f"❌ FAILED: {error}")
                    self.results.append({
                        'platform': platform,
                        'success': False,
                        'error': error
                    })
                    
            except Exception as e:
                print(f"❌ EXCEPTION: {str(e)}")
                self.results.append({
                    'platform': platform,
                    'success': False,
                    'error': str(e)
                })
            
            # Rate limiting between platforms
            time.sleep(2)
        
        return self.results
    
    def get_summary(self):
        """Get publishing summary."""
        successful = [r for r in self.results if r['success']]
        failed = [r for r in self.results if not r['success']]
        
        return {
            'total': len(self.results),
            'successful': len(successful),
            'failed': len(failed),
            'success_rate': f"{len(successful)/len(self.results)*100:.1f}%" if self.results else "0%",
            'details': self.results
        }
    
    def print_report(self):
        """Print formatted report."""
        summary = self.get_summary()
        
        print("\n" + "="*60)
        print("📊 PUBLISHING REPORT")
        print("="*60)
        print(f"Total Platforms: {summary['total']}")
        print(f"Successful: {summary['successful']} ✅")
        print(f"Failed: {summary['failed']} ❌")
        print(f"Success Rate: {summary['success_rate']}")
        print("-"*60)
        
        for result in self.results:
            status = "✅" if result['success'] else "❌"
            print(f"\n{status} {result['platform'].upper()}")
            if result['success']:
                print(f"   URL: {result['url']}")
                if result.get('note'):
                    print(f"   Note: {result['note']}")
            else:
                print(f"   Error: {result['error']}")
        
        print("\n" + "="*60)


def generate_sample_article(keyword="AI Marketing"):
    """Generate a sample SEO-optimized article."""
    title = f"The Future of {keyword}: Complete Guide 2026"
    
    html = f"""
<h2>Introduction</h2>
<p>The landscape of digital marketing is undergoing a revolutionary transformation, driven by advances in artificial intelligence and machine learning. As we move through 2026, businesses are discovering new ways to connect with their audiences through intelligent automation and personalized experiences.</p>

<h2>Understanding {keyword}</h2>
<p>{keyword} represents a paradigm shift in how businesses approach customer engagement. By leveraging AI technologies, companies can now analyze vast amounts of data to predict consumer behavior and deliver highly targeted content.</p>

<h2>Key Benefits</h2>
<ul>
<li>Improved customer targeting and segmentation</li>
<li>Real-time campaign optimization</li>
<li>Automated content creation and curation</li>
<li>Enhanced customer journey mapping</li>
<li>Predictive lead scoring</li>
</ul>

<h2>Implementation Strategies</h2>
<p>Successful implementation of {keyword} requires a strategic approach. Start by identifying your key performance indicators and gradually integrate AI tools into your existing workflow. Focus on areas where automation can provide the most immediate impact.</p>

<h2>Case Studies</h2>
<p>Leading companies across various industries have reported significant improvements in engagement metrics after adopting {keyword} strategies. These success stories demonstrate the tangible benefits of AI-powered marketing automation.</p>

<h2>Future Trends</h2>
<p>Looking ahead, we can expect even more sophisticated AI applications in marketing. From hyper-personalization to predictive customer service, the possibilities are expanding rapidly.</p>

<h2>Conclusion</h2>
<p>The integration of AI into marketing workflows isn't just a trend—it's becoming essential for competitive advantage. Companies that embrace these technologies early are seeing significant returns on their investment through increased engagement, higher conversion rates, and improved customer loyalty.</p>

<p><strong>Ready to transform your marketing strategy?</strong> Start exploring {keyword} solutions today and stay ahead of the competition.</p>
"""
    return title, html


def main():
    """Main execution function."""
    # Configuration - Update with your credentials
    PLATFORM_CREDS = {
        'telegraph': {'enabled': True},  # No credentials needed
        
        # Uncomment and fill in credentials for platforms you want to use:
        # 'blogger': {
        #     'enabled': False,
        #     'email': 'your@gmail.com',
        #     'password': 'your_password'
        # },
        # 'medium': {
        #     'enabled': False,
        #     'email': 'your@email.com',
        #     'password': 'your_password'
        # },
        # 'wordpress': {
        #     'enabled': False,
        #     'email': 'your@email.com',
        #     'password': 'your_password'
        # },
        # 'tumblr': {
        #     'enabled': False,
        #     'email': 'your@email.com',
        #     'password': 'your_password'
        # },
        # 'linkedin': {
        #     'enabled': False,
        #     'email': 'your@email.com',
        #     'password': 'your_password'
        # },
        # 'bloglovin': {
        #     'enabled': False,
        #     'email': 'your@email.com',
        #     'password': 'your_password'
        # },
    }
    
    # Generate or use custom content
    keyword = "AI-Powered Marketing"
    title, html_content = generate_sample_article(keyword)
    
    print("="*60)
    print("🚀 WEB2 LINK BUILDER - Multi-Platform Publisher")
    print("="*60)
    print(f"\nArticle Title: {title}")
    print(f"Keyword: {keyword}")
    
    # Publish
    publisher = MultiPlatformPublisher()
    publisher.publish(title, html_content, PLATFORM_CREDS)
    
    # Print report
    publisher.print_report()
    
    # Save results to file
    summary = publisher.get_summary()
    with open('publish_results.json', 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"\n💾 Results saved to publish_results.json")
    
    return summary


if __name__ == "__main__":
    main()
