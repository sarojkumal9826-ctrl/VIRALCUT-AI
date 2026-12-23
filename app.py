import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import requests
import streamlit as st

st.set_page_config(page_title="VIRALCUT AI 2.0", page_icon="✂️", layout="centered")

st.markdown("""
<style>
.block-container {max-width: 900px; padding-top: 1rem; padding-bottom: 3rem;}
.hero {padding: 1.35rem; border-radius: 20px; background:linear-gradient(135deg,#111827,#243b5a); color:white;}
div.stButton>button, div.stDownloadButton>button {width:100%; border-radius:12px; min-height:2.8rem;}
.note {font-size:.88rem; color:#9ca3af;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
<h1>✂️ VIRALCUT AI 2.0</h1>
<p>YouTube link analysis + authorized video clipping</p>
<p class="note">Mobile-friendly • 9:16 • MP4 • multi-clip export</p>
</div>
""", unsafe_allow_html=True)

def parse_youtube_url(url: str):
    raw = (url or "").strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = "https://" + raw
    try:
        p = urlparse(raw)
        host = (p.netloc or "").lower().split(":")[0]
        vid = ""
        if host in {"youtu.be", "www.youtu.be"}:
            vid = p.path.strip("/").split("/")[0]
        elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
            if p.path == "/watch":
                vid = parse_qs(p.query).get("v", [""])[0]
            elif p.path.startswith(("/shorts/", "/embed/", "/live/")):
                parts = p.path.strip("/").split("/")
                vid = parts[1] if len(parts) > 1 else ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            return vid
    except Exception:
        pass
    return None

def get_youtube_metadata(video_id):
    endpoint = "https://www.youtube.com/oembed"
    response = requests.get(
        endpoint,
        params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
        timeout=15,
        headers={"User-Agent": "VIRALCUT-AI/2.0"}
    )
    response.raise_for_status()
    data = response.json()
    return data.get("title", "YouTube video"), data.get("author_name", "Unknown creator"), data.get("thumbnail_url")

def run_cmd(cmd):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-1800:] or "Media processing command failed.")
    return result.stdout.strip()

def media_duration(path):
    out = run_cmd([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path)
    ])
    return float(out)

def choose_highlights(video_path, clip_seconds, number_of_clips):
    """Optional transcript-based suggestions. Falls back to evenly spaced segments."""
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(video_path), vad_filter=True)
        candidates = []
        for seg in segments:
            text = (seg.text or "").strip()
            if not text:
                continue
            words = re.findall(r"\w+", text)
            score = min(len(words), 24) + min(len(text), 140) / 18
            if "?" in text or "!" in text:
                score += 2.5
            center = (float(seg.start) + float(seg.end)) / 2
            start = max(0, center - clip_seconds / 2)
            candidates.append((start, score, text))
        candidates.sort(key=lambda x: x[1], reverse=True)
        chosen = []
        for item in candidates:
            if all(abs(item[0] - prev[0]) > clip_seconds * 0.85 for prev in chosen):
                chosen.append(item)
            if len(chosen) >= number_of_clips:
                break
        return sorted(chosen, key=lambda x: x[0]), "Transcript-based suggestions"
    except Exception:
        return [], "Transcript model unavailable; using evenly spaced suggestions"

def render_clip(source, destination, start, length, output_size):
    # Center crop to a 9:16 frame, then scale to output dimensions.
    width, height = output_size
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1"
    )
    run_cmd([
        "ffmpeg", "-y", "-ss", f"{start:.3f}", "-i", str(source),
        "-t", f"{length:.3f}", "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(destination)
    ])

st.subheader("1. Paste a YouTube link")
youtube_url = st.text_input("YouTube URL", placeholder="https://youtu.be/XXXXXXXXXXX")
video_id = parse_youtube_url(youtube_url)

if youtube_url:
    if not video_id:
        st.error("That URL does not look like a supported YouTube video link.")
    else:
        st.success("YouTube link recognized.")
        if st.button("🔎 Read video information"):
            try:
                with st.spinner("Reading public video information..."):
                    title, creator, thumbnail = get_youtube_metadata(video_id)
                st.session_state["yt_meta"] = {"title": title, "creator": creator, "thumbnail": thumbnail}
            except Exception as exc:
                st.warning("Could not read video information. The video may be private, restricted, unavailable, or the service may be temporarily blocked.")
        meta = st.session_state.get("yt_meta")
        if meta:
            st.markdown(f"**Video:** {meta['title']}")
            st.caption(f"Channel: {meta['creator']}")
        st.info(
            "The YouTube link is used to identify the video and show public metadata. "
            "YouTube's official API does not provide the original MP4 file for arbitrary videos. "
            "For clipping, provide the original file that you own or have permission to edit."
        )

st.subheader("2. Add the authorized video source")
uploaded = st.file_uploader(
    "Upload the original video file",
    type=["mp4", "mov", "mkv", "webm"],
    help="Use your own video or a file you have permission to edit."
)
st.caption("For your own channel, use the download/export option available in YouTube Studio, then upload that file here.")

st.subheader("3. Clip settings")
col1, col2 = st.columns(2)
with col1:
    clip_seconds = st.slider("Clip length", min_value=15, max_value=60, value=30, step=5)
with col2:
    clip_count = st.slider("Number of clips", min_value=1, max_value=8, value=4)
resolution = st.selectbox("Vertical quality", ["1080 × 1920", "720 × 1280"], index=0)
use_transcript = st.checkbox("Use speech transcript to suggest highlights (slower)", value=True)

if st.button("✨ Analyze and create vertical clips", type="primary", disabled=(uploaded is None)):
    workdir = Path(tempfile.mkdtemp(prefix="viralcut2_"))
    source = workdir / uploaded.name
    source.write_bytes(uploaded.getbuffer())
    try:
        with st.spinner("Checking video file..."):
            duration = media_duration(source)
        if duration < clip_seconds:
            st.error(f"This video is {duration:.1f} seconds long. Choose a shorter clip length.")
            st.stop()

        suggestions = []
        method = "Evenly spaced suggestions"
        if use_transcript:
            with st.spinner("Analyzing speech. The first run may take longer while the small speech model loads..."):
                suggestions, method = choose_highlights(source, clip_seconds, clip_count)

        if not suggestions:
            count = min(clip_count, max(1, int(duration // clip_seconds)))
            for i in range(count):
                start = (duration - clip_seconds) * (i + 0.5) / count
                suggestions.append((max(0, start), 0, "Suggested segment"))

        outdir = workdir / "clips"
        outdir.mkdir()
        w, h = (1080, 1920) if resolution.startswith("1080") else (720, 1280)
        progress = st.progress(0)
        outputs = []
        for i, (start, score, excerpt) in enumerate(suggestions, start=1):
            start = min(max(0, start), max(0, duration - clip_seconds))
            target = outdir / f"viralcut_clip_{i:02d}.mp4"
            with st.spinner(f"Rendering clip {i} of {len(suggestions)}..."):
                render_clip(source, target, start, min(clip_seconds, duration - start), (w, h))
            outputs.append((target, start, excerpt))
            progress.progress(i / len(suggestions))

        st.success(f"Created {len(outputs)} vertical clips.")
        st.caption(f"Suggestion method: {method}. These are candidate moments, not guaranteed viral predictions.")
        for i, (path, start, excerpt) in enumerate(outputs, start=1):
            st.markdown(f"**Clip {i} · starts at {int(start//60):02d}:{int(start%60):02d}**")
            if excerpt and excerpt != "Suggested segment":
                st.caption(excerpt[:220])
            st.video(str(path))
            st.download_button(
                f"⬇️ Download clip {i}", path.read_bytes(),
                file_name=path.name, mime="video/mp4", key=f"clip_download_{i}"
            )

        archive = workdir / "VIRALCUT_AI_Clips.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            for path, _, _ in outputs:
                zf.write(path, path.name)
        st.download_button(
            "⬇️ Download all clips (ZIP)", archive.read_bytes(),
            file_name="VIRALCUT_AI_Clips.zip", mime="application/zip"
        )
    except Exception as exc:
        st.error(f"Processing error: {exc}")
        st.info("Try a shorter MP4 file. Free hosting may have CPU, memory, runtime, and upload limits.")

with st.expander("What this version can and cannot do"):
    st.write(
        "- Reads public YouTube metadata when available.\n"
        "- Processes an uploaded authorized source file into vertical MP4 clips.\n"
        "- Can use a small speech model to suggest candidate moments; this is a basic heuristic, not a true viral prediction model.\n"
        "- Uses a centered 9:16 crop. Automatic face tracking and animated captions are not included in this version.\n"
        "- Does not download or extract video files from YouTube URLs."
    )
with st.expander("Privacy and copyright"):
    st.write(
        "Only upload videos you own or have permission to edit. Uploaded files are handled in the app's temporary runtime workspace. "
        "Do not upload private or sensitive footage. Community Cloud has resource limits and may restart or clear temporary files."
    )
