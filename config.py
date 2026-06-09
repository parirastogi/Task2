import os
from pathlib import Path
from dotenv import load_dotenv
import requests

# Disable urllib3 SSL warnings for unverified requests
try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    pass

# Patch requests.Session to default verify to False (resolves macOS SSL issues)
try:
    old_init = requests.Session.__init__
    def new_init(self, *args, **kwargs):
        old_init(self, *args, **kwargs)
        self.verify = False
    requests.Session.__init__ = new_init
except Exception:
    pass


# Load .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

# Server Config
PORT = int(os.getenv("PORT", 8000))

# Provider Choices
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq").lower()
IMAGE_PROVIDER = os.getenv("IMAGE_PROVIDER", "huggingface").lower()

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
HF_API_KEY = os.getenv("HF_API_KEY", os.getenv("HF_TOKEN", ""))
FAL_KEY = os.getenv("FAL_KEY", "")

# Default Models
DEFAULT_LLM_MODELS = {
    "groq": "llama-3.3-70b-versatile",
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini"
}

DEFAULT_IMAGE_MODELS = {
    "huggingface": "black-forest-labs/FLUX.1-schnell",
    "fal": "fal-ai/flux/schnell",
    "openai": "dall-e-3"
}

# Resolve actual models
LLM_MODEL = os.getenv("LLM_MODEL") or DEFAULT_LLM_MODELS.get(LLM_PROVIDER, "llama-3.3-70b-versatile")
IMAGE_MODEL = os.getenv("IMAGE_MODEL") or DEFAULT_IMAGE_MODELS.get(IMAGE_PROVIDER, "black-forest-labs/FLUX.1-schnell")

def validate_config():
    """Validates if credentials exist for the selected providers."""
    errors = []
    if LLM_PROVIDER == "groq" and not GROQ_API_KEY:
        errors.append("GROQ_API_KEY is missing but LLM_PROVIDER is set to 'groq'")
    elif LLM_PROVIDER == "gemini" and not GEMINI_API_KEY:
        errors.append("GEMINI_API_KEY is missing but LLM_PROVIDER is set to 'gemini'")
    elif LLM_PROVIDER == "openai" and not OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY is missing but LLM_PROVIDER is set to 'openai'")
        
    if IMAGE_PROVIDER == "huggingface" and not HF_API_KEY:
        errors.append("HF_API_KEY/HF_TOKEN is missing but IMAGE_PROVIDER is set to 'huggingface'")
    elif IMAGE_PROVIDER == "fal" and not FAL_KEY:
        errors.append("FAL_KEY is missing but IMAGE_PROVIDER is set to 'fal'")
    elif IMAGE_PROVIDER == "openai" and not OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY is missing but IMAGE_PROVIDER is set to 'openai'")
        
    return len(errors) == 0, errors
