import argparse
import sys
import uvicorn
import os

# Ensure the current directory is in the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
import scraper
import llm
import image_gen
import utils

logger = utils.get_logger("cli")

# Simple color helpers for terminal
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    BOLD = '\033[1m'
    END = '\033[0m'

def run_cli_pipeline(url: str, tone: str):
    """Runs the Auto-Marketer Pipeline step-by-step in the terminal."""
    print(f"\n{Colors.BOLD}{Colors.HEADER}=== Auto-Marketer AI Pipeline ==={Colors.END}")
    print(f"Target URL:  {url}")
    print(f"Brand Tone:  {tone}")
    print(f"LLM:         {config.LLM_PROVIDER.upper()} ({config.LLM_MODEL})")
    print(f"Image Gen:   {config.IMAGE_PROVIDER.upper()} ({config.IMAGE_MODEL})")
    print("=================================\n")

    # Validate configuration warnings
    valid, errors = config.validate_config()
    if not valid:
        print(f"{Colors.WARNING}Configuration Warning: Some API keys are missing:{Colors.END}")
        for err in errors:
            print(f" - {err}")
        print(f"{Colors.WARNING}The pipeline will attempt automatic fallback or run in local-resiliency mode.{Colors.END}\n")

    # 1. Scrape
    print(f"{Colors.BLUE}[1/4] Scraping website content...{Colors.END}")
    scrape_res = scraper.scrape_url(url)
    if not scrape_res["success"]:
        print(f"{Colors.FAIL}✕ Scraping failed: {scrape_res['error']}{Colors.END}")
        sys.exit(1)
    
    print(f"{Colors.GREEN}✓ Text extracted successfully! (Source: {scrape_res['source']}){Colors.END}")
    if scrape_res.get("warning"):
        print(f"{Colors.WARNING}  Warning: {scrape_res['warning']}{Colors.END}")
    
    text_content = scrape_res["text"]
    title = scrape_res.get("title", "Unknown Webpage")
    print(f"  Page Title: {Colors.BOLD}{title}{Colors.END}")
    print(f"  Extracted text sample ({len(text_content)} chars): \n  ---\n  {text_content[:200].replace(chr(10), ' ')}...\n  ---")

    # 2. Synthesis (Caption)
    print(f"\n{Colors.BLUE}[2/4] Generating punchy 2-sentence caption...{Colors.END}")
    caption = llm.generate_caption(text_content, tone)
    print(f"{Colors.GREEN}✓ Caption generated:{Colors.END}")
    print(f"  \"{Colors.BOLD}{caption}{Colors.END}\"")

    # 3. Prompt Translation (Image Prompt)
    print(f"\n{Colors.BLUE}[3/4] Designing highly detailed image prompt...{Colors.END}")
    image_prompt = llm.generate_image_prompt(text_content, caption, tone)
    print(f"{Colors.GREEN}✓ Image prompt designed:{Colors.END}")
    print(f"  {Colors.BOLD}{image_prompt}{Colors.END}")

    # 4. Vision (Image Generation & Local Saving)
    print(f"\n{Colors.BLUE}[4/4] Triggering Image Generation API & downloading assets...{Colors.END}")
    try:
        # Check active provider to notify user
        prov, model = image_gen.get_active_image_provider()
        print(f"  Generating image via {prov.upper()} using model: {model}")
        
        image_bytes = image_gen.generate_image(image_prompt)
        
        # Save assets
        result = utils.save_campaign_assets(
            url=url,
            caption=caption,
            prompt=image_prompt,
            image_content=image_bytes
        )
        
        print(f"\n{Colors.GREEN}{Colors.BOLD}✓ Pipeline executed successfully!{Colors.END}")
        print(f"Saved Campaign Folder: {Colors.BOLD}{result['directory']}{Colors.END}")
        print(f" - Image:    {result['image_path']}")
        print(f" - Caption:  {result['caption_path']}")
        print(f" - Metadata: {result['metadata_path']}")
        print("=================================\n")
        
    except Exception as e:
        print(f"{Colors.FAIL}✕ Image generation or saving failed: {str(e)}{Colors.END}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(
        description="Auto-Marketer: An automated pipeline that generates a marketing campaign from a single URL."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--url", 
        type=str, 
        help="The URL of the website or product page to generate the marketing campaign for."
    )
    group.add_argument(
        "--server", 
        action="store_true", 
        help="Start the FastAPI dashboard web server."
    )
    
    parser.add_argument(
        "--tone", 
        type=str, 
        default="Professional", 
        choices=["Professional", "Energetic", "Luxury", "Playful", "Casual", "Informative"],
        help="The target marketing and brand tone (default: Professional)."
    )
    parser.add_argument(
        "--port", 
        type=int, 
        default=config.PORT, 
        help=f"Port to run the server on (default: {config.PORT})."
    )

    args = parser.parse_args()

    if args.server:
        print(f"Starting Auto-Marketer Dashboard Server on http://127.0.0.1:{args.port} ...")
        # Run FastAPI app
        uvicorn.run("main:app", host="127.0.0.1", port=args.port, reload=True)
    elif args.url:
        run_cli_pipeline(args.url, args.tone)

if __name__ == "__main__":
    main()
