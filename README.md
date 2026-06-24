# AI Video Automation Pipeline

A highly stable, production-ready, long-form video automation pipeline designed to run headlessly as a scheduled background process.

## 1. Environment Configuration

### System Packages
Install the following via your package manager (e.g., `apt`):
- `ffmpeg`
- `ffprobe`
- `espeak-ng`
- `libstdc++6`

### Python Setup
Install dependencies:
```bash
pip install -r requirements.txt
```

## 2. Required Environment Variables

The following variables must be set in your environment:

| Variable | Description |
|----------|-------------|
| `GOOGLE_API_KEY` | API key for Gemini 1.5 Flash (Google AI Studio). |
| `YT_CLIENT_ID` | OAuth2 Client ID from Google Cloud Console. |
| `YT_CLIENT_SECRET` | OAuth2 Client Secret from Google Cloud Console. |
| `YT_REFRESH_TOKEN` | Long-term refresh token for headless YouTube upload. |

## 3. Architecture Overview

- **`workspace_manager.py`**: Handles directory lifecycle and automated cleanup.
- **`script_generator.py`**: Two-tier script generation (Macro Outline -> Chapter Expansion) using Gemini.
- **`video_processor.py`**: Sequential media synthesis using Kokoro TTS and Pollinations.ai.
- **`youtube_uploader.py`**: Headless, resumable, and retry-resilient YouTube uploader.
- **`main.py`**: Orchestrates the full pipeline and ensures crash resilience via a local SQLite database.

## 4. Usage
Run the pipeline:
```bash
python main.py
```
