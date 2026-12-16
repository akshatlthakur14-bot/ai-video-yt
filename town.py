#!/usr/bin/env python3
"""IN THIS TOWN: a Roblox-style "what-if world rule" story series. One command per step.

    python town.py new "In this town, every time you tell a lie, you shrink an inch"
        -> claude -p writes episodes/<slug>/episode.json (script + character bible + shot lists)
           and builds prompts/clip1..6.json, ready to paste into a video generator
    python town.py prompts episodes/<slug>      # rebuild the 6 JSON prompts + EPISODE.md after editing
    python town.py render  episodes/<slug>      # clips/clip1..6.mp4 + voiceover + captions -> output/<slug>.mp4
    python town.py all "topic"                  # new + render (placeholder visuals until clips exist)

Voice: ElevenLabs if ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are set, otherwise free edge-tts.
Each voiceover block is placed at the start of its 10-second clip, so the words line up with the shots.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

import make  # shared helpers: ffmpeg runner, TTS, captions
from make import FONTS, FPS, H, OUT, ROOT, W, log, run

SERIES = "In This Town"
CLIP_LEN = 10.0
LEAD_IN = 0.15
MAX_TEMPO = 1.2
EDGE_MAX_RATE = 45  # % faster speaking rate edge-tts may use to fit a block  # seconds of silence before each block's voiceover
EDGE_VOICE = os.environ.get("EDGE_VOICE", "en-US-AndrewMultilingualNeural")  # warm, confident

VISUAL_STYLE = ("Roblox in-engine gameplay look, classic blocky Roblox avatars with 2D decal faces that change "
                "expression, Bloxburg-style suburban town, bright saturated sunlight, soft bloom, candy-bright "
                "colors, smooth stiff blocky character animation")
AUDIO = "no voiceover, no dialogue, no music; light ambient SFX only"
NEGATIVE = ("captions, subtitles, on-screen text, readable signs, letters, watermark, logo, voiceover, narration, "
            "talking audio, music, realistic humans, smooth realistic skin, anime style, distorted limbs, extra "
            "fingers, melted faces, morphing characters, inconsistent outfits, blurry, low quality")
SHOT_KEYS = ["time", "shot_type", "camera_movement", "action", "facial_expression", "vfx", "transition_out"]

# ---------------------------------------------------------------- new episode (Phases 2 + 3 in one call)
EPISODE_PROMPT = """You are head writer, storyboard artist and video-prompt engineer for "IN THIS TOWN",
a vertical Roblox-style animated short series. Each ~60s episode is a "what-if world rule" story told by a
10-12 year old kid narrator (first person, past tense, short punchy sentences, a little funny then heartfelt).

Topic / rule: {topic}

SERIES DNA
- 6 clips x 10 seconds, 4-6 shots per clip, a hard cut every 1.5-2.5s. No text, signs, logos or dialogue in the visuals.
- Roblox in-engine look: classic blocky avatars, 2D decal faces that switch expression, cozy Bloxburg-style town
  (Tudor cottages, brick houses, lawns, picket fences, pine trees, pools, docks, school hallways, cozy interiors).
- Bright midday sun, golden hour on emotional beats; climax flips to night/storm/fire/rain, ending returns to warm light.
- VFX: white cartoon POOF cloud on every rule trigger, yellow sparkle stars, blue tears/sweat drops, red hearts,
  squash-and-stretch, frequent scale contrast.
- Camera: eye-level medium two-shots, punch-in close-ups on reactions, low-angle authority shots, high-angle on
  lonely characters, wide establishing shots, side tracking for action, prop inserts, POV through windows,
  slow push-ins on the narrator. Hard cuts only, soft fade on the final shot.
- Story: 0-3s HOOK (rule stated and shown) / 3-20s WORLD (3-4 quick examples) / 20-30s "But me? I was..." /
  30-40s CONFLICT / 40-50s CLIMAX (crisis, kid uses the rule bravely) / 50-60s TWIST + HEART (callback to hook).
- Voiceover: 150-165 words total, 6 blocks of 24-28 words, clip 1 starts with the rule line word for word.
  Plain spoken text, no emojis, no stage directions, numbers spelled out, "..." for pauses, blank line before big beats.
- Main character "Green Hat Kid", always exactly: {kid}
- Every other character gets one fixed outfit description, reused word for word.

Return ONLY a JSON object:
{{
 "episode_title": "...",
 "upload_title": "Shorts title with 1-2 emojis and #shorts #roblox #story",
 "rule": "the hook rule line",
 "characters": {{"Green Hat Kid": "<the exact text above>", "<Name>": "<fixed description>"}},
 "clips": [  // exactly 6
   {{"vo": "this clip's voiceover lines",
     "characters": ["names from characters"],
     "setting": "location + time of day + weather",
     "lighting": "...",
     "audio": "light ambient SFX for this clip",
     "shots": [["0.0-2.0s", "shot type", "camera movement", "precise blocky action", "decal face expression", "vfx", "hard cut"]]}}
 ],
 "editing_notes": ["where VO starts in each clip and which words hit which cut", "optional SFX list"],
 "consistency_tip": "Generate Clip 1 first, then use its best frame of the Green Hat Kid as the character reference image for Clips 2-6."
}}"""

KID = ("classic blocky Roblox avatar, lime-green hooded beanie shaped like a cute three-eyed alien with two pointed "
       "ear flaps and a small antenna, bright lime-green t-shirt, black pants, black shoes, peach-yellow skin, "
       "simple 2D decal face with big eyes and a small mouth")


def validate(ep: dict) -> None:
    assert len(ep["clips"]) == 6, "need exactly 6 clips"
    for i, c in enumerate(ep["clips"], 1):
        assert 4 <= len(c["shots"]) <= 6, f"clip {i}: need 4-6 shots"
        for n in c["characters"]:
            assert n in ep["characters"], f"clip {i}: '{n}' missing from character bible"
    words = sum(len(c["vo"].split()) for c in ep["clips"])
    if not 140 <= words <= 175:
        log("warn", f"voiceover is {words} words (target 150-165)")


def cmd_new(topic: str) -> Path:
    log("script", "claude -p is writing the episode (script, bible, 6 shot lists)...")
    for attempt in range(2):
        try:
            ep = make.parse_json(make.claude(EPISODE_PROMPT.format(topic=topic, kid=KID)))
            validate(ep)
            break
        except Exception as e:
            log("script", f"retrying: {e}")
    else:
        sys.exit("could not get a valid episode from claude")
    d = ROOT / "episodes" / make.slugify(ep["episode_title"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "episode.json").write_text(json.dumps(ep, indent=2, ensure_ascii=False))
    cmd_prompts(d)
    return d


# ---------------------------------------------------------------- prompts
def clip_prompt(ep: dict, i: int) -> dict:
    c = ep["clips"][i]
    return {
        "series": SERIES,
        "episode_title": ep["episode_title"],
        "clip_number": i + 1,
        "duration_seconds": 10,
        "aspect_ratio": "9:16",
        "resolution": "1080x1920",
        "fps": 60,
        "voiceover_sync_reference": c["vo"].replace("\n", " ").replace("  ", " ").strip(),
        "visual_style": VISUAL_STYLE,
        "characters": [{"name": n, "description": ep["characters"][n]} for n in c["characters"]],
        "setting": c["setting"],
        "lighting": c["lighting"],
        "shots": [dict(zip(SHOT_KEYS, s)) if isinstance(s, list) else s for s in c["shots"]],
        "audio": f"{AUDIO}: {c['audio']}" if c.get("audio") else AUDIO,
        "negative_prompt": NEGATIVE,
    }


def cmd_prompts(d: Path) -> None:
    ep = json.loads((d / "episode.json").read_text())
    validate(ep)
    (d / "prompts").mkdir(exist_ok=True)
    (d / "clips").mkdir(exist_ok=True)
    md = [f"# {ep['episode_title']}\n", f"**Upload title:** {ep['upload_title']}\n",
          "## Character bible\n", *[f"- **{n}:** {t}" for n, t in ep["characters"].items()],
          "\n## Voiceover (paste into ElevenLabs)\n", "```", "\n\n".join(c["vo"] for c in ep["clips"]), "```\n",
          "## Clip prompts\n"]
    for i in range(6):
        p = clip_prompt(ep, i)
        (d / "prompts" / f"clip{i + 1}.json").write_text(json.dumps(p, indent=2, ensure_ascii=False))
        end = "1:00" if i == 5 else f"0:{(i + 1) * 10:02d}"
        md += [f"### Clip {i + 1} (0:{i * 10:02d}-{end})",
               "```json", json.dumps(p, indent=2, ensure_ascii=False), "```\n"]
    md += ["## Editing notes\n", *[f"- {n}" for n in ep.get("editing_notes", [])],
           f"\n## Consistency tip\n\n{ep.get('consistency_tip', '')}\n"]
    (d / "EPISODE.md").write_text("\n".join(md))
    log("prompts", f"{d.relative_to(ROOT)}/prompts/clip1..6.json and EPISODE.md")
    log("next", f"generate each clip, save as {d.relative_to(ROOT)}/clips/clip1.mp4 ... clip6.mp4, "
                f"then: python town.py render {d.relative_to(ROOT)}")


# ---------------------------------------------------------------- voice
def eleven_tts(text: str, mp3: Path) -> list[dict]:
    import requests
    vid = os.environ["ELEVENLABS_VOICE_ID"]
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps",
                      headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                      json={"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2"),
                            "voice_settings": {"stability": 0.4, "similarity_boost": 0.75,
                                               "style": 0.35, "speed": 1.03}},
                      timeout=120)
    if r.status_code != 200:
        sys.exit(f"ElevenLabs error {r.status_code}: {r.text[:300]}")
    data = r.json()
    mp3.write_bytes(base64.b64decode(data["audio_base64"]))
    al = data["alignment"]
    words, cur, start, end = [], "", None, 0.0
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append({"w": cur, "start": start, "end": end})
            cur, start = "", None
            continue
        if start is None:
            start = s
        cur += ch
        end = e
    if cur:
        words.append({"w": cur, "start": start, "end": end})
    return words


def block_voice(text: str, mp3: Path, offline: bool, room: float | None = None) -> tuple[list[dict], float]:
    """Returns word timings and the spoken length (last word end, not the file's trailing silence).
    With edge-tts and a `room` in seconds, re-voices faster (up to EDGE_MAX_RATE) so the block fits."""
    text = " ".join(text.split())
    if offline:
        words = with_punctuation(make.estimate_words(text), text)
        dur = words[-1]["end"] + 0.2
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{dur:.2f}", str(mp3)])
        return words, dur
    if os.environ.get("ELEVENLABS_API_KEY") and os.environ.get("ELEVENLABS_VOICE_ID"):
        words = eleven_tts(text, mp3)
    else:
        base = int(os.environ.get("EDGE_RATE", "+0%").strip("%+"))
        words = asyncio.run(make._tts(text, EDGE_VOICE, f"{base:+d}%", mp3))
        spoken = words[-1]["end"] + 0.15
        if room and spoken > room and base < EDGE_MAX_RATE:
            need = int(math.ceil((spoken * (100 + base) / room) - 100))
            rate = min(EDGE_MAX_RATE, max(base + 5, need))
            words = asyncio.run(make._tts(text, EDGE_VOICE, f"{rate:+d}%", mp3))
    return with_punctuation(words, text), words[-1]["end"] + 0.15


def with_punctuation(words: list[dict], text: str) -> list[dict]:
    """TTS word timings drop punctuation; copy it back from the script so captions break on sentences."""
    tokens = text.split()
    if len(tokens) == len(words):
        for w, t in zip(words, tokens):
            w["w"] = t
    return words


# ---------------------------------------------------------------- render
def clip_segment(src: Path | None, i: int, work: Path) -> Path:
    out = work / f"clip{i + 1}.mp4"
    fit = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
           f"tpad=stop_mode=clone:stop_duration={CLIP_LEN}")
    if src:
        cmd = ["ffmpeg", "-y", "-i", str(src), "-t", f"{CLIP_LEN}", "-vf", fit]
    else:  # placeholder so the pipeline runs before the real clips exist
        c0, c1 = make.PALETTES[i % len(make.PALETTES)]
        cmd = ["ffmpeg", "-y", "-f", "lavfi", "-t", f"{CLIP_LEN}",
               "-i", f"gradients=s={W}x{H}:c0={c0}:c1={c1}:speed=0.015:r={FPS}",
               "-vf", f"setsar=1,drawtext=fontfile='{(FONTS / 'Anton-Regular.ttf').as_posix()}':"
                      f"text='CLIP {i + 1} MISSING':fontcolor=white@0.35:fontsize=90:x=(w-tw)/2:y=h*0.3"]
    run(cmd + ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out)])
    return out


def find_clip(d: Path, i: int) -> Path | None:
    for ext in ("mp4", "mov", "webm", "mkv"):
        p = d / "clips" / f"clip{i + 1}.{ext}"
        if p.exists():
            return p
    return None


def build_voice(ep: dict, work: Path, offline: bool) -> tuple[Path, list[dict], float]:
    """One voiceover block per clip, each starting at its clip's first cut. Returns audio, word timings, length."""
    # voice: one block per clip, each starting at its clip's first cut
    voice_src = ("offline (silent)" if offline else
                 "ElevenLabs" if os.environ.get("ELEVENLABS_API_KEY") else f"edge-tts {EDGE_VOICE}")
    log("voice", voice_src)
    words, inputs, delays, cursor = [], [], [], 0.0
    for i, c in enumerate(ep["clips"]):
        mp3 = work / f"vo{i + 1}.mp3"
        start = max(i * CLIP_LEN + LEAD_IN, cursor + 0.15)
        room = (i + 1) * CLIP_LEN + 0.3 - start
        bw, dur = block_voice(c["vo"], mp3, offline, room)
        if dur > room:  # squeeze up to 1.2x so the words stay on their shots
            f = min(MAX_TEMPO, dur / room)
            fast = work / f"vo{i + 1}_fit.mp3"
            run(["ffmpeg", "-y", "-i", str(mp3), "-filter:a", f"atempo={f:.3f}", str(fast)])
            mp3, dur = fast, dur / f
            bw = [{"w": w["w"], "start": w["start"] / f, "end": w["end"] / f} for w in bw]
            log("voice", f"clip {i + 1}: sped up {f:.2f}x to fit")
        if start + dur > (i + 1) * CLIP_LEN + 1.0:
            log("warn", f"clip {i + 1} voiceover runs {start + dur - (i + 1) * CLIP_LEN:.1f}s past its clip")
        words += [{"w": w["w"], "start": w["start"] + start, "end": w["end"] + start} for w in bw]
        inputs += ["-i", str(mp3)]
        delays.append(start)
        cursor = start + dur
    total = max(6 * CLIP_LEN, cursor + 0.5)
    mix = "".join(f"[{k}:a]aresample=44100,adelay={int(t * 1000)}:all=1[a{k}];" for k, t in enumerate(delays))
    mix += "".join(f"[a{k}]" for k in range(6)) + "amix=inputs=6:normalize=0:duration=longest[a]"
    voice = work / "voice.m4a"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", mix, "-map", "[a]", "-t", f"{total:.2f}",
         "-c:a", "aac", "-b:a", "192k", str(voice)])
    log("voice", f"{len(words)} words, ends at {cursor:.1f}s")
    return voice, words, total


def cmd_render(d: Path, offline: bool, captions: bool) -> Path:
    make.load_env()
    ep = json.loads((d / "episode.json").read_text())
    work = Path(tempfile.mkdtemp(prefix="town-"))
    try:
        # visuals
        segs, missing = [], []
        for i in range(6):
            src = find_clip(d, i)
            if not src:
                missing.append(i + 1)
            segs.append(clip_segment(src, i, work))
        if missing:
            log("visuals", f"placeholders for clips {missing}: drop real files in {d.relative_to(ROOT)}/clips/")
        lst = work / "list.txt"
        lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
        visuals = work / "visuals.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(visuals)])

        voice, words, total = build_voice(ep, work, offline)

        # captions + final render
        ass = work / "captions.ass"
        page = {"page_name": SERIES, "accent": "#B6FF3B"}  # lime, to match the Green Hat Kid
        make.build_ass(words if captions else [], {"title": ""}, page, total, ass)
        OUT.mkdir(exist_ok=True)
        out = OUT / f"{d.name}.mp4"
        log("render", "ffmpeg 1080x1920 ...")
        make.assemble(visuals, voice, ass, total, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    meta = {"episode": ep["episode_title"], "upload_title": ep["upload_title"], "video": out.name,
            "duration_s": round(total, 1), "placeholder_clips": missing, "offline": offline}
    (OUT / f"{d.name}.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    log("done", f"{out.relative_to(ROOT)} ({total:.1f}s)")
    log("post", ep["upload_title"])
    return out


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def cmd_voice(d: Path, offline: bool) -> None:
    """Voiceover only: voiceover.mp3 (60 s, block i starts at clip i) + voiceover.srt + words.json."""
    make.load_env()
    ep = json.loads((d / "episode.json").read_text())
    work = Path(tempfile.mkdtemp(prefix="vo-"))
    try:
        voice, words, total = build_voice(ep, work, offline)
        run(["ffmpeg", "-y", "-i", str(voice), "-c:a", "libmp3lame", "-b:a", "192k", str(d / "voiceover.mp3")])
    finally:
        shutil.rmtree(work, ignore_errors=True)
    chunks = make.chunk_words(words)
    lines = []
    for i, ch in enumerate(chunks):
        end = min(chunks[i + 1][0]["start"], ch[-1]["end"] + 0.6) if i + 1 < len(chunks) else ch[-1]["end"] + 0.6
        lines.append(f"{i + 1}\n{srt_time(ch[0]['start'])} --> {srt_time(end)}\n{' '.join(w['w'] for w in ch)}\n")
    (d / "voiceover.srt").write_text("\n".join(lines))
    (d / "words.json").write_text(json.dumps(words, indent=1))
    log("done", f"{d.relative_to(ROOT)}/voiceover.mp3 ({total:.1f}s), voiceover.srt, words.json")


def main() -> None:
    make.load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("new").add_argument("topic")
    sub.add_parser("prompts").add_argument("episode", type=Path)
    v = sub.add_parser("voice")
    v.add_argument("episode", type=Path)
    v.add_argument("--offline", action="store_true")
    r = sub.add_parser("render")
    r.add_argument("episode", type=Path)
    a_ = sub.add_parser("all")
    a_.add_argument("topic")
    for p in (r, a_):
        p.add_argument("--offline", action="store_true", help="silent voice, no network (test render)")
        p.add_argument("--no-captions", action="store_true", help="keep the video text-free")
    a = ap.parse_args()
    if a.cmd == "new":
        cmd_new(a.topic)
    elif a.cmd == "prompts":
        cmd_prompts(a.episode.resolve())
    elif a.cmd == "voice":
        cmd_voice(a.episode.resolve(), a.offline)
    elif a.cmd == "render":
        cmd_render(a.episode.resolve(), a.offline, not a.no_captions)
    else:
        cmd_render(cmd_new(a.topic), a.offline, not a.no_captions)


if __name__ == "__main__":
    main()
