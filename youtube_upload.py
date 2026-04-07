#!/usr/bin/env python3
"""
YouTube Upload Script for VideoBot / Alcontentautomation
---------------------------------------------------------
Uploads the latest video from the output/ folder to YouTube.
Defaults to PRIVATE. Supports title and description.

FIRST-TIME SETUP:
    pip install google-auth google-auth-oauthlib google-api-python-client
    See README_YOUTUBE.md for full OAuth setup instructions.

USAGE:
    # Interactive — asks for title & description
    python youtube_upload.py

    # Specify a file
    python youtube_upload.py --file output/my_video.mp4

    # Automated (for OpenClaw / chatbot pipeline)
    python youtube_upload.py \
        --file output/my_video.mp4 \
        --title "My Video Title" \
        --description "Video description here." \
        --no-prompt
"""

import argparse
import json
import os
import pickle
import sys
from pathlib import Path

try:
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
except ImportError:
    print("Missing dependencies. Run:")
    print("    pip install google-auth google-auth-oauthlib google-api-python-client")
    sys.exit(1)

SCOPES             = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRETS     = Path(__file__).parent / "client_secrets.json"
TOKEN_PICKLE       = Path(__file__).parent / "youtube_token.pickle"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"


# ── Auth ───────────────────────────────────────────────────────────────────────

def get_youtube():
    creds = None
    if TOKEN_PICKLE.exists():
        with open(TOKEN_PICKLE, "rb") as f:
            creds = pickle.load(f)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CLIENT_SECRETS.exists():
                print(f"'{CLIENT_SECRETS.name}' not found next to this script.")
                print("See README_YOUTUBE.md for setup instructions.")
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PICKLE, "wb") as f:
            pickle.dump(creds, f)
        print("Credentials saved.")

    return build("youtube", "v3", credentials=creds)


# ── Helpers ────────────────────────────────────────────────────────────────────

def find_latest_video(directory: Path):
    files = []
    for ext in ("*.mp4", "*.mov", "*.avi", "*.mkv", "*.webm"):
        files.extend(directory.glob(ext))
    return max(files, key=lambda f: f.stat().st_mtime) if files else None


def upload(youtube, file: Path, title: str, description: str) -> dict:
    body = {
        "snippet": {
            "title":       title,
            "description": description,
            "categoryId":  "22",
        },
        "status": {
            "privacyStatus":          "private",
            "selfDeclaredMadeForKids": False,
        },
    }

    media   = MediaFileUpload(str(file), chunksize=-1, resumable=True)
    request = youtube.videos().insert(part=",".join(body.keys()), body=body, media_body=media)

    print(f"\nUploading: {file.name}  ({file.stat().st_size / 1_048_576:.1f} MB)")
    print(f"Title      : {title}")
    print(f"Description: {description[:72]}{'...' if len(description) > 72 else ''}")
    print(f"Privacy    : private\n")

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            bar = "=" * (pct // 5) + "-" * (20 - pct // 5)
            print(f"\r    [{bar}] {pct}%", end="", flush=True)

    print(f"\r    [{'=' * 20}] 100%")
    return response


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Upload a video to YouTube (private).")
    parser.add_argument("--file",        help="Path to video file (default: latest in output/)")
    parser.add_argument("--title",       help="Video title (default: filename)")
    parser.add_argument("--description", default="", help="Video description")
    parser.add_argument("--no-prompt",   action="store_true", help="Skip confirmation prompts")
    parser.add_argument("--output-json", help="Write result JSON to this file")
    args = parser.parse_args()

    # Resolve file
    video = Path(args.file) if args.file else find_latest_video(DEFAULT_OUTPUT_DIR)
    if not video or not video.exists():
        print("No video found. Use --file or check your output/ folder.")
        sys.exit(1)

    # Gather metadata
    title       = args.title
    description = args.description

    if not args.no_prompt:
        print(f"\nFile: {video}")
        title       = input(f"Title [{video.stem}]: ").strip() or video.stem
        description = input("Description (Enter to skip): ").strip()

        print(f"\n  File       : {video.name}")
        print(f"  Title      : {title}")
        print(f"  Description: {description[:50] or '(none)'}")
        print(f"  Privacy    : private")
        if input("\nUpload? [y/N]: ").strip().lower() != "y":
            print("Cancelled.")
            sys.exit(0)
    else:
        title = title or video.stem

    # Upload
    print("\nAuthenticating...")
    youtube = get_youtube()

    try:
        response = upload(youtube, video, title, description)
    except HttpError as e:
        print(f"\nYouTube API error: {e}")
        sys.exit(1)

    video_id = response["id"]
    url      = f"https://youtu.be/{video_id}"

    print(f"\nDone! Video uploaded as PRIVATE.")
    print(f"URL : {url}")
    print(f"ID  : {video_id}")

    result = {"success": True, "video_id": video_id, "url": url, "title": title, "file": str(video)}

    if args.output_json:
        with open(args.output_json, "w") as f:
            json.dump(result, f, indent=2)
        print(f"JSON: {args.output_json}")

    return result


if __name__ == "__main__":
    main()
