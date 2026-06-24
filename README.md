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
Run the pipeline locally:
```bash
python main.py
```

## 5. Cloud Deployment (GitHub Actions)
The pipeline is pre-configured for GitHub Actions.

1.  **Configure Secrets**: In your GitHub repository, go to `Settings > Secrets and variables > Actions` and add the following **Repository secrets**:
    - `GOOGLE_API_KEY`
    - `YT_CLIENT_ID`
    - `YT_CLIENT_SECRET`
    - `YT_REFRESH_TOKEN`
2.  **Workflow**: The workflow is located at `.github/workflows/pipeline.yml`. It is set to run daily at midnight or can be triggered manually via the **Actions** tab in GitHub.
3.  **Persistence**: Note that GitHub Actions runners have ephemeral storage. The local `anime_vault.db` and `./temp` folders are wiped after each run. For long-term resumption across different runner instances, consider integrating an external database or caching the `.db` file using `actions/cache`.
