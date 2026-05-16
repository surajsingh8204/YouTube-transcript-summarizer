# YouTube Transcribe + Summarize

Fast, clean summaries of any YouTube video. This Streamlit app pulls a transcript, handles common YouTube rate-limit issues, and uses Gemini to generate concise bullet-point notes.

## Quick Summary

Paste a YouTube link, the app extracts the transcript (with multiple fallbacks), then generates a short, focused summary. Built for speed, reliability, and clean UX.

## Key Components

- Streamlit UI: single-page input, thumbnail preview, and summary output.
- Transcript extraction pipeline:
	- YouTube Transcript API (primary)
	- Language fallbacks (en, en-US, en-GB, or first available)
	- yt-dlp subtitle extraction (fallback when the API is blocked)
- Gemini summarizer: uses `gemini-2.5-flash` to convert long transcripts into 250-word bullet points.
- Rate-limit protection: prevents rapid-fire requests that can trigger YouTube blocking.

## How It Works

1. You paste a YouTube URL.
2. The app extracts the video ID and preview thumbnail.
3. Transcript extraction runs with multiple strategies.
4. Gemini generates a concise summary from the transcript.
5. The summary is displayed as clean notes.

## Tech Stack

- Python, Streamlit
- `youtube-transcript-api`, `yt-dlp`
- Google Generative AI SDK (Gemini)
- `python-dotenv`

## Project Structure

- `app.py` - Streamlit app and core logic
- `requirements.txt` - Python dependencies
- `.env.example` - example environment variables
- `.gitignore` - standard ignores

## Setup

1. Create and activate a virtual environment
2. Install dependencies
3. Add your Gemini API key
4. Run the app

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` and set:

```
GEMINI_API_KEY=your_key_here
```

Run:

```bash
streamlit run app.py
```

## Notes

- YouTube can temporarily block transcript requests. The app shows a helpful message and suggestions if this happens.
- Some videos do not provide transcripts. In those cases, the app returns a clear error message.

## Author

Created by Suraj.
mail-Surajsingh8204@gmail.com
 



