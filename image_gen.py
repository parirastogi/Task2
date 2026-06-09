import time
import requests
import io
from PIL import Image, ImageDraw, ImageFilter
from utils import get_logger, retry_with_backoff
import config

logger = get_logger("image_gen")

def get_active_image_provider():
    """
    Resolves the image provider based on active API keys.
    Falls back automatically to other keys if the primary is missing.
    Returns: (provider_name, model_name)
    """
    provider = config.IMAGE_PROVIDER
    
    # Auto-fallback check
    if provider == "huggingface" and not config.HF_API_KEY:
        if config.FAL_KEY:
            logger.warning("HF_API_KEY not found. Falling back to Fal.ai.")
            provider = "fal"
        elif config.OPENAI_API_KEY:
            logger.warning("HF_API_KEY not found. Falling back to OpenAI.")
            provider = "openai"
    elif provider == "fal" and not config.FAL_KEY:
        if config.HF_API_KEY:
            logger.warning("FAL_KEY not found. Falling back to Hugging Face.")
            provider = "huggingface"
        elif config.OPENAI_API_KEY:
            logger.warning("FAL_KEY not found. Falling back to OpenAI.")
            provider = "openai"
    elif provider == "openai" and not config.OPENAI_API_KEY:
        if config.HF_API_KEY:
            logger.warning("OPENAI_API_KEY not found. Falling back to Hugging Face.")
            provider = "huggingface"
        elif config.FAL_KEY:
            logger.warning("OPENAI_API_KEY not found. Falling back to Fal.ai.")
            provider = "fal"

    if provider in ["huggingface", "fal", "openai"]:
        # Check if the keys actually exist for the final selected provider
        if provider == "huggingface" and not config.HF_API_KEY:
            logger.error("No API keys found for Image generation. Will use local abstract fallback.")
            return "local_fallback", "abstract-gradient"
        elif provider == "fal" and not config.FAL_KEY:
            logger.error("No API keys found for Image generation. Will use local abstract fallback.")
            return "local_fallback", "abstract-gradient"
        elif provider == "openai" and not config.OPENAI_API_KEY:
            logger.error("No API keys found for Image generation. Will use local abstract fallback.")
            return "local_fallback", "abstract-gradient"
            
        model = config.DEFAULT_IMAGE_MODELS[provider] if config.IMAGE_MODEL == config.DEFAULT_IMAGE_MODELS[config.IMAGE_PROVIDER] else config.IMAGE_MODEL
        return provider, model

    return "local_fallback", "abstract-gradient"

def generate_local_abstract_graphic(prompt: str) -> bytes:
    """
    Resilient local fallback that generates a beautiful, premium abstract marketing graphic
    using Pillow. This runs completely offline and does not require API keys.
    """
    logger.info("Generating local abstract graphic using Pillow.")
    # Create 800x800 image with a deep space theme
    width, height = 800, 800
    img = Image.new("RGB", (width, height), color=(11, 11, 21)) # dark background
    draw = ImageDraw.Draw(img)
    
    # 1. Draw a smooth linear diagonal gradient
    # We will interpolate between deep purple and electric blue/teal
    color_start = (48, 16, 117)  # Indigo
    color_end = (0, 209, 205)    # Teal/Cyan
    
    for i in range(width + height):
        # Calculate ratio
        ratio = i / (width + height)
        r = int(color_start[0] * (1 - ratio) + color_end[0] * ratio)
        g = int(color_start[1] * (1 - ratio) + color_end[1] * ratio)
        b = int(color_start[2] * (1 - ratio) + color_end[2] * ratio)
        # Draw a diagonal line
        draw.line([(i, 0), (0, i)], fill=(r, g, b), width=2)
        
    # 2. Draw some abstract overlays (geometric glassy shapes)
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    
    # Large glowing circles
    overlay_draw.ellipse([(-100, -100), (450, 450)], fill=(255, 255, 255, 15))
    overlay_draw.ellipse([(400, 400), (900, 900)], fill=(0, 255, 255, 20))
    
    # Glowing diagonal bars
    overlay_draw.polygon([(200, 800), (600, 800), (800, 600), (800, 200)], fill=(255, 0, 128, 25))
    
    # Glassy card frame in the center
    card_margin = 120
    overlay_draw.rounded_rectangle(
        [card_margin, card_margin, width - card_margin, height - card_margin],
        radius=40,
        fill=(255, 255, 255, 10),
        outline=(255, 255, 255, 60),
        width=2
    )
    
    # Composite the glassy details
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    
    # 3. Add text (dynamic rendering without external font file to keep it resilient)
    # Draw simple lines using default PIL font
    img_final = img.convert("RGB")
    final_draw = ImageDraw.Draw(img_final)
    
    # We can write simple marketing elements
    text_color = (255, 255, 255)
    final_draw.text((150, 150), "[ MARKETING ASSET ]", fill=(0, 259, 205))
    final_draw.text((150, 200), "Auto-Generated Campaign Graphic", fill=text_color)
    
    # Wrap prompt text to show keywords
    words = prompt.split()
    wrapped_lines = []
    current_line = []
    for word in words:
        if len(" ".join(current_line + [word])) < 40:
            current_line.append(word)
        else:
            wrapped_lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        wrapped_lines.append(" ".join(current_line))
        
    # Draw top 4 lines of prompt as reference
    y_offset = 350
    final_draw.text((150, y_offset - 40), "Concept Keywords:", fill=(255, 255, 255, 150))
    for line in wrapped_lines[:5]:
        final_draw.text((150, y_offset), f"• {line}", fill=(255, 255, 255, 200))
        y_offset += 30

    final_draw.text((150, 600), "Powered by Auto-Marketer", fill=(255, 255, 255, 100))

    # Add a glowing lens flare effect (simple radial gradient glow on top)
    # Convert image back to bytes
    byte_arr = io.BytesIO()
    img_final.save(byte_arr, format="PNG")
    return byte_arr.getvalue()

@retry_with_backoff(exceptions=(Exception,), tries=2, delay=2.0, backoff=2.0)
def generate_image_raw(prompt: str) -> bytes:
    """
    Subroutine to invoke the active API provider.
    """
    provider, model = get_active_image_provider()
    logger.info(f"Using image generation provider: {provider} (model: {model})")
    
    if provider == "local_fallback":
        return generate_local_abstract_graphic(prompt)
        
    elif provider == "huggingface":
        url = f"https://api-inference.huggingface.co/models/{model}"
        headers = {
            "Authorization": f"Bearer {config.HF_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {"inputs": prompt}
        
        for attempt in range(5):
            logger.info(f"Sending request to HF API (attempt {attempt + 1})...")
            response = requests.post(url, headers=headers, json=payload, timeout=45)
            
            if response.status_code == 200:
                content_type = response.headers.get("Content-Type", "")
                if "image/" not in content_type:
                    # Detect block pages/warnings from ISP/Firewall
                    raise ValueError(
                        f"HF API returned non-image content type '{content_type}' (likely blocked/redirected by network filter/ISP)."
                    )
                return response.content
            elif response.status_code == 503:
                try:
                    err_json = response.json()
                    wait_time = float(err_json.get("estimated_time", 15.0))
                except Exception:
                    wait_time = 15.0
                logger.warning(f"HF Model is loading. Waiting {wait_time}s to retry...")
                time.sleep(min(wait_time, 20.0))
            else:
                response.raise_for_status()
                
        raise Exception("Hugging Face API failed: Model loading timeout.")
        
    elif provider == "fal":
        url = f"https://queue.fal.run/{model}"
        headers = {
            "Authorization": f"Key {config.FAL_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "prompt": prompt,
            "image_size": "square_hd",
            "sync_mode": False
        }
        
        logger.info("Submitting job to Fal.ai queue...")
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        job = response.json()
        request_id = job.get("request_id")
        
        if not request_id:
            if "images" in job and len(job["images"]) > 0:
                image_url = job["images"][0]["url"]
                img_resp = requests.get(image_url, timeout=30)
                img_resp.raise_for_status()
                return img_resp.content
            raise Exception("Fal.ai returned no request_id or immediate image.")
            
        status_url = f"https://queue.fal.run/{model}/requests/{request_id}"
        for _ in range(12):
            time.sleep(5)
            status_resp = requests.get(status_url, headers=headers, timeout=15)
            status_resp.raise_for_status()
            status_data = status_resp.json()
            status = status_data.get("status")
            logger.info(f"Fal.ai job {request_id} status: {status}")
            
            if status == "COMPLETED":
                image_url = status_data["images"][0]["url"]
                img_resp = requests.get(image_url, timeout=30)
                img_resp.raise_for_status()
                return img_resp.content
            elif status in ["FAILED", "CANCELLED"]:
                raise Exception(f"Fal.ai job failed or was cancelled: {status_data.get('logs') or 'No log'}")
                
        raise Exception("Fal.ai image generation timed out in queue.")
        
    elif provider == "openai":
        from openai import OpenAI
        client = OpenAI(api_key=config.OPENAI_API_KEY)
        
        logger.info("Calling OpenAI DALL-E 3...")
        response = client.images.generate(
            model=model,
            prompt=prompt,
            size="1024x1024",
            quality="standard",
            n=1
        )
        
        image_url = response.data[0].url
        logger.info(f"Downloading DALL-E 3 image from {image_url}...")
        img_resp = requests.get(image_url, timeout=30)
        img_resp.raise_for_status()
        return img_resp.content

    raise ValueError("Invalid image provider configured.")

def generate_image(prompt: str) -> bytes:
    """
    Orchestrator for image generation. Calls the raw logic,
    and falls back to local stylized abstract graphics if any API fails.
    """
    try:
        return generate_image_raw(prompt)
    except Exception as e:
        logger.error(
            f"Image generation pipeline failed: {str(e)}. "
            f"Activating offline resilience: rendering local abstract gradient placeholder."
        )
        # Return Pillow fallback image
        return generate_local_abstract_graphic(prompt)
