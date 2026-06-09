import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, HttpUrl
import json
from pathlib import Path

import config
import scraper
import llm
import image_gen
import utils

logger = utils.get_logger("server")

app = FastAPI(
    title="Auto-Marketer AI Pipeline API",
    description="Resilient backend orchestration server for generating marketing graphics and captions."
)

# CORS middleware for local frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Schemas
class ScrapeRequest(BaseModel):
    url: str

class CaptionRequest(BaseModel):
    text: str
    tone: str = "Professional"

class PromptRequest(BaseModel):
    text: str
    caption: str
    tone: str = "Professional"

class ImageRequest(BaseModel):
    url: str
    caption: str
    prompt: str

class PipelineRequest(BaseModel):
    url: str
    tone: str = "Professional"

# Endpoints
@app.get("/api/config-status")
def get_config_status():
    """Returns status of providers and configured API keys."""
    is_valid, errors = config.validate_config()
    
    # Check key statuses (without exposing the keys)
    return {
        "valid": is_valid,
        "errors": errors,
        "llm_provider": config.LLM_PROVIDER,
        "llm_model": config.LLM_MODEL,
        "groq_configured": bool(config.GROQ_API_KEY),
        "gemini_configured": bool(config.GEMINI_API_KEY),
        "openai_configured": bool(config.OPENAI_API_KEY),
        "image_provider": config.IMAGE_PROVIDER,
        "image_model": config.IMAGE_MODEL,
        "huggingface_configured": bool(config.HF_API_KEY),
        "fal_configured": bool(config.FAL_KEY)
    }

@app.post("/api/scrape")
def run_scrape(payload: ScrapeRequest):
    """Step 1: Scrapes text content from the URL."""
    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Invalid URL format. Must start with http:// or https://")
        
    result = scraper.scrape_url(url)
    if not result["success"]:
        return JSONResponse(status_code=400, content=result)
    return result

@app.post("/api/generate-caption")
def run_caption(payload: CaptionRequest):
    """Step 2: Synthesizes scraped text to create a marketing caption."""
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Text context is empty.")
    caption = llm.generate_caption(payload.text, payload.tone)
    return {"caption": caption, "tone": payload.tone}

@app.post("/api/generate-prompt")
def run_prompt(payload: PromptRequest):
    """Step 3: Translates caption & brand context to a detailed image prompt."""
    if not payload.text.strip() or not payload.caption.strip():
        raise HTTPException(status_code=400, detail="Text context or caption is empty.")
    prompt = llm.generate_image_prompt(payload.text, payload.caption, payload.tone)
    return {"prompt": prompt, "tone": payload.tone}

@app.post("/api/generate-image")
def run_image(payload: ImageRequest):
    """Step 4: Generates marketing graphic, saves campaign locally."""
    if not payload.prompt.strip():
        raise HTTPException(status_code=400, detail="Image prompt is empty.")
        
    try:
        # Generate image bytes
        image_bytes = image_gen.generate_image(payload.prompt)
        
        # Save as a paired local asset package
        assets = utils.save_campaign_assets(
            url=payload.url,
            caption=payload.caption,
            prompt=payload.prompt,
            image_content=image_bytes
        )
        
        # Add static paths for frontend loading
        assets["image_url"] = f"/outputs/{assets['campaign_id']}/image.png"
        assets["metadata_url"] = f"/outputs/{assets['campaign_id']}/metadata.json"
        
        return assets
    except Exception as e:
        logger.error(f"Image generation endpoint failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Image generation failed: {str(e)}")

@app.post("/api/run-pipeline")
def run_full_pipeline(payload: PipelineRequest):
    """Orchestrates and runs the entire AI marketing pipeline end-to-end."""
    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Invalid URL format.")

    # 1. Scrape
    scrape_res = scraper.scrape_url(url)
    if not scrape_res["success"]:
        # We raise error or provide fallback
        raise HTTPException(status_code=400, detail=f"Pipeline Scraping failed: {scrape_res['error']}")
        
    text_content = scrape_res["text"]

    # 2. Synthesis (Caption)
    caption = llm.generate_caption(text_content, payload.tone)

    # 3. Prompt Translation (Image Prompt)
    prompt = llm.generate_image_prompt(text_content, caption, payload.tone)

    # 4. Vision (Image Generation & Save)
    try:
        image_bytes = image_gen.generate_image(prompt)
        assets = utils.save_campaign_assets(
            url=url,
            caption=caption,
            prompt=prompt,
            image_content=image_bytes
        )
        assets["image_url"] = f"/outputs/{assets['campaign_id']}/image.png"
        assets["metadata_url"] = f"/outputs/{assets['campaign_id']}/metadata.json"
        assets["scrape_source"] = scrape_res["source"]
        
        return assets
    except Exception as e:
        logger.error(f"Pipeline end-to-end failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Pipeline execution failed: {str(e)}")

@app.get("/api/campaigns")
def list_campaigns():
    """Lists all generated campaigns from the local storage."""
    campaigns = []
    if config.OUTPUT_DIR.exists():
        for campaign_folder in sorted(config.OUTPUT_DIR.iterdir(), reverse=True):
            if campaign_folder.is_dir() and campaign_folder.name.startswith("campaign_"):
                meta_file = campaign_folder / "metadata.json"
                if meta_file.exists():
                    try:
                        with open(meta_file, "r") as f:
                            meta = json.load(f)
                            meta["campaign_id"] = campaign_folder.name
                            meta["image_url"] = f"/outputs/{campaign_folder.name}/image.png"
                            campaigns.append(meta)
                    except Exception as e:
                        logger.error(f"Error loading metadata from {meta_file}: {str(e)}")
    return campaigns

# Mount local asset outputs
config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=str(config.OUTPUT_DIR)), name="outputs")

# Create frontend folder if it doesn't exist
frontend_dir = Path(__file__).resolve().parent / "frontend"
frontend_dir.mkdir(exist_ok=True)

# Mount frontend files at /frontend and index.html at root
app.mount("/frontend", StaticFiles(directory=str(frontend_dir)), name="frontend")

@app.get("/")
def get_dashboard():
    """Serves the main marketing dashboard."""
    index_file = frontend_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Server is running, but frontend/index.html is missing. Please create it."}
