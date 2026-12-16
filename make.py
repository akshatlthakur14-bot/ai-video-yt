#!/usr/bin/env python3
"""One command in, one short video out.

    python make.py "why chai costs ₹10"     # a topic you choose
    python make.py                           # Claude picks a fresh topic for the niche
    python make.py --next                    # next unused line from topics.txt (for the scheduled run)
    python make.py --script examples/sample_script.json   # skip the LLM, use a script file

Pipeline: topic -> script (claude -p) -> voice (edge-tts, word timings)
          -> visuals (Pexels portrait stock, gradient fallback) -> captions (ASS, word-by-word)
          -> output/<slug>.mp4 (1080x1920, 30fps) + output/<slug>.json (post caption, script)
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
CACHE = ROOT / ".cache"
FONTS = ROOT / "assets" / "fonts"
MUSIC = ROOT / "assets" / "music"
HISTORY = OUT / "history.json"
W, H, FPS = 1080, 1920, 30
CUT_EVERY = 2.8  # seconds per visual cut


# ---------------------------------------------------------------- utilities
def log(step: str, msg: str) -> None:
    print(f"\033[92m[{step}]\033[0m {msg}", flush=True)


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"command failed: {' '.join(cmd[:6])}...\n{r.stderr[-2000:]}")


def probe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def slugify(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:50] or "video"


def history() -> list[dict]:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


# ---------------------------------------------------------------- 1. script
SCRIPT_PROMPT = """You write scripts for a short-form vertical video page.

Page: {page_name}
Niche: {niche}
Audience: {audience}
Voice and tone: {tone}
Topic: {topic}

Rules:
- 55 to 75 spoken words in total (about 25 seconds).
- "hook": one punchy line, under 12 words, that creates curiosity in the first 2 seconds. No "Did you know".
- "body": 3 to 5 short sentences. One idea only. Concrete numbers, names, places. Must be true; if unsure, leave it out.
- "payoff": one line that answers the hook.
- "cta": a short follow line that names the page, under 10 words.
- "title": 2 to 5 words for an on-screen title card.
- "search_terms": 4 to 6 short English stock-footage queries (2-3 words each) that match the script, visual not abstract.
- "post_caption": the caption for the post, one line plus 3 to 5 hashtags.
No emojis inside spoken lines. Write numbers the way they should be spoken.

Return ONLY a JSON object with keys: title, hook, body (array of strings), payoff, cta, search_terms (array), post_caption."""

TOPIC_PROMPT = """Suggest ONE fresh topic for a short-form video page.
Page: {page_name}. Niche: {niche}. Audience: {audience}.
Already covered (do not repeat): {done}
Return only the topic as one short line, no quotes."""


def claude(prompt: str) -> str:
    if not shutil.which("claude"):
        sys.exit("`claude` CLI not found. Install Claude Code, or pass --script path/to/script.json")
    r = subprocess.run(["claude", "-p", prompt], capture_output=True, text=True, timeout=240)
    if r.returncode != 0:
        sys.exit(f"claude -p failed:\n{r.stderr[-1500:]}")
    return r.stdout.strip()


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"no JSON in model output:\n{text[:500]}")
    return json.loads(m.group(0))


def write_script(topic: str, page: dict) -> dict:
    prompt = SCRIPT_PROMPT.format(topic=topic, **page)
    for attempt in range(2):
        try:
            s = parse_json(claude(prompt))
            assert s["hook"] and s["body"] and s["search_terms"]
            return s
        except (ValueError, KeyError, AssertionError, json.JSONDecodeError) as e:
            log("script", f"retrying ({e.__class__.__name__})")
    sys.exit("could not get a valid script from claude after 2 tries")


def spoken_lines(s: dict) -> list[str]:
    return [s["hook"], *s["body"], s["payoff"], s["cta"]]


# ---------------------------------------------------------------- 2. voice
async def _tts(text: str, voice: str, rate: str, mp3: Path) -> list[dict]:
    import edge_tts
    import edge_tts.communicate as etc
    if os.environ.get("SSL_CERT_FILE"):  # corporate/school proxies re-sign TLS
        import ssl
        etc.SSL_CTX = ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"])
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    words, audio = [], bytearray()
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary", proxy=proxy)
    async for ch in comm.stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            start = ch["offset"] / 1e7
            words.append({"w": ch["text"], "start": start, "end": start + ch["duration"] / 1e7})
    mp3.write_bytes(bytes(audio))
    return words


def estimate_words(text: str, wps: float = 2.7) -> list[dict]:
    """Offline fallback: evenly timed words over silence (lets you test visuals without TTS)."""
    out, t = [], 0.3
    for w in text.split():
        d = max(0.18, len(w) / (wps * 5))
        out.append({"w": w.strip(".,!?;:\"'"), "start": t, "end": t + d})
        t += d + (0.25 if w[-1] in ".!?" else 0.04)
    return out


def make_voice(s: dict, page: dict, work: Path, offline: bool) -> tuple[Path, list[dict], float]:
    text = " ".join(spoken_lines(s))
    mp3 = work / "voice.mp3"
    if offline:
        words = estimate_words(text)
        dur = words[-1]["end"] + 0.8
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{dur:.2f}", str(mp3)])
        return mp3, words, dur
    words = asyncio.run(_tts(text, page["voice"], page.get("rate", "+8%"), mp3))
    if not words:
        sys.exit("edge-tts returned no word timings")
    return mp3, words, probe_duration(mp3) + 0.5


# ---------------------------------------------------------------- 3. visuals
def pexels_clip(query: str, used: set[int]) -> Path | None:
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return None
    import requests
    try:
        r = requests.get("https://api.pexels.com/videos/search",
                         params={"query": query, "orientation": "portrait", "size": "medium", "per_page": 8},
                         headers={"Authorization": key}, timeout=20)
        r.raise_for_status()
    except Exception as e:  # network / quota: fall back, don't die
        log("visuals", f"pexels failed for '{query}': {e}")
        return None
    for v in r.json().get("videos", []):
        if v["id"] in used or v.get("duration", 0) < 4:
            continue
        files = [f for f in v["video_files"] if f.get("height") and f["height"] >= f.get("width", 0)
                 and f["height"] >= 1280 and f.get("file_type") == "video/mp4"]
        if not files:
            continue
        best = min(files, key=lambda f: abs(f["height"] - 1920))
        dest = CACHE / f"pexels_{v['id']}_{best['height']}.mp4"
        if not dest.exists():
            CACHE.mkdir(exist_ok=True)
            with requests.get(best["link"], stream=True, timeout=60) as d:
                d.raise_for_status()
                with open(dest, "wb") as fh:
                    for chunk in d.iter_content(1 << 16):
                        fh.write(chunk)
        used.add(v["id"])
        return dest
    return None


PALETTES = [("0x0f2027", "0x2c5364"), ("0x1a0b2e", "0x7b2ff7"), ("0x141e30", "0x243b55"),
            ("0x232526", "0x414345"), ("0x0b3d2e", "0x1d976c")]


def render_segments(clips: list[Path | None], total: float, work: Path) -> Path:
    n = max(1, math.ceil(total / CUT_EVERY))
    seg_len = total / n
    parts = []
    base = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
            f"eq=brightness=-0.06:saturation=1.1")
    for i in range(n):
        clip = clips[i % len(clips)]
        out = work / f"seg{i:03d}.mp4"
        # slow push-in on every cut keeps motion alive
        zoom = (f",scale=w='iw*(1+0.06*t/{seg_len:.2f})':h=-2:eval=frame,crop={W}:{H}")
        if clip:
            src_len = probe_duration(clip)
            off = ((i // len(clips)) * seg_len) % max(0.1, src_len - seg_len)
            cmd = ["ffmpeg", "-y", "-ss", f"{off:.2f}", "-t", f"{seg_len:.3f}", "-i", str(clip),
                   "-vf", base + zoom]
        else:
            c0, c1 = PALETTES[i % len(PALETTES)]
            cmd = ["ffmpeg", "-y", "-f", "lavfi", "-t", f"{seg_len:.3f}",
                   "-i", f"gradients=s={W}x{H}:c0={c0}:c1={c1}:x0=0:y0=0:x1={W}:y1={H}:speed=0.015:r={FPS}",
                   "-vf", f"setsar=1,fps={FPS}"]
        cmd += ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)]
        run(cmd)
        parts.append(out)
    lst = work / "segments.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
    joined = work / "visuals.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
    return joined


# ---------------------------------------------------------------- 4. captions
def ass_time(t: float) -> str:
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def ass_escape(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def chunk_words(words: list[dict], max_words: int = 3) -> list[list[dict]]:
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["start"] - w["end"] if i + 1 < len(words) else 0
        if len(cur) >= max_words or w["w"].rstrip()[-1:] in ".!?," or gap > 0.3:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def build_ass(words: list[dict], s: dict, page: dict, total: float, path: Path) -> None:
    hexrgb = page.get("accent", "#D4F526").lstrip("#")
    bgr = hexrgb[4:6] + hexrgb[2:4] + hexrgb[0:2]  # ASS colours are BGR
    accent, accent_inline = f"&H00{bgr}", f"&H{bgr}&"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Anton,124,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,1,0,1,7,3,5,80,80,0,1
Style: Title,Anton,128,{accent},&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,6,0,8,80,80,260,1
Style: Brand,Anton,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,2,0,3,10,0,8,80,80,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    # brand tag for the whole video, title card for the hook window
    ev.append(f"Dialogue: 2,{ass_time(0)},{ass_time(total)},Brand,,0,0,0,,{ass_escape(page['page_name'].upper())}")
    if s.get("title"):
        ev.append(f"Dialogue: 2,{ass_time(0)},{ass_time(2.6)},Title,,0,0,0,,"
                  r"{\fad(80,250)\fscx70\fscy70\t(0,160,\fscx100\fscy100)}" + ass_escape(s["title"].upper()))
    chunks = chunk_words(words)
    for ci, ch in enumerate(chunks):
        chunk_end = chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else total
        for wi, w in enumerate(ch):
            start = w["start"]
            end = ch[wi + 1]["start"] if wi + 1 < len(ch) else chunk_end
            pop = r"{\fscx85\fscy85\t(0,90,\fscx100\fscy100)}" if wi == 0 else ""
            text = " ".join(
                (r"{\c" + accent_inline + r"}" + ass_escape(x["w"].upper()) + r"{\c&HFFFFFF&}") if j == wi
                else ass_escape(x["w"].upper())
                for j, x in enumerate(ch))
            # captions sit in the lower-middle, above platform UI
            ev.append(f"Dialogue: 1,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,"
                      r"{\pos(540,1250)}" + pop + text)
    path.write_text(header + "\n".join(ev) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- 5. assemble
def assemble(visuals: Path, voice: Path, ass: Path, total: float, out: Path) -> None:
    music = sorted(MUSIC.glob("*.mp3")) if MUSIC.exists() else []
    sub = f"subtitles=filename='{ass.as_posix()}':fontsdir='{FONTS.as_posix()}'"
    cmd = ["ffmpeg", "-y", "-i", str(visuals), "-i", str(voice)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music[0])]
        afilter = ("[1:a]aresample=44100,volume=1.0[v];[2:a]aresample=44100,volume=0.12[m];"
                   "[v][m]amix=inputs=2:duration=first:dropout_transition=0,apad[a]")
    else:
        afilter = "[1:a]aresample=44100,apad[a]"
    cmd += ["-filter_complex", f"[0:v]{sub}[vout];{afilter}", "-map", "[vout]", "-map", "[a]",
            "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", str(out)]
    run(cmd)


# ---------------------------------------------------------------- main
def main() -> None:
    load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic", nargs="?", help="topic for this video (omit to let Claude pick)")
    ap.add_argument("--next", action="store_true", help="use the next unused line of topics.txt")
    ap.add_argument("--script", type=Path, help="use this script JSON instead of calling claude")
    ap.add_argument("--offline", action="store_true", help="no TTS, no Pexels: silent test render")
    ap.add_argument("--keep", action="store_true", help="keep the temp work folder")
    a = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found: install ffmpeg first")
    page = json.loads((ROOT / "page.json").read_text())
    done = [h["topic"] for h in history()]

    # topic
    topic = a.topic
    if a.script:
        script = json.loads(a.script.read_text())
        topic = topic or script.get("topic") or script["title"]
    else:
        if a.next:
            todo = [t.strip() for t in (ROOT / "topics.txt").read_text().splitlines()
                    if t.strip() and not t.startswith("#") and t.strip() not in done]
            topic = todo[0] if todo else None
        if not topic:
            topic = claude(TOPIC_PROMPT.format(done="; ".join(done[-30:]) or "nothing yet", **page)).splitlines()[0]
        log("topic", topic)
        log("script", "writing with claude -p ...")
        script = write_script(topic, page)
    log("script", " | ".join(spoken_lines(script)))

    OUT.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    slug = f"{stamp}-{slugify(topic)}"
    work = Path(tempfile.mkdtemp(prefix="vid-"))
    try:
        log("voice", "offline (silent)" if a.offline else f"edge-tts {page['voice']}")
        voice, words, total = make_voice(script, page, work, a.offline)
        log("voice", f"{len(words)} words, {total:.1f}s")

        log("visuals", "pexels" if os.environ.get("PEXELS_API_KEY") and not a.offline else "gradient fallback")
        used: set[int] = set()
        clips = [None if a.offline else pexels_clip(q, used) for q in script["search_terms"]]
        if any(clips):
            clips = [c for c in clips if c]
        log("visuals", f"{sum(1 for c in clips if c)} stock clips")
        visuals = render_segments(clips, total, work)

        log("captions", "word-by-word ASS")
        ass = work / "captions.ass"
        build_ass(words, script, page, total, ass)

        out = OUT / f"{slug}.mp4"
        log("render", "ffmpeg 1080x1920 ...")
        assemble(visuals, voice, ass, total, out)
    finally:
        if a.keep:
            log("debug", f"work folder kept: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)

    meta = {"topic": topic, "created": stamp, "video": out.name, "duration_s": round(total, 1),
            "script": script, "offline": a.offline}
    (OUT / f"{slug}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    if not a.offline:
        h = history()
        h.append({"topic": topic, "video": out.name, "created": stamp})
        HISTORY.write_text(json.dumps(h, indent=2, ensure_ascii=False))
    log("done", f"{out.relative_to(ROOT)}  ({total:.1f}s)")
    log("post", script.get("post_caption", ""))


if __name__ == "__main__":
    main()
