import os, re, math, subprocess, tempfile, zipfile
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="VIRALCUT AI", page_icon="✂️", layout="centered")

st.markdown("""
<style>
.block-container {max-width: 850px; padding-top: 1.2rem; padding-bottom: 3rem;}
.hero {padding: 1.2rem; border-radius: 18px; background: linear-gradient(135deg,#101827,#263b58); color:white;}
.small {color:#9aa4b2;font-size:.88rem}
div.stButton>button {width:100%; border-radius:12px; min-height:2.8rem;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="hero"><h1>✂️ VIRALCUT AI</h1><p>Turn your authorized long videos into vertical clips.</p><p class="small">Mobile-friendly • 9:16 • MP4 export</p></div>', unsafe_allow_html=True)
st.write("")

def valid_youtube(url):
    """Accept standard YouTube watch, short-link, Shorts, and embed URLs."""
    from urllib.parse import urlparse, parse_qs
    raw = url.strip()
    if not raw:
        return False
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parsed = urlparse(raw)
        host = (parsed.netloc or "").lower().split(":")[0]
        if host in ("youtu.be", "www.youtu.be"):
            video_id = parsed.path.strip("/").split("/")[0]
        elif host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [""])[0]
            elif parsed.path.startswith(("/shorts/", "/embed/", "/live/")):
                video_id = parsed.path.split("/")[2] if len(parsed.path.split("/")) > 2 else ""
            else:
                return False
        else:
            return False
        return bool(re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id))
    except Exception:
        return False

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2500:])
    return p

def get_duration(path):
    p = run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)])
    return float(p.stdout.strip())

def transcript_highlights(path, clip_len, max_clips):
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(path), vad_filter=True)
        rows = []
        for s in segments:
            txt = (s.text or "").strip()
            if not txt:
                continue
            # Simple language-neutral heuristic: prefer expressive/complete phrases.
            words = re.findall(r"\w+", txt)
            score = min(len(words), 22) + min(len(txt), 130) / 15
            if "?" in txt or "!" in txt:
                score += 3
            rows.append((max(0, s.start), max(s.end, s.start + 1), score, txt))
        if not rows:
            return []
        candidates = []
        for i, (start, end, score, txt) in enumerate(rows):
            center = (start + end) / 2
            stt = max(0, center - clip_len/2)
            candidates.append((stt, score, txt))
        candidates.sort(key=lambda x: x[1], reverse=True)
        chosen = []
        for start, score, txt in candidates:
            if all(abs(start - old[0]) >= clip_len * 0.8 for old in chosen):
                chosen.append((start, score, txt))
            if len(chosen) >= max_clips:
                break
        return sorted(chosen)
    except Exception as e:
        st.warning("Automatic transcript analysis was unavailable. Using evenly spaced clip suggestions instead.")
        return []

def make_clip(src, out, start, length):
    # Center-crop to 9:16, scale to 1080x1920, preserve audio.
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    run(["ffmpeg","-y","-ss",str(start),"-i",str(src),"-t",str(length),
         "-vf",vf,"-c:v","libx264","-preset","veryfast","-crf","23",
         "-c:a","aac","-b:a","128k","-movflags","+faststart",str(out)])

st.subheader("1. Add your YouTube link")
yt_url = st.text_input("YouTube URL (reference only)", placeholder="https://youtu.be/your-video-id")
if yt_url:
    if valid_youtube(yt_url):
        st.success("YouTube link recognized.")
        st.caption("For copyright and YouTube Terms compliance, this app does not download or rip YouTube videos. Upload a video file you own or have permission to edit.")
    else:
        st.error("Please enter a valid YouTube watch, youtu.be, or Shorts link.")

st.subheader("2. Upload the video file")
uploaded = st.file_uploader("Choose an authorized video file", type=["mp4","mov","mkv","webm"])
clip_len = st.slider("Clip length (seconds)", 15, 60, 30)
max_clips = st.slider("Number of clips", 1, 8, 4)
st.caption("Tip: For a YouTube video you own, use YouTube Studio's official download option when available, then upload that file here.")

if st.button("✨ Find highlights and create 9:16 clips", type="primary", disabled=uploaded is None):
    work = Path(tempfile.mkdtemp(prefix="viralcut_"))
    src = work / uploaded.name
    src.write_bytes(uploaded.getbuffer())
    try:
        duration = get_duration(src)
        if duration <= 0:
            st.error("Could not read video duration.")
            st.stop()
        if duration < clip_len:
            st.error(f"Video is shorter than the selected {clip_len}-second clip length.")
            st.stop()

        with st.spinner("Analyzing video and preparing clip suggestions..."):
            picks = transcript_highlights(src, clip_len, max_clips)
            if not picks:
                # Evenly distributed fallback; not a claim of semantic AI detection.
                count = min(max_clips, max(1, int(duration // clip_len)))
                picks = []
                for i in range(count):
                    start = max(0, min(duration-clip_len, (duration-clip_len) * (i+0.5) / count))
                    picks.append((start, 0, "Suggested segment"))

            outdir = work / "clips"
            outdir.mkdir()
            made = []
            progress = st.progress(0)
            for i, item in enumerate(picks, 1):
                start, score, label = item
                out = outdir / f"viralcut_clip_{i:02d}.mp4"
                make_clip(src, out, start, min(clip_len, duration-start))
                made.append(out)
                progress.progress(i/len(picks))

        st.success(f"Created {len(made)} vertical clips.")
        for i, path in enumerate(made, 1):
            st.markdown(f"**Clip {i}**")
            st.video(str(path))
            st.download_button(f"⬇️ Download Clip {i}", path.read_bytes(), file_name=path.name, mime="video/mp4", key=f"dl{i}")

        bundle = work / "VIRALCUT_AI_clips.zip"
        with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as z:
            for p in made:
                z.write(p, p.name)
        st.download_button("⬇️ Download all clips (ZIP)", bundle.read_bytes(),
                           file_name="VIRALCUT_AI_clips.zip", mime="application/zip")
    except Exception as e:
        st.error(f"Processing failed: {e}")
        st.info("Try a smaller MP4 file or a shorter video. The hosting server must have FFmpeg installed.")

with st.expander("How highlight selection works"):
    st.write("When faster-whisper is available, the app transcribes speech and ranks candidate moments using simple text heuristics. This is a starter highlight detector, not a guaranteed viral predictor. If transcription is unavailable, it creates evenly spaced suggestions.")
with st.expander("Privacy and copyright"):
    st.write("Uploaded videos are processed in the running app's temporary workspace. Do not upload private videos or content you do not own or have permission to edit. Streamlit-hosted apps have resource and upload limits.")
