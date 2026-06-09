import os
import json
import time
import logging
import re
from urllib.parse import urlparse
from datetime import datetime
from pathlib import Path
from PIL import Image
import io
import requests

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("AutoMarketer")

def get_logger(name):
    return logging.getLogger(f"AutoMarketer.{name}")

# Retry Decorator
def retry_with_backoff(exceptions=(Exception,), tries=3, delay=1.0, backoff=2.0):
    """
    Decorator for retrying a function with exponential backoff.
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            mdelay = delay
            mtries = tries
            while mtries > 1:
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    logger.warning(
                        f"Exception in {func.__name__}: {str(e)}. "
                        f"Retrying in {mdelay:.1f} seconds... ({mtries-1} attempts left)"
                    )
                    time.sleep(mdelay)
                    mdelay *= backoff
                    mtries -= 1
            # Final attempt
            return func(*args, **kwargs)
        return wrapper
    return decorator

def clean_filename(name):
    """Cleans a string to be a safe folder/file name."""
    return re.sub(r'[^a-zA-Z0-9_-]', '_', name)[:30].strip('_')

def save_campaign_assets(url, caption, prompt, image_content, image_extension="png"):
    """
    Saves the caption, prompt, image, and overall metadata locally.
    Supports image_content as bytes or as PIL Image.
    """
    from config import OUTPUT_DIR
    
    # 1. Parse URL to get domain name slug
    try:
        parsed_url = urlparse(url)
        domain = parsed_url.netloc or "unknown"
        domain_slug = clean_filename(domain.replace("www.", ""))
    except Exception:
        domain_slug = "unknown_domain"

    # 2. Create unique directory with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    campaign_dir = OUTPUT_DIR / f"campaign_{timestamp}_{domain_slug}"
    campaign_dir.mkdir(parents=True, exist_ok=True)

    # 3. Save Image
    image_path = campaign_dir / f"image.{image_extension}"
    try:
        if isinstance(image_content, bytes):
            # Try to verify/save via Pillow
            img = Image.open(io.BytesIO(image_content))
            img.save(image_path)
        elif isinstance(image_content, Image.Image):
            image_content.save(image_path)
        elif isinstance(image_content, str) and (image_content.startswith("http://") or image_content.startswith("https://")):
            # It's a URL (e.g. from DALL-E or Fal.ai), fetch it first
            logger.info(f"Downloading image from remote URL: {image_content}")
            resp = requests.get(image_content, timeout=30)
            resp.raise_for_status()
            img = Image.open(io.BytesIO(resp.content))
            img.save(image_path)
        else:
            raise ValueError("Unsupported image content type")
        logger.info(f"Saved image to {image_path}")
    except Exception as e:
        logger.error(f"Failed to save image: {str(e)}")
        # If it fails, write raw bytes if we have them, or write an error placeholder file
        if isinstance(image_content, bytes):
            with open(image_path, "wb") as f:
                f.write(image_content)
        else:
            # Write a small 1x1 placeholder image if we have to, or just propagate error
            raise e

    # 4. Save Caption
    caption_path = campaign_dir / "caption.txt"
    with open(caption_path, "w", encoding="utf-8") as f:
        f.write(caption)
    logger.info(f"Saved caption to {caption_path}")

    # 5. Save Prompt
    prompt_path = campaign_dir / "prompt.txt"
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(prompt)
    logger.info(f"Saved prompt to {prompt_path}")

    # 6. Save Metadata JSON
    metadata = {
        "url": url,
        "domain": domain,
        "timestamp": datetime.now().isoformat(),
        "folder_name": campaign_dir.name,
        "caption": caption,
        "image_prompt": prompt,
        "image_file": f"image.{image_extension}"
    }
    
    metadata_path = campaign_dir / "metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=4, ensure_ascii=False)
    logger.info(f"Saved metadata to {metadata_path}")

    return {
        "campaign_id": campaign_dir.name,
        "directory": str(campaign_dir),
        "image_path": str(image_path),
        "caption_path": str(caption_path),
        "prompt_path": str(prompt_path),
        "metadata_path": str(metadata_path),
        "metadata": metadata
    }
