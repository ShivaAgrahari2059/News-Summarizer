import requests
from bs4 import BeautifulSoup
from newspaper import Article, Config
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

# --- Configuration ---
SITES_FILE = "sites.txt"
LANG = 'ne'  # Nepali
MAX_WORKERS = 10  # Number of parallel threads

# Setup a User-Agent to avoid getting blocked
user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36'
config = Config()
config.browser_user_agent = user_agent
config.request_timeout = 10

def get_sites():
    try:
        with open(SITES_FILE, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"Error: {SITES_FILE} not found.")
        return []

def process_article(link, time_window):
    """Downloads and parses a single article."""
    try:
        article = Article(link, config=config, language=LANG)
        article.download()
        article.parse()

        # Handle potential None or timezone issues in publish_date
        pub_date = article.publish_date
        if pub_date:
            # Ensure pub_date is timezone-aware if time_window is
            if pub_date.tzinfo is None:
                pub_date = pub_date.replace(tzinfo=timezone.utc)
            
            if pub_date < time_window:
                return None

        return {
            "title": article.title,
            "link": link,
            "text": article.text,
            "publish_date": pub_date
        }
    except Exception:
        return None

def scrape_site(site_url):
    """Extracts links from homepage and processes them in parallel."""
    articles_data = []
    time_window = datetime.now(timezone.utc) - timedelta(days=1)
    
    try:
        response = requests.get(site_url, headers={'User-Agent': user_agent}, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        # Extract unique, absolute links that likely point to articles
        links = set()
        for a in soup.find_all('a', href=True):
            href = a['href']
            if href.startswith('/'):  # Convert relative to absolute
                href = site_url.rstrip('/') + href
            
            # Simple heuristic: ignore common non-article pages
            if site_url in href and not any(x in href for x in ['/category/', '/tag/', '/author/']):
                links.add(href)

        print(f"Checking {len(links)} potential links from {site_url}...")

        # Use ThreadPoolExecutor to speed up the downloading/parsing
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            results = list(executor.map(lambda l: process_article(l, time_window), links))
            
        # Filter out None results
        articles_data = [r for r in results if r is not None]
        
    except Exception as e:
        print(f"Error accessing {site_url}: {e}")
    
    return articles_data

def main():
    sites = get_sites()
    all_articles = []

    for site in sites:
        print(f"--- Starting: {site} ---")
        site_articles = scrape_site(site)
        all_articles.extend(site_articles)
        print(f"Found {len(site_articles)} recent articles.\n")

    print(f"Total Collected: {len(all_articles)} articles in past 24 hrs.")

    # Show results
    for art in all_articles[:3]:
        print(f"\nTitle: {art['title']}\nLink: {art['link']}\nDate: {art['publish_date']}")
        print(f"Excerpt: {art['text'][:150]}...")

if __name__ == "__main__":
    main()