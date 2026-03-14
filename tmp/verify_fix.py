
# tmp/verify_fix.py
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

import feedparser
from collectors.webpage_collector import _parse_scraper_result
from storage.models import SourceConfig
from utils.logger import setup_logging

setup_logging()

def test_rss():
    print("\n--- Testing RSS Feeds ---")
    urls = [
        "https://blog.langchain.com/rss/",
        "https://venturebeat.com/category/ai/feed"
    ]
    for url in urls:
        print(f"Fetching {url}...")
        feed = feedparser.parse(url)
        if feed.entries:
            print(f"SUCCESS: Found {len(feed.entries)} entries for {url}")
        else:
            print(f"FAILURE: No entries found for {url}. Bozo: {feed.get('bozo')}, Exception: {feed.get('bozo_exception')}")

def test_web_extraction():
    print("\n--- Testing Web Extraction Wrapper Fix ---")
    # Mock data with "content" key
    mock_result = {
        "content": [
            {"title": "Test Update", "date": "2026-03-10", "summary": "This is a test."}
        ]
    }
    source = SourceConfig(
        source_name="Test Source",
        source_type="webpage",
        url="https://test.com",
        default_category="Test",
        enabled=True
    )
    
    items = _parse_scraper_result(mock_result, source, max_items=10)
    if len(items) == 1 and items[0]['title'] == "Test Update":
        print("SUCCESS: Web extraction correctly unwrapped 'content' key.")
    else:
        print(f"FAILURE: Web extraction failed. Items: {items}")

def test_date_parsing():
    print("\n--- Testing Date Parsing & Filtering ---")
    from utils.helpers import parse_date_to_iso, is_within_days
    
    dates = [
        "Feb 17, 2026",
        "March 10, 2026",
        "2026-03-09T12:00:00Z",
        "Invalid Date"
    ]
    
    for d in dates:
        iso = parse_date_to_iso(d)
        within = is_within_days(iso, days=4)
        print(f"Raw: {d:15} | ISO: {str(iso):25} | Within 4d: {within}")

if __name__ == "__main__":
    test_rss()
    test_web_extraction()
    test_date_parsing()
