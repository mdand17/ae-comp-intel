import os
import feedparser
import requests
import sqlite3
import socket
from datetime import datetime, timedelta
from dateutil import parser as dateparser
from dotenv import load_dotenv

load_dotenv()

NEWS_API_KEY = os.getenv("NEWS_API_KEY")

RSS_FEEDS = [
    {"url": "https://adage.com/rss/all", "source": "AdAge"},
    {"url": "https://www.marketingdive.com/feeds/news/", "source": "MarketingDive"},
    {"url": "https://www.prnewswire.com/rss/news-releases-list.rss", "source": "PRNewswire"},
    {"url": "https://www.adweek.com/feed/", "source": "Adweek"},
    {"url": "https://digiday.com/feed/", "source": "Digiday"},
    {"url": "https://www.thedrum.com/rss", "source": "The Drum"},
    {"url": "https://www.mediapost.com/rss/", "source": "MediaPost"},
    {"url": "https://www.retaildive.com/feeds/news/", "source": "RetailDive"},
]

KEYWORDS = [
    "marketing mix", "MMM", "media mix",
    "marketing analytics", "retail media", "price elasticity",
    "predictive analytics", "measurement",
    "Analytic Partners", "Fractal", "NielsenIQ", "Circana", "Kantar", "Ipsos",
    "synthetic audience", "attribution", "incrementality",
    "marketing effectiveness", "CPG", "consumer goods",
    "advertising analytics", "media planning", "marketing ROI",
    "data analytics", "audience analytics", "campaign measurement"
]

NEWSAPI_QUERIES = [
    "NielsenIQ",
    "Circana analytics",
    "Kantar research",
    "Ipsos analytics",
    "retail media analytics",
    "marketing measurement",
    "media mix model",
    "CPG analytics",
    "Analytic Partners",
    "marketing analytics platform",
    "McKinsey CPG consumer analytics",
    "Bain consumer goods strategy",
    "BCG marketing effectiveness",
    "Deloitte CMO analytics",
    "Forrester marketing measurement",
]

def get_db():
    return sqlite3.connect('competitive_intel.db')

def is_duplicate(url, title, conn):
    c = conn.cursor()
    c.execute("SELECT id FROM signals WHERE url = ?", (url,))
    if c.fetchone():
        return True
    c.execute("SELECT id FROM signals WHERE title = ?", (title,))
    if c.fetchone():
        return True
    return False

BLOCKED_DOMAINS = [
    "r-bloggers.com",
    "naftemporiki.gr"
]

def is_blocked(url):
    return any(domain in url.lower() for domain in BLOCKED_DOMAINS)

def is_relevant(text, url=""):
    if is_blocked(url):
        return False
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in KEYWORDS)

def fetch_rss():
    articles = []
    socket.setdefaulttimeout(10)
    for feed in RSS_FEEDS:
        print(f"Fetching {feed['source']}...")
        try:
            d = feedparser.parse(
                feed['url'],
                request_headers={'User-Agent': 'Mozilla/5.0'}
            )
            count = 0
            for entry in d.entries:
                title = entry.get('title', '')
                url = entry.get('link', '')
                summary = entry.get('summary', '')
                published = entry.get('published', str(datetime.now()))
                try:
                    published = str(dateparser.parse(published))
                except:
                    published = str(datetime.now())
                full_text = f"{title} {summary}"
                if is_relevant(full_text, url):
                    articles.append({
                        'title': title,
                        'url': url,
                        'source': feed['source'],
                        'published_date': published,
                        'raw_text': full_text
                    })
                    count += 1
            print(f"  {feed['source']}: found {count} relevant articles")
        except Exception as e:
            print(f"  {feed['source']} failed: {e}")
    return articles

def fetch_newsapi():
    articles = []
    week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
    for query in NEWSAPI_QUERIES:
        print(f"Fetching NewsAPI: {query}...")
        try:
            url = "https://newsapi.org/v2/everything"
            params = {
                'q': query,
                'from': week_ago,
                'sortBy': 'relevancy',
                'language': 'en',
                'apiKey': NEWS_API_KEY
            }
            r = requests.get(url, params=params, timeout=10)
            data = r.json()
            if data.get('status') == 'ok':
                for article in data.get('articles', []):
                    title = article.get('title', '')
                    url = article.get('url', '')
                    description = article.get('description', '')
                    published = article.get('publishedAt', str(datetime.now()))
                    full_text = f"{title} {description}"
                    if is_relevant(full_text, url):
                        articles.append({
                            'title': title,
                            'url': url,
                            'source': article.get('source', {}).get('name', 'NewsAPI'),
                            'published_date': published,
                            'raw_text': full_text
                        })
            else:
                print(f"  NewsAPI error: {data.get('message', 'unknown error')}")
        except Exception as e:
            print(f"  NewsAPI query '{query}' failed: {e}")
    return articles

def save_articles(articles):
    conn = get_db()
    saved = 0
    skipped = 0
    for article in articles:
        if not article['url'] or not article['title']:
            continue
        if is_duplicate(article['url'], article['title'], conn):
            skipped += 1
            continue
        try:
            c = conn.cursor()
            c.execute('''
                INSERT INTO signals (title, url, source, published_date, raw_text)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                article['title'],
                article['url'],
                article['source'],
                article['published_date'],
                article['raw_text']
            ))
            conn.commit()
            saved += 1
        except Exception as e:
            print(f"Error saving article: {e}")
    conn.close()
    print(f"\nDone. Saved {saved} new articles, skipped {skipped} duplicates.")

if __name__ == "__main__":
    print("Starting ingestion...")
    rss_articles = fetch_rss()
    news_articles = fetch_newsapi()
    all_articles = rss_articles + news_articles
    print(f"\nFound {len(all_articles)} relevant articles total.")
    save_articles(all_articles)
