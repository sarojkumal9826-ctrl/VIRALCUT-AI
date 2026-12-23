# VIRALCUT AI

A mobile-friendly Streamlit starter app that turns an **authorized video file** into 9:16 MP4 clips. A YouTube URL is accepted as a reference, but the app intentionally does not download/rip YouTube videos.

## Run locally
1. Install Python 3.10 or 3.11.
2. Install FFmpeg and ensure `ffmpeg` and `ffprobe` are on PATH.
3. In this folder run:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Open the local URL shown by Streamlit. For phone testing, put phone and computer on the same Wi-Fi and open the network URL shown by Streamlit.

## Deploy free-first on Streamlit Community Cloud
1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and `packages.txt`.
2. Open https://share.streamlit.io/ and deploy the repository with `app.py` as the entry point.
3. Open the deployed app on your Android browser.

Free hosting has CPU, memory, file-size, and sleep limits. Large videos may fail or take a long time. Start with short MP4 files.

## Important
- Paste the YouTube URL for reference, then upload the corresponding video file that you own or are authorized to edit.
- For your own YouTube upload, use YouTube Studio's official download option where available.
- Do not use this app to download or redistribute other creators' copyrighted videos without permission.
- The highlight detector is a basic prototype, not a guarantee of viral performance.
