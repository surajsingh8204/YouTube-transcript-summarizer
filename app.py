import streamlit as st
from dotenv import load_dotenv
load_dotenv()

import os
import google.generativeai as genai
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable
)
import time
import yt_dlp
import json

raw_api_key = os.getenv("gemini_api_key") or os.getenv("GEMINI_API_KEY")
if raw_api_key:
    # strip possible surrounding quotes from .env
    api_key = raw_api_key.strip().strip('"').strip("'")
else:
    api_key = None

if api_key:
    try:
        genai.configure(api_key=api_key)
    except Exception:
        # Let the streamlit UI show a helpful message later
        pass

prompt = """You are a Youtube video transcript summarizer. Summarize the following transcript into concise bullet points highlighting the key information and main ideas within 250 words. Transcript:"""

def extract_video_id(url):
    if "v=" in url:
        return url.split("v=")[1].split("&")[0]
    return None

def extract_transcript_with_ytdlp(video_id):
    """Fallback method using yt-dlp to fetch subtitles"""
    try:
        ydl_opts = {
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en'],
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(f'https://www.youtube.com/watch?v={video_id}', download=False)
            
            # Try to get English subtitles
            subtitles = info.get('subtitles', {}).get('en') or info.get('automatic_captions', {}).get('en')
            
            if not subtitles:
                return None
            
            # Find JSON3 format (best for text extraction)
            json3_subtitle = None
            for sub in subtitles:
                if sub.get('ext') == 'json3':
                    json3_subtitle = sub
                    break
            
            if not json3_subtitle:
                # Try first available subtitle
                json3_subtitle = subtitles[0]
            
            # Download the subtitle data
            import urllib.request
            with urllib.request.urlopen(json3_subtitle['url']) as response:
                data = json.loads(response.read().decode('utf-8'))
            
            # Extract text from JSON3 format
            text_parts = []
            if 'events' in data:
                for event in data['events']:
                    if 'segs' in event:
                        for seg in event['segs']:
                            if 'utf8' in seg:
                                text_parts.append(seg['utf8'])
            
            transcript_text = ' '.join(text_parts).strip()
            return transcript_text if transcript_text else None
            
    except Exception as e:
        return None

def extract_transcript_details(video_id):
    try:
        # Create API instance (required for v1.x)
        api = YouTubeTranscriptApi()
        
        # Try multiple strategies to fetch transcript
        transcript_text = None
        errors = []
        
        # Strategy 1: Try English
        try:
            result = api.fetch(video_id, languages=['en'])
            if result and result.snippets:
                raw_data = result.to_raw_data()
                transcript_text = " ".join([item.get('text', '') for item in raw_data])
        except Exception as e:
            errors.append(f"English: {str(e)[:100]}")
        
        # Strategy 2: Try auto-generated English if first failed
        if not transcript_text:
            try:
                result = api.fetch(video_id, languages=['en-US', 'en-GB'])
                if result and result.snippets:
                    raw_data = result.to_raw_data()
                    transcript_text = " ".join([item.get('text', '') for item in raw_data])
            except Exception as e:
                errors.append(f"en-US/en-GB: {str(e)[:100]}")
        
        # Strategy 3: Try any available language
        if not transcript_text:
            try:
                # Get list of available transcripts
                transcript_list = api.list(video_id)
                if transcript_list and len(transcript_list) > 0:
                    # Try the first available transcript
                    first_transcript = transcript_list[0]
                    result = api.fetch(video_id, languages=[first_transcript.language_code])
                    if result and result.snippets:
                        raw_data = result.to_raw_data()
                        transcript_text = " ".join([item.get('text', '') for item in raw_data])
            except Exception as e:
                errors.append(f"Any language: {str(e)[:100]}")
        
        # Strategy 4: Fallback to yt-dlp if transcript API failed due to blocking
        if not transcript_text and any("blocking" in str(e).lower() or "ip" in str(e).lower() for e in errors):
            try:
                transcript_text = extract_transcript_with_ytdlp(video_id)
                if transcript_text:
                    errors = []  # Clear errors since yt-dlp worked
            except Exception as e:
                errors.append(f"yt-dlp: {str(e)[:100]}")
        
        if transcript_text and len(transcript_text.strip()) > 0:
            return transcript_text
        
        # If all strategies failed, check if it's an IP block
        if any("blocking" in str(e).lower() or "ip" in str(e).lower() for e in errors):
            return """⚠️ YouTube is temporarily blocking transcript requests from your network.

This happens when too many requests are made in a short time. Solutions:

1. **Wait 5-10 minutes** and try again
2. **Restart your router** to get a new IP address  
3. **Use a VPN** or different network
4. **Try later** when the rate limit resets

Your app code is working correctly - this is a YouTube API limitation."""
        
        return f"Transcript is empty or unavailable. Errors: {'; '.join(errors[:2])}"
        
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable) as e:
        return f"Transcript unavailable: {str(e)}"
    except Exception as e:
        error_msg = str(e)
        if "blocking" in error_msg.lower() or "ip" in error_msg.lower():
            return """⚠️ YouTube is blocking requests from your IP. Wait 10 minutes and try again, or use a VPN."""
        return f"Error fetching transcript: {error_msg[:200]}"


def generate_gemini_content(transcript_text, prompt):
    if not api_key:
        return "Model API key not configured. Set `gemini_api_key` in your environment."

    # keep the prompt + transcript to a reasonable size
    full_prompt = prompt + transcript_text
    if len(full_prompt) > 30000:
        full_prompt = full_prompt[:30000]

    try:
        # Prefer top-level convenience method if available
        if hasattr(genai, "generate"):
            try:
                response = genai.generate(model="gemini-2.5-flash", prompt=full_prompt)
                # response may have different shapes depending on sdk version
                if hasattr(response, "text"):
                    return response.text
                if hasattr(response, "candidates") and response.candidates:
                    return getattr(response.candidates[0], "output", str(response.candidates[0]))
                return str(response)
            except Exception:
                # fall through to other API style
                pass

        # Fallback to GenerativeModel API
        model = genai.GenerativeModel("gemini-2.5-flash")
        response = model.generate_content(full_prompt)
        # try common attributes for returned content
        if hasattr(response, "text"):
            return response.text
        if hasattr(response, "content"):
            return response.content
        return str(response)
    except Exception as e:
        return f"Model request failed: {str(e)}"

st.title("YouTube Video Transcript to Detailed Notes Summarizer")
youtube_link = st.text_input("Enter YouTube Video URL:")

if youtube_link:
    video_id = extract_video_id(youtube_link)
    if video_id is None:
        st.error("Only full YouTube links are supported. Use links containing v= parameter.")
        st.stop()
    st.image(f"https://img.youtube.com/vi/{video_id}/0.jpg", use_column_width=True)

if st.button("Generate Summary"):
    video_id = extract_video_id(youtube_link)
    
    # Add a small delay to avoid rapid-fire requests
    if 'last_request_time' in st.session_state:
        elapsed = time.time() - st.session_state.last_request_time
        if elapsed < 3:  # Minimum 3 seconds between requests
            st.warning(f"Please wait {int(3 - elapsed)} more seconds before making another request.")
            st.stop()
    
    st.session_state.last_request_time = time.time()
    
    with st.spinner("Extracting transcript..."):
        transcript_text = extract_transcript_details(video_id)

    if transcript_text.startswith("Transcript disabled") or \
       transcript_text.startswith("No transcript") or \
       transcript_text.startswith("Video unavailable") or \
       transcript_text.startswith("Error") or \
       transcript_text.startswith("⚠️"):
        st.error(transcript_text)
    else:
        with st.spinner("Generating summary with AI..."):
            summary = generate_gemini_content(transcript_text, prompt)
        st.markdown("### Summary:")
        st.write(summary)

