import requests
from bs4 import BeautifulSoup
from utils import get_logger
import random

logger = get_logger("scraper")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
]

def clean_html_content(soup):
    """
    Removes boilerplate elements (scripts, styles, navs, footers, sidebars)
    and extracts high-value content text.
    """
    # Remove noise elements
    for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "iframe"]):
        element.decompose()

    # Get body or main wrapper
    main_content = soup.find("main") or soup.find("article") or soup.body or soup
    
    # Extract structural text
    text_blocks = []
    
    # Try title
    title = soup.title.string.strip() if soup.title else ""
    if title:
        text_blocks.append(f"Title: {title}")

    # Gather text from headers and paragraphs
    for child in main_content.find_all(["h1", "h2", "h3", "p", "li"]):
        txt = child.get_text().strip()
        # Avoid short noise lines
        if len(txt) > 20 and txt not in text_blocks:
            text_blocks.append(txt)
            
    # Combine and truncate to 5000 chars to avoid model context overload
    full_text = "\n".join(text_blocks)
    return full_text[:5000].strip()

def extract_meta_fallback(soup):
    """
    Extracts description and title from meta tags as a secondary source of text content.
    """
    meta_data = []
    
    title = soup.title.string.strip() if soup.title else ""
    if title:
        meta_data.append(f"Page Title: {title}")
        
    # Standard description
    desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    if desc_tag and desc_tag.get("content"):
        meta_data.append(f"Description: {desc_tag.get('content').strip()}")
        
    # OpenGraph title
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        meta_data.append(f"Brand/Product Name: {og_title.get('content').strip()}")
        
    # Keywords
    keywords_tag = soup.find("meta", attrs={"name": "keywords"})
    if keywords_tag and keywords_tag.get("content"):
        meta_data.append(f"Keywords: {keywords_tag.get('content').strip()}")

    return "\n".join(meta_data).strip()

def scrape_via_jina(url: str) -> dict:
    """
    Fallback scraping strategy using the free r.jina.ai web reader API.
    This helps bypass complex antibot systems like Cloudflare or 403 blocks.
    """
    logger.info(f"Attempting Jina Reader proxy scraping for: {url}")
    try:
        jina_url = f"https://r.jina.ai/{url}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        # Fetch with 12s timeout
        response = requests.get(jina_url, headers=headers, timeout=12)
        if response.status_code == 200 and response.text.strip():
            # Try to parse the title from Jina's header format
            title = "Scraped Website"
            for line in response.text.split("\n")[:10]:
                if line.startswith("Title:"):
                    title = line.replace("Title:", "").strip()
                    break
                elif line.startswith("# "):
                    title = line.replace("# ", "").strip()
                    break
            
            # Extract content text (limit size)
            text_content = response.text[:5000].strip()
            logger.info(f"Jina Reader proxy successfully scraped: {title}")
            return {
                "success": True,
                "title": title,
                "text": text_content,
                "source": "jina_reader_proxy"
            }
    except Exception as e:
        logger.warning(f"Jina Reader proxy scrape failed: {str(e)}")
    return {"success": False}

def scrape_url(url: str) -> dict:
    """
    Fetches the web page content and extracts textual content.
    Provides robust handling of error codes and fallbacks.
    """
    logger.info(f"Starting scraping for: {url}")
    
    # Set headers mimicking a modern browser
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
        "Connection": "keep-alive"
    }

    # Helper to check if standard HTML parsing returned a block page
    def is_block_page(title_str, text_str):
        blocked_keywords = ["access denied", "attention required", "cloudflare", "403 forbidden", "security check", "robot check"]
        title_lower = title_str.lower()
        text_lower = text_str.lower()[:300]
        return any(kw in title_lower for kw in blocked_keywords) or any(kw in text_lower for kw in blocked_keywords)

    try:
        # Fetch with 10-second timeout
        response = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
        
        # Check HTTP Status Code - if blocked, try Jina first!
        if response.status_code != 200:
            logger.warning(f"Standard scraping got status code {response.status_code}. Trying Jina Reader...")
            jina_res = scrape_via_jina(url)
            if jina_res["success"]:
                return jina_res
                
            # If Jina fails, try meta tags fallback from standard page
            try:
                soup = BeautifulSoup(response.text, "html.parser")
                meta_fallback = extract_meta_fallback(soup)
                if meta_fallback and not is_block_page(soup.title.string if soup.title else "", meta_fallback):
                    return {
                        "success": True,
                        "title": soup.title.string.strip() if soup.title else "Unknown",
                        "text": meta_fallback,
                        "source": f"meta_tags_fallback (HTTP {response.status_code})",
                        "warning": f"HTTP {response.status_code} occurred, but meta tags were scraped successfully."
                    }
            except Exception:
                pass
                
            return {
                "success": False,
                "error": f"HTTP Error {response.status_code}: Access Denied or server block.",
                "status_code": response.status_code
            }

        # Parse success page
        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.title.string.strip() if soup.title else "Unknown"
        
        # Extract main text
        cleaned_text = clean_html_content(soup)
        
        # Check if the page contains a block message
        if is_block_page(title, cleaned_text or ""):
            logger.warning("Scraped content matches a block/access denied page. Trying Jina Reader...")
            jina_res = scrape_via_jina(url)
            if jina_res["success"]:
                return jina_res

        # Fallback to meta tags if body text is empty
        source = "main_content"
        if not cleaned_text:
            logger.info("Main content text was empty, falling back to meta tags.")
            cleaned_text = extract_meta_fallback(soup)
            source = "meta_tags_fallback"
            
        if not cleaned_text or is_block_page(title, cleaned_text):
            return {
                "success": False,
                "error": "The website was fetched successfully, but no readable text content could be extracted (Access Blocked).",
                "title": title
            }
            
        return {
            "success": True,
            "title": title,
            "text": cleaned_text,
            "source": source
        }

    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
        logger.warning(f"Standard connection failed: {str(e)}. Trying Jina Reader...")
        jina_res = scrape_via_jina(url)
        if jina_res["success"]:
            return jina_res
            
        return {
            "success": False,
            "error": "Scraping failed: Connection timed out or server unreachable."
        }
    except Exception as e:
        logger.error(f"Unexpected error scraping {url}: {str(e)}")
        # Try Jina as ultimate fallback
        jina_res = scrape_via_jina(url)
        if jina_res["success"]:
            return jina_res
            
        return {
            "success": False,
            "error": f"An unexpected scraping error occurred: {str(e)}"
        }
