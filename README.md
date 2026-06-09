# Auto-Marketer AI Pipeline

An orchestration pipeline that chains multiple AI models together to generate a complete marketing campaign (punchy caption and visual graphic) from a single URL. Built with a dual CLI and web dashboard interface, and designed for extreme end-to-end resilience.

---

## Features

1. **Robust Web Scraper**: Extracts textual content from any product or site URL using `BeautifulSoup4`. Includes rotated modern headers to prevent blocking, connection timeouts, and automatic fallback to meta tag parsing if main text blocks are inaccessible.
2. **Modular LLM Synthesis**: Chained calls for:
   - **Synthesis**: Compiles site text into an engaging, exactly 2-sentence social media caption.
   - **Prompt Translation**: Analyzes brand identity and tone to construct highly detailed AI image prompts.
   - Supports **Groq**, **Gemini**, and **OpenAI**.
3. **Vision Graphic Generation**: Triggers image APIs (Hugging Face Serverless, Fal.ai, or OpenAI DALL-E 3) and pairs the output image and text locally.
4. **End-to-End Resilience**:
   - **Automatic Key Fallback**: Automatically switches LLM or Image providers if a primary key is missing.
   - **Offline / Local Mode**: Generates a high-end styled geometric gradient canvas using Python's `Pillow` library if all internet APIs are down or keys are missing.
   - **API Rate-Limit / Model-Load Retries**: Implements exponential backoff retry logic, specifically handling Hugging Face cold-model loading (503) status codes with polling.
   - **Manual Dashboard Override**: If scraping is blocked, the web interface allows users to paste page content manually to seed the pipeline.
5. **Creative Review**: The web dashboard allows editing the generated caption and image prompt before launching image generation.

---

## Installation & Setup

1. **Clone & Navigate**:
   Ensure you are in the project folder:
   ```bash
   cd "Task2- AI Integration"
   ```

2. **Install Dependencies**:
   Ensure Python 3.8+ is installed, then run:
   ```bash
   pip3 install -r requirements.txt
   ```

3. **Configure API Keys**:
   Copy `.env.example` to `.env` and fill in your API credentials:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` to include keys for your selected providers (e.g. `GROQ_API_KEY`, `HF_API_KEY`, `GEMINI_API_KEY`, `FAL_KEY`, or `OPENAI_API_KEY`).

---

## Usage

### 1. Command-Line Interface (CLI)
Run the script directly on any URL. The campaign assets (image, caption, prompt, metadata) will save under a structured timestamped folder inside the `outputs/` directory.

```bash
# Run with default tone (Professional)
python3 app.py --url https://example.com

# Run with custom brand tone (choices: Professional, Energetic, Luxury, Playful, Casual, Informative)
python3 app.py --url https://github.com --tone Energetic
```

### 2. Interactive Web Dashboard
Launch the local web server to use the visual control panel and review campaigns in real time:

```bash
python3 app.py --server
```
Once started, open **`http://127.0.0.1:8000`** in your browser.

- Watch the live logs output in the dashboard terminal log.
- Edit captions and prompts directly in the timeline stepper.
- View your generated graphics side-by-side with captions.
- Browse the historical vault to view or reload past assets.

---

## Architecture & Code Structure

- **`config.py`**: Manages dotenv variables, establishes defaults, and performs key validation.
- **`scraper.py`**: Scraping engine using `BeautifulSoup4`, cleaning HTML boilerplates, and pulling meta tag fallbacks.
- **`llm.py`**: Handles prompts and connections to Groq/Gemini/OpenAI with backoffs.
- **`image_gen.py`**: Generates graphics using HF/Fal/OpenAI. Includes a custom Pillow canvas generator for complete offline resilience.
- **`utils.py`**: Shared helper utilities (exponential retry decorators, structured path savers).
- **`main.py`**: FastAPI routing app.
- **`app.py`**: CLI command argument parser and server launcher.
- **`frontend/`**: Contains the single page application (`index.html`, `style.css`, `app.js`).
- **`outputs/`**: Generated assets stored locally:
  - `image.png`: Generated graphic.
  - `caption.txt`: Paired caption copy.
  - `prompt.txt`: AI Prompt translation.
  - `metadata.json`: Full configuration metadata.

---

## Resilience Flowchart

```mermaid
graph TD
    A[Input URL] --> B{Scrape URL}
    B -- Success --> C[Extract Text]
    B -- Blocked/Error --> D[Parse Meta Tags description/title]
    D -- Empty --> E[Dashboard prompts manual paste / Fallback text]
    C --> F[Synthesize Social Caption]
    E --> F
    F -- LLM Failure --> G[Use Rule-Based Template Caption]
    F -- LLM Success --> H[Generate Visual Prompt]
    G --> H
    H -- LLM Failure --> I[Use Fallback Visual Template]
    H -- LLM Success --> J{Call Image Gen API}
    I --> J
    J -- HF 503 Cold Model --> K[Wait & Poll HF API]
    J -- API Key Missing / Failure --> L[Generate Local Stylized Pillow Gradient Canvas]
    J -- Success --> M[Download Image]
    K -- Success --> M
    K -- Timeout --> L
    M --> N[Save assets to outputs/campaign_ID/]
    L --> N
```
