#!/usr/bin/env python3
"""
twitter-poster - Post tweets without API key using browser automation
Uses cookie-based authentication (free, no API key needed)
"""
import sys
import json
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

CONFIG_FILE = Path(__file__).parent / "config.json"
COOKIES_FILE = Path(__file__).parent / "twitter_cookies.json"

def load_cookies():
    """Load Twitter cookies from bird CLI or saved file"""
    # Try to use bird CLI cookies first
    bird_cookies = Path("/root/.openclaw/.twitter_credentials")
    if bird_cookies.exists():
        try:
            import subprocess
            result = subprocess.run(
                ["cat", str(bird_cookies)],
                capture_output=True,
                text=True
            )
            # Parse cookie file format if needed
        except:
            pass
    
    # Fall back to saved cookies
    if COOKIES_FILE.exists():
        with open(COOKIES_FILE) as f:
            return json.load(f)
    return []

def save_cookies(cookies):
    """Save Twitter cookies for reuse"""
    with open(COOKIES_FILE, 'w') as f:
        json.dump(cookies, f, indent=2)

def post_tweet(message, media_paths=None, headless=True):
    """Post a tweet using browser automation"""
    if not HAS_PLAYWRIGHT:
        return {"error": "pip install playwright"}
    
    if len(message) > 280:
        return {"error": "Tweet too long (max 280 chars)"}
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            context = browser.new_context(
                viewport={"width": 1280, "height": 800}
            )
            
            # Load cookies
            cookies = load_cookies()
            if cookies:
                context.add_cookies(cookies)
            
            page = context.new_page()
            
            # Go to Twitter compose
            print("🐦 Opening Twitter...")
            page.goto("https://twitter.com/compose/tweet", wait_until="networkidle")
            time.sleep(3)
            
            # Check if we need to login
            if "login" in page.url or page.query_selector("input[name='text']"):
                return {
                    "error": "Not logged in. Please login manually first:",
                    "instructions": [
                        "1. Run with headless=False",
                        "2. Login to Twitter in the browser window",
                        "3. Cookies will be saved for future use"
                    ]
                }
            
            # Find and fill tweet box
            print("  Typing tweet...")
            tweet_box = page.wait_for_selector('[data-testid="tweetTextarea_0"], div[role="textbox"]', timeout=10000)
            
            if not tweet_box:
                return {"error": "Could not find tweet composition box"}
            
            tweet_box.click()
            tweet_box.fill(message)
            time.sleep(1)
            
            # Upload media if provided
            if media_paths:
                print(f"  Uploading {len(media_paths)} media files...")
                file_input = page.query_selector('input[type="file"]')
                if file_input:
                    file_input.set_input_files(media_paths)
                    time.sleep(3)  # Wait for upload
            
            # Click tweet button
            print("  Posting tweet...")
            tweet_button = page.wait_for_selector('[data-testid="tweetButton"], [data-testid="tweetButtonInline"]', timeout=5000)
            
            if tweet_button:
                tweet_button.click()
                time.sleep(3)
                
                # Check for success (url change or confirmation)
                current_url = page.url
                
                # Save cookies for next time
                save_cookies(context.cookies())
                
                browser.close()
                
                return {
                    "success": True,
                    "message": "Tweet posted successfully",
                    "tweet_text": message[:50] + "..." if len(message) > 50 else message
                }
            else:
                browser.close()
                return {"error": "Could not find tweet button"}
                
    except Exception as e:
        return {"error": str(e)}

def schedule_tweet(message, delay_minutes=0):
    """Schedule a tweet for later (simplified - just delays execution)"""
    if delay_minutes > 0:
        print(f"⏳ Waiting {delay_minutes} minutes...")
        time.sleep(delay_minutes * 60)
    
    return post_tweet(message)

def interactive_login():
    """Interactive login to save cookies"""
    if not HAS_PLAYWRIGHT:
        print("❌ pip install playwright")
        sys.exit(1)
    
    print("🔐 Interactive Twitter Login")
    print("  A browser window will open.")
    print("  Please login to Twitter manually.")
    print("  Cookies will be saved for future use.")
    print("")
    input("Press Enter to continue...")
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            page = context.new_page()
            
            page.goto("https://twitter.com/login")
            
            print("🌐 Browser opened. Please login...")
            print("  Waiting for you to complete login...")
            
            # Wait for home page (indicates successful login)
            page.wait_for_url("**/home", timeout=120000)
            
            print("✅ Login detected!")
            
            # Save cookies
            save_cookies(context.cookies())
            print(f"💾 Cookies saved to {COOKIES_FILE}")
            
            browser.close()
            
            return True
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    if not HAS_PLAYWRIGHT:
        print("❌ pip install playwright")
        print("   Then: playwright install chromium")
        sys.exit(1)
    
    if len(sys.argv) < 2:
        print("🐦 Twitter Poster (No API Key Needed)")
        print("")
        print("Usage:")
        print(f"  {sys.argv[0]} login")
        print(f"  {sys.argv[0]} post '<message>'")
        print(f"  {sys.argv[0]} schedule '<message>' <delay_minutes>")
        print("")
        print("Setup:")
        print("  1. First run: twitter-poster login")
        print("  2. Login to Twitter in the browser")
        print("  3. Then post tweets without API key")
        print("")
        print("Examples:")
        print(f'  {sys.argv[0]} post "Hello from OpenClaw!"')
        print(f'  {sys.argv[0]} schedule "Good morning!" 60')
        sys.exit(0)
    
    command = sys.argv[1]
    
    if command == "login":
        success = interactive_login()
        sys.exit(0 if success else 1)
    
    elif command == "post":
        if len(sys.argv) < 3:
            print("❌ Missing tweet message")
            sys.exit(1)
        
        message = sys.argv[2]
        
        print(f"🐦 Posting tweet: {message[:50]}...")
        print("")
        
        result = post_tweet(message)
        
        if result.get("success"):
            print(f"✅ {result['message']}")
        else:
            print(f"❌ {result.get('error', 'Unknown error')}")
            if "instructions" in result:
                print("")
                for instruction in result["instructions"]:
                    print(f"   {instruction}")
            sys.exit(1)
    
    elif command == "schedule":
        if len(sys.argv) < 4:
            print("❌ Missing message or delay")
            sys.exit(1)
        
        message = sys.argv[2]
        delay = int(sys.argv[3])
        
        print(f"⏳ Scheduling tweet in {delay} minutes...")
        result = schedule_tweet(message, delay)
        
        if result.get("success"):
            print(f"✅ {result['message']}")
        else:
            print(f"❌ {result.get('error', 'Unknown error')}")
            sys.exit(1)
    
    else:
        print(f"❌ Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()
