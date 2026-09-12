#!/usr/bin/env python3
"""
loom_generator.py — AI Loom video pipeline

Pipeline:
  1. ElevenLabs: script text -> voice audio (MP3)
  2. HeyGen:     voice audio + avatar -> talking head video (when key available)
  3. ffmpeg:     stitch avatar + screen segments -> final MP4
  4. Output:     MP4 file ready to upload to Loom

Usage:
  python scripts/loom_generator.py --script "Hey, I was looking at your post..." --title "ghl-intro"
  python scripts/loom_generator.py --script scripts/loom_scripts/ghl-intro.txt --title "ghl-intro"
  python scripts/loom_generator.py --script "..." --title "test" --dry-run
"""

import os
import sys
import json
import argparse
import requests
import subprocess
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import ELEVENLABS_API_KEY, HEYGEN_API_KEY

# ── Constants ──────────────────────────────────────────────────────────────────

ELEVENLABS_BASE = "https://api.elevenlabs.io/v1"
HEYGEN_BASE     = "https://api.heygen.com/v2"

# Free tier stock voices (no cloning required)
VOICES = {
    "adam":    "pNInz6obpgDQGcFmaJgB",   # Deep, confident male — default
    "josh":    "TxGEqnHWrfWFTfGW9XjX",   # Conversational male
    "rachel":  "21m00Tcm4TlvDq8ikWAM",   # Clear female
    "cloned":  "",                        # Filled in once ElevenLabs voice clone is set up
}

OUTPUT_DIR  = Path(__file__).parent.parent / "outputs" / "looms"
SCRIPTS_DIR = Path(__file__).parent / "loom_scripts"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)


# ── Step 1: Voice Generation (ElevenLabs) ─────────────────────────────────────

def generate_voice(script: str, voice_key: str = "adam", slug: str = "loom") -> Path:
    """Convert script text to audio using ElevenLabs TTS."""

    if not ELEVENLABS_API_KEY:
        print("[ElevenLabs] No API key found in config.py. Add ELEVENLABS_API_KEY.")
        sys.exit(1)

    voice_id = VOICES.get(voice_key)
    if not voice_id:
        print(f"[ElevenLabs] Unknown voice '{voice_key}'. Choices: {list(VOICES.keys())}")
        sys.exit(1)

    url = f"{ELEVENLABS_BASE}/text-to-speech/{voice_id}"

    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
    }

    payload = {
        "text": script,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.55,
            "similarity_boost": 0.75,
            "style": 0.25,
            "use_speaker_boost": True,
        }
    }

    print(f"[ElevenLabs] Generating audio — {len(script)} chars, voice: {voice_key}...")

    r = requests.post(url, headers=headers, json=payload, stream=True, timeout=60)

    if r.status_code != 200:
        print(f"[ElevenLabs] Error {r.status_code}: {r.text}")
        sys.exit(1)

    timestamp  = datetime.now().strftime("%Y-%m-%d")
    audio_path = OUTPUT_DIR / f"{timestamp}-{slug}-voice.mp3"

    with open(audio_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=4096):
            f.write(chunk)

    size_kb = audio_path.stat().st_size // 1024
    print(f"[ElevenLabs] Audio saved: {audio_path} ({size_kb}KB)")
    return audio_path


def get_voices():
    """List all available voices on this ElevenLabs account."""
    headers = {"xi-api-key": ELEVENLABS_API_KEY}
    r = requests.get(f"{ELEVENLABS_BASE}/voices", headers=headers, timeout=30)
    if r.status_code != 200:
        print(f"[ElevenLabs] Could not fetch voices: {r.status_code}")
        return
    voices = r.json().get("voices", [])
    print(f"\n[ElevenLabs] {len(voices)} voices available:")
    for v in voices:
        print(f"  {v['name']:<20} id: {v['voice_id']}  category: {v.get('category','')}")


# ── Step 2: Avatar Generation (HeyGen) ────────────────────────────────────────

def generate_avatar(audio_path: Path, avatar_id: str, slug: str = "loom") -> str | None:
    """
    Submit avatar video job to HeyGen API.
    Returns the video URL when complete, or None if key not configured.
    """

    if not HEYGEN_API_KEY:
        print("[HeyGen] No API key in config.py — skipping avatar step.")
        print("[HeyGen] Sign up at heygen.com, grab your API key, add to config.py as HEYGEN_API_KEY.")
        return None

    headers = {
        "X-Api-Key": HEYGEN_API_KEY,
        "Content-Type": "application/json",
    }

    payload = {
        "video_inputs": [
            {
                "character": {
                    "type": "avatar",
                    "avatar_id": avatar_id,
                    "avatar_style": "normal",
                },
                "voice": {
                    "type": "audio",
                    "audio_url": "",   # Will upload audio first in next iteration
                },
            }
        ],
        "dimension": {"width": 1280, "height": 720},
    }

    print("[HeyGen] Submitting avatar video job...")
    r = requests.post(f"{HEYGEN_BASE}/video/generate", headers=headers, json=payload, timeout=30)

    if r.status_code != 200:
        print(f"[HeyGen] Error {r.status_code}: {r.text}")
        return None

    video_id = r.json().get("data", {}).get("video_id")
    print(f"[HeyGen] Job submitted. video_id: {video_id}")
    print("[HeyGen] Polling for completion...")

    import time
    for attempt in range(30):
        time.sleep(10)
        status_r = requests.get(
            f"{HEYGEN_BASE}/video_status.get?video_id={video_id}",
            headers=headers, timeout=15
        )
        data = status_r.json().get("data", {})
        status = data.get("status", "")
        print(f"[HeyGen] Status: {status} (attempt {attempt + 1}/30)")

        if status == "completed":
            url = data.get("video_url")
            print(f"[HeyGen] Video ready: {url}")
            return url
        elif status == "failed":
            print(f"[HeyGen] Video failed: {data.get('error')}")
            return None

    print("[HeyGen] Timed out waiting for video.")
    return None


# ── Step 3: ffmpeg Stitcher ───────────────────────────────────────────────────

def stitch_audio_to_image(image_path: Path, audio_path: Path, slug: str = "loom") -> Path:
    """
    Fallback: combine a static photo + audio into a video using ffmpeg.
    Used when HeyGen avatar is not yet configured.
    """
    timestamp  = datetime.now().strftime("%Y-%m-%d")
    output_mp4 = OUTPUT_DIR / f"{timestamp}-{slug}-final.mp4"

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-tune", "stillimage",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-pix_fmt", "yuv420p",
        str(output_mp4),
    ]

    print(f"[ffmpeg] Stitching photo + audio -> {output_mp4.name}...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"[ffmpeg] Error: {result.stderr[-500:]}")
        sys.exit(1)

    print(f"[ffmpeg] Done: {output_mp4}")
    return output_mp4


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="AI Loom video generator")
    parser.add_argument("--script",     required=False, help="Script text or path to .txt file")
    parser.add_argument("--title",      default="loom",  help="Video slug/title")
    parser.add_argument("--voice",      default="adam",  choices=list(VOICES.keys()), help="Voice to use")
    parser.add_argument("--avatar-id",  default="",      help="HeyGen avatar ID (from your account)")
    parser.add_argument("--photo",      default="",      help="Path to your photo (fallback if no HeyGen)")
    parser.add_argument("--list-voices",action="store_true", help="List available ElevenLabs voices and exit")
    parser.add_argument("--dry-run",    action="store_true", help="Print script only, no API calls")
    args = parser.parse_args()

    if args.list_voices:
        get_voices()
        return

    if not args.script:
        parser.error("--script is required unless --list-voices is used")

    # Load script from file if path given
    script_path = Path(args.script)
    script_text = script_path.read_text(encoding="utf-8") if script_path.exists() else args.script
    slug        = args.title.lower().replace(" ", "-")

    print(f"\n{'='*50}")
    print(f"LOOM GENERATOR")
    print(f"{'='*50}")
    print(f"Title:  {args.title}")
    print(f"Voice:  {args.voice}")
    print(f"Chars:  {len(script_text)}")
    print(f"Script: {script_text[:120]}...")

    if args.dry_run:
        print("\n[DRY RUN] No API calls made.")
        print("\nFull script:\n")
        print(script_text)
        return

    # Step 1: Voice
    audio_path = generate_voice(script_text, voice_key=args.voice, slug=slug)

    # Step 2a: Avatar via HeyGen (if key + avatar_id available)
    video_url = None
    if args.avatar_id:
        video_url = generate_avatar(audio_path, avatar_id=args.avatar_id, slug=slug)

    # Step 2b: Fallback — photo + audio -> video (if photo provided)
    if not video_url and args.photo:
        photo_path = Path(args.photo)
        if photo_path.exists():
            output_mp4 = stitch_audio_to_image(photo_path, audio_path, slug=slug)
            print(f"\n[DONE] Video ready: {output_mp4}")
            print("Upload this to loom.com to get your share link.")
            return

    print(f"\n{'='*50}")
    print("DONE")
    print(f"{'='*50}")
    print(f"Audio: {audio_path}")
    if video_url:
        print(f"Video: {video_url}")
    else:
        print("\nNext steps:")
        print("  1. Add HEYGEN_API_KEY to config.py for full avatar video")
        print("  OR pass --photo path/to/yourphoto.jpg for a static photo + voice video")
        print(f"\n  Audio file is at: {audio_path}")
        print("  You can play it over a screen recording manually in any video editor.")


if __name__ == "__main__":
    main()
