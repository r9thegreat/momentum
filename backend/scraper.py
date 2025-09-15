import time
import json
import tempfile
from urllib.parse import quote_plus
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
import sys

def scrape_news_topic(search_query, output_filename, pages=10):
    """
    Scrapes multiple pages of headlines, links, and snippets from Google News and saves to JSON.
    """
    print(f"--- Starting scrape for query: '{search_query}' ---")
    # --- THIS IS THE UPDATED BROWSER SETUP ---
    service = Service()
    options = Options()

    # --- ADD THESE TWO LINES ---
    user_data_dir = tempfile.mkdtemp()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    # --- END ADDITION ---

    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    
    # Pass both the service and options to the driver
    driver = webdriver.Chrome(service=service, options=options)
    # --- END OF UPDATES ---

    try:
        driver.set_page_load_timeout(60)
        formatted_query = quote_plus(search_query)
        search_url = f"https://news.google.com/search?q={formatted_query}&hl=en-IN&gl=IN&ceid=IN:en"

        print(f"Navigating to: {search_url}")
        driver.get(search_url)

        print(f"\nScrolling to load articles for {pages} 'pages'...")
        # Scroll multiple times to load enough articles
        for i in range(pages * 2): # Scroll more to ensure we get enough unique articles
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1) # Wait for content to load

        articles = driver.find_elements(By.TAG_NAME, "article")
        print(f"Found {len(articles)} article containers.")

        scraped_data = []
        for article in articles:
            try:
                headline_tag = article.find_element(By.TAG_NAME, "h4")
                headline = headline_tag.text

                link_tag = headline_tag.find_element(By.XPATH, "./..") # The parent is the link
                link = link_tag.get_attribute('href')

                if headline and link:
                    scraped_data.append({"title": headline, "link": link})
            except Exception:
                continue
        
        # Limit to the exact number of articles we need (10 pages * 5 articles/page)
        scraped_data = scraped_data[:pages * 5]

        # Save as JSON
        with open(output_filename, 'w', encoding='utf-8') as f:
            json.dump(scraped_data, f, ensure_ascii=False, indent=4)

        print(f"\n🚀 Success! Scraped {len(scraped_data)} articles to {output_filename}.")

    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        driver.quit()

# --- How to Run the Scraper ---
if __name__ == "__main__":
    # Check if a market title was provided as an argument
    if len(sys.argv) > 1:
        market_title = sys.argv[1]
    else:
        # Default to a test query if no argument is given
        market_title = "Global Economy"
        print("Usage: python scraper.py \"<Market Title>\"")
        print(f"No market title provided. Using default: '{market_title}'")

    print(f"\n--- Scraping for '{market_title}' ---")
    safe_filename = "".join(c for c in market_title if c.isalnum() or c in (' ', '_')).rstrip().replace(' ', '_').lower()
    output_path = f"data/{safe_filename}_news.json"
    
    # Scrape for the specified market title
    scrape_news_topic(market_title, output_path)