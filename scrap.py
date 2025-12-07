import concurrent.futures
import re
import time
from markdownify import markdownify as md
import os
import requests
from urllib.parse import urlencode, urljoin, urlparse
from bs4 import BeautifulSoup
import uuid
from datetime import datetime, timedelta
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def sanitize_filename(name):
    # Replace common problematic whitespace
    name = name.replace('\xa0', ' ').strip()
    # Replace invalid characters with underscore
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    # Optional: collapse multiple underscores/spaces
    name = re.sub(r'_+', '_', name)
    # Remove leading/trailing dots or spaces (to be extra safe)
    name = name.strip('. ')
    name = name.replace(" ", "_").replace("\r", '_').replace("\n", '_')
    # Fallback if empty
    if not name:
        name = "unnamed"
    return name

def generate_date_strings(start_str, end_str, fmt="%d.%m.%Y"):
    """
    Generate a list of date strings between start and end dates (inclusive).
    
    Args:
        start_str (str): Start date in 'DD.MM.YYYY' format.
        end_str (str): End date in 'DD.MM.YYYY' format.
        fmt (str): Date format (default: '%d.%m.%Y').

    Returns:
        List[str]: List of date strings in specified format.
    """
    start = datetime.strptime(start_str, fmt)
    end = datetime.strptime(end_str, fmt)
    
    if start > end:
        raise ValueError("Start date must be on or before end date.")
    
    date_list = []
    current = start
    while current <= end:
        date_list.append(current.strftime(fmt))
        current += timedelta(days=1)
    
    return date_list


def build_belta_url(**kwargs):
    params = {
        "query": kwargs.get("query", ""),
        "phrase": kwargs.get("phrase", ""),
        "any_of_words": kwargs.get("any_of_words", ""),
        "none_of_words": kwargs.get("none_of_words", ""),
        "group": kwargs.get("group", 0),
        "period": "period" if (kwargs.get("from_day") or kwargs.get("to_day")) else "",
        "from_day": kwargs.get("from_day", ""),
        "to_day": kwargs.get("to_day", ""),
        "sort_by": kwargs.get("sort_by", "desc")
    }
    params = {k: v for k, v in params.items() if v != ""}
    return "https://belta.by/search/getExtendedResults/?" + urlencode(params)



def get_pages_links(search_url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        response = requests.get(search_url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        pages_container = soup.find('div', class_='pages_inner')
        page_links = []
        if pages_container:
            links_tags = pages_container.find_all('a')
            # logger.debug(pages_container)
            for item in links_tags:
                page_links.append("http://belta.by" + str(item['href']))
        
        # for item in links_container:
        #     a_tag = item.find('a', href=True)
        #     if a_tag:
        #         links_extracted.append(a_tag['href'])
        
        # logger.debug(*page_links, sep="\n")
        logger.info(f"Total pages found: {len(page_links)}")
        return page_links
        # logger.debug(type(links), links, sep="\n")

    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return []
    

def fetch_all_article_links(page_urls, max_workers=10):
    """
    Fetch article links from multiple pages in parallel.
    
    Args:
        page_urls (list): List of page URLs to scrape.
        max_workers (int): Max number of concurrent threads.
        save_html (bool): Whether to save raw HTML files.
    
    Returns:
        list: Combined list of all article URLs (with duplicates).
    """
    all_links = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_url = {
            executor.submit(get_article_links, url): url 
            for url in page_urls
        }

        # Collect results
        for future in concurrent.futures.as_completed(future_to_url):
            url = future_to_url[future]
            try:
                links = future.result()
                all_links.extend(links)
            except Exception as e:
                logger.error(f"Unhandled exception for {url}: {e}")

    logger.info(f"Total article links collected: {len(all_links)}")
    return all_links
    
    
def get_article_links(page_url):
    # logger.debug(f"⚠️ Getting {page_url}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        response = requests.get(page_url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        articles_links = set()
        links = soup.find_all('a', class_="rubric_item_title", href=True)
        for link in links:
            if link:
                articles_links.add(link['href'])
        logger.info(f"Articles found for page {len(articles_links)}")
        return list(articles_links)

    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return []



def download_image(img_url, base_url, save_dir="images"):
    full_url = urljoin(base_url, img_url)
    os.makedirs(save_dir, exist_ok=True)
    
    try:
        img_data = requests.get(full_url, timeout=10).content
        img_name = str(uuid.uuid4()) + os.path.splitext(urlparse(full_url).path or ".jpg")[1]
        img_path = os.path.join(save_dir, img_name)
        with open(img_path, "wb") as f:
            f.write(img_data)
        return os.path.join(save_dir, img_name)
    except Exception as e:
        logger.error(f"Failed to download {img_url}: {e}")
        return None

def html_to_markdown_with_local_images(html_str: str, base_url: str, md_img_dir: str = "images") -> str:
    os.makedirs(md_img_dir, exist_ok=True)
    # Parse the HTML string
    soup = BeautifulSoup(html_str, 'html.parser')
    
    # Download and replace images
    for img in soup.find_all('img'):
        src = str(img.get('src'))
        if not src:
            continue
        
        full_url = urljoin(base_url, src.strip())
        if not full_url.startswith(('http://', 'https://')):
            continue  # skip invalid URLs

        try:
            img_data = requests.get(full_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10).content
            os.makedirs(md_img_dir, exist_ok=True)
            
            ext = os.path.splitext(full_url.split('?')[0].split('/')[-1])[1] or '.jpg'
            filename = f"{uuid.uuid4().hex}{ext}"
            img_path = os.path.join(md_img_dir, filename)
            with open(img_path, 'wb') as f:
                f.write(img_data)
            
            # Replace src with relative path
            img['src'] = os.path.join(md_img_dir, filename)
            
        except Exception as e:
            logger.warning(f"⚠️ Failed to download image {full_url}: {e}")

    # Convert to Markdown
    return md(str(soup), heading_style="ATX")



def save_page_content(url, folder):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        # with open("page.html", "w", encoding="utf-8") as f:
        #     f.write(response.text)
        title = soup.find('title')
        title = sanitize_filename(str(title.contents[0])) if title else f"no_title_{uuid.uuid1()}"
        content = soup.find('div', class_="text_block")
        if content:
            mark_down_content = md(str(content), heading_style="ATX")
            with open(f"{folder}/{title}.md", "w", encoding="utf-8") as f:
                f.write(mark_down_content)

    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return []




def download_all_from_period(from_day="01.12.2024", to_day="01.12.2024", worker_count=10, worker_timeout=0.0):
    url = build_belta_url(from_day=from_day, to_day=to_day)
    logger.info(f"⏩ Proccessing {from_day}")
    logger.info(f"⏩ Using URL {url}")

    pages = get_pages_links(url)
    total_links = []

    # Extract year from from_day to create year directory
    date_parts = from_day.split('.')
    year = date_parts[2] if len(date_parts) == 3 else "unknown_year"

    # Create year directory
    year_dir = f"./{year}"
    os.makedirs(year_dir, exist_ok=True)

    # Create date-specific directory (e.g., 10.10.2011)
    date_dir = os.path.join(year_dir, from_day)
    os.makedirs(date_dir, exist_ok=True)

    # total_links = get_article_links(pages[0])
    for page in pages:
        total_links += get_article_links(page)

    logger.info(f"total links found: {len(total_links)}")


    def fetch_article(url):
        try:
            save_page_content(url, date_dir)
            logger.info(f"✅ Fetched {url}")
        except Exception as e:
            logger.error(f"❌ Error fetching {url}")
            logger.error(e)
        time.sleep(worker_timeout)

    # Delegate tasks to N worker threads
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        # Submit all tasks
        future_to_url = {executor.submit(fetch_article, url): url for url in total_links}


    

# print(url)

start_date = "01.01.2011"
end_date = "01.01.2011"
dates = generate_date_strings(start_date, end_date)
for d in dates:
    # time.sleep(5)
    download_all_from_period(
        from_day=d, 
        to_day=d, 
        worker_count=3
    )
