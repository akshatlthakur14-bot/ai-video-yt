#!/usr/bin/env python3
"""Upload a finished episode to YouTube (Data API v3).

    python upload.py --auth                 # one time, on your laptop: prints a refresh token
    python upload.py output/<episode>.mp4   # upload; writes the YouTube id into output/<episode>.json

Needs YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (in .env locally, GitHub Secrets in CI).
Skips videos that still contain placeholder clips, and videos already uploaded.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import make

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def auth() -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_config(
        {"installed": {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                       "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                       "token_uri": "https://oauth2.googleapis.com/token"}}, SCOPES)
    creds = flow.run_local_server(port=0)
    print("\nYT_REFRESH_TOKEN=" + creds.refresh_token + "\nAdd it to .env and to GitHub Secrets. Never commit it.")


def upload(video: Path) -> None:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    meta_path = video.with_suffix(".json")
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    if meta.get("youtube_id"):
        print(f"skip {video.name}: already on YouTube ({meta['youtube_id']})")
        return
    if meta.get("placeholder_clips") or meta.get("offline"):
        print(f"skip {video.name}: has placeholder clips or a silent voice")
        return
    page = json.loads((make.ROOT / "page.json").read_text())
    ep_file = make.ROOT / "episodes" / video.stem / "episode.json"
    ep = json.loads(ep_file.read_text()) if ep_file.exists() else {}
    title = (meta.get("upload_title") or ep.get("upload_title") or video.stem)[:100]
    desc = "\n\n".join(filter(None, [ep.get("rule"), "\n\n".join(c["vo"] for c in ep.get("clips", [])),
                                     "#shorts #roblox #story #inthistown"]))
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                        token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES)
    yt = build("youtube", "v3", credentials=creds)
    body = {"snippet": {"title": title, "description": desc[:4900], "categoryId": "1",
                        "tags": ["shorts", "roblox", "story", "animation", "in this town"]},
            "status": {"privacyStatus": os.environ.get("YT_PRIVACY", "public"),
                       "selfDeclaredMadeForKids": bool(page.get("made_for_kids", True))}}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    meta["youtube_id"] = resp["id"]
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"uploaded: https://youtube.com/shorts/{resp['id']}")


if __name__ == "__main__":
    make.load_env()
    if len(sys.argv) > 1 and sys.argv[1] == "--auth":
        auth()
    else:
        for v in sys.argv[1:]:
            upload(Path(v))
