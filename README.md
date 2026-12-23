# VIRALCUT AI 2.0

Mobile-friendly Streamlit app with:
- YouTube URL validation and public metadata lookup via YouTube oEmbed
- Upload of an authorized original video file
- Optional speech-transcript-based highlight suggestions (faster-whisper tiny)
- Center-cropped 9:16 MP4 rendering with FFmpeg
- Individual MP4 downloads and ZIP export

## Important YouTube limitation
A YouTube URL or the official YouTube Data API does not provide the original MP4 file for arbitrary public videos. This app intentionally does not rip/download YouTube videos. For your own content, use the official download/export option available in YouTube Studio, then upload the authorized source file.

## Run locally
1. Install Python 3.10 or 3.11.
2. Install FFmpeg and ensure `ffmpeg` and `ffprobe` are available on PATH.
3. In this folder:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```

## Deploy to Streamlit Community Cloud
1. Upload `app.py`, `requirements.txt`, and `packages.txt` to a GitHub repository.
2. Deploy the repository at https://share.streamlit.io/
3. Set `app.py` as the main file.
4. After updates, commit changes to GitHub and restart/reboot the app if needed.

## Free hosting notes
Speech model installation and processing can be slow on free CPU. Large files may exceed hosting limits. If Whisper cannot load, the app falls back to evenly spaced segments. This is a starter system, not a guarantee of viral performance.
