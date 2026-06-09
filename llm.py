import os
from utils import get_logger, retry_with_backoff
import config

logger = get_logger("llm")

def get_active_llm_client():
    """
    Checks the active LLM_PROVIDER and ensures API keys exist.
    If the requested provider has no API key, it falls back to another key that is available.
    Returns: (provider_name, client_object, model_name)
    """
    provider = config.LLM_PROVIDER
    
    # Check if we need to auto-fallback due to missing keys
    if provider == "groq" and not config.GROQ_API_KEY:
        if config.GEMINI_API_KEY:
            logger.warning("GROQ_API_KEY not found. Falling back to Gemini.")
            provider = "gemini"
        elif config.OPENAI_API_KEY:
            logger.warning("GROQ_API_KEY not found. Falling back to OpenAI.")
            provider = "openai"
    elif provider == "gemini" and not config.GEMINI_API_KEY:
        if config.GROQ_API_KEY:
            logger.warning("GEMINI_API_KEY not found. Falling back to Groq.")
            provider = "groq"
        elif config.OPENAI_API_KEY:
            logger.warning("GEMINI_API_KEY not found. Falling back to OpenAI.")
            provider = "openai"
    elif provider == "openai" and not config.OPENAI_API_KEY:
        if config.GROQ_API_KEY:
            logger.warning("OPENAI_API_KEY not found. Falling back to Groq.")
            provider = "groq"
        elif config.GEMINI_API_KEY:
            logger.warning("OPENAI_API_KEY not found. Falling back to Gemini.")
            provider = "gemini"

    # Set appropriate client and model
    if provider == "groq":
        if not config.GROQ_API_KEY:
            raise ValueError("No LLM API keys provided. Please set GROQ_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY in your .env file.")
        from groq import Groq
        model = config.DEFAULT_LLM_MODELS["groq"] if config.LLM_MODEL == config.DEFAULT_LLM_MODELS[config.LLM_PROVIDER] else config.LLM_MODEL
        client = Groq(api_key=config.GROQ_API_KEY)
        return "groq", client, model
        
    elif provider == "gemini":
        if not config.GEMINI_API_KEY:
            raise ValueError("No LLM API keys provided. Please set GROQ_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY in your .env file.")
        from google import genai
        model = config.DEFAULT_LLM_MODELS["gemini"] if config.LLM_MODEL == config.DEFAULT_LLM_MODELS[config.LLM_PROVIDER] else config.LLM_MODEL
        client = genai.Client(api_key=config.GEMINI_API_KEY)
        return "gemini", client, model
        
    elif provider == "openai":
        if not config.OPENAI_API_KEY:
            raise ValueError("No LLM API keys provided. Please set GROQ_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY in your .env file.")
        from openai import OpenAI
        model = config.DEFAULT_LLM_MODELS["openai"] if config.LLM_MODEL == config.DEFAULT_LLM_MODELS[config.LLM_PROVIDER] else config.LLM_MODEL
        client = OpenAI(api_key=config.OPENAI_API_KEY)
        return "openai", client, model

    raise ValueError(f"Unknown LLM provider: {provider}")

@retry_with_backoff(exceptions=(Exception,), tries=3, delay=1.5, backoff=2.0)
def call_llm_api(system_prompt: str, user_prompt: str) -> str:
    """
    Executes an LLM API call using the resolved active client.
    Includes built-in retries for network resilience.
    """
    provider, client, model = get_active_llm_client()
    logger.info(f"Calling LLM API via {provider} (model: {model})")
    
    if provider == "groq":
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
            max_tokens=500
        )
        return completion.choices[0].message.content.strip()
        
    elif provider == "gemini":
        # Using Google GenAI SDK (google-genai)
        from google.genai import types
        config_args = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.7,
            max_output_tokens=500
        )
        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=config_args
        )
        return response.text.strip()
        
    elif provider == "openai":
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.7,
            max_tokens=500
        )
        return completion.choices[0].message.content.strip()

    raise ValueError("LLM execution error: no valid provider found")

def generate_caption(scraped_text: str, tone: str = "Professional") -> str:
    """
    Step 1: Synthesis
    Generates a punchy, 2-sentence marketing caption.
    """
    system_prompt = (
        "You are an expert social media copywriter and growth marketer. "
        "Your task is to write a highly engaging, punchy, exactly 2-sentence marketing caption "
        "based on the provided website source content.\n"
        "Guidelines:\n"
        "- Write exactly two sentences. Do not write more, do not write less.\n"
        "- Match the target marketing tone requested by the user.\n"
        "- Include 1-2 relevant hashtags at the end of the second sentence if appropriate (hashtags do not count as a separate sentence).\n"
        "- Focus on the core value proposition of the brand or product."
    )
    
    user_prompt = (
        f"Target Tone: {tone}\n"
        f"Website Text Content:\n{scraped_text}\n\n"
        f"Generate the 2-sentence caption now:"
    )
    
    try:
        caption = call_llm_api(system_prompt, user_prompt)
        # Ensure it has exactly 2 sentences or clean up if it has markdown formatting
        caption = caption.replace('"', '').strip()
        return caption
    except Exception as e:
        logger.error(f"Failed to generate caption: {str(e)}")
        # Dynamic fallback: build a generic templates
        lines = [line.strip() for line in scraped_text.split('\n') if line.strip()]
        title = lines[0] if lines else "Our amazing services"
        fallback = f"Discover how {title} can transform your business today. Visit our website to learn more and get started!"
        logger.info(f"Using rule-based fallback caption: '{fallback}'")
        return fallback

def generate_image_prompt(scraped_text: str, caption: str, tone: str = "Professional") -> str:
    """
    Step 2: Prompt Translation
    Analyzes the content and tone, then outputs a highly descriptive prompt for an image generator.
    """
    system_prompt = (
        "You are an expert creative director and AI image prompting engineer. "
        "Your task is to write a highly detailed, descriptive visual prompt for an AI image generator "
        "(like Stable Diffusion, Flux, or DALL-E) to produce a marketing graphic.\n"
        "Guidelines:\n"
        "- Describe the scene composition, subject, style (e.g. high-end product photography, vector illustration, 3D render, minimalist flat design), lighting, and color palette.\n"
        "- Make sure the image reflects the brand's tone and the product context.\n"
        "- CRITICAL: Do NOT include any text, letters, or words in the image itself (AI image generators struggle with rendering text). "
        "Explicitly add 'no text, no typography, clean background' inside the prompt.\n"
        "- The output must be ONLY the raw prompt string, with no prefixes like 'Prompt:', no markdown formatting, and no commentary."
    )
    
    user_prompt = (
        f"Target Tone: {tone}\n"
        f"Website Text Content:\n{scraped_text}\n\n"
        f"Marketing Caption:\n{caption}\n\n"
        f"Generate the detailed AI image prompt now:"
    )
    
    try:
        prompt = call_llm_api(system_prompt, user_prompt)
        # Clean any unnecessary prefixes/markdown
        prompt = prompt.replace('"', '').strip()
        if prompt.lower().startswith("prompt:"):
            prompt = prompt[7:].strip()
        return prompt
    except Exception as e:
        logger.error(f"Failed to generate image prompt: {str(e)}")
        # Simple fallback template
        lines = [line.strip() for line in scraped_text.split('\n') if line.strip()]
        title = lines[0] if lines else "brand"
        fallback = (
            f"Minimalist professional marketing graphic for {title}, "
            f"modern corporate clean aesthetic, vibrant color scheme, studio lighting, "
            f"concept of success and innovation, no text, photorealistic 8k."
        )
        logger.info(f"Using fallback image prompt: '{fallback}'")
        return fallback
