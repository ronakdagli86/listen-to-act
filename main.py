"""
ListenToAct - Main Runner
Usage:
  python main.py --mode api    --hours 24     # Fetch from Freshcaller API
  python main.py --mode folder               # Process files in /recordings folder
  python main.py --mode single --file path/to/call.mp3  # Process one file
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env", override=True)

from config.settings import OUTPUT_DIR, RECORDINGS_DIR
from freshcaller.client import FreshcallerClient
from transcription.transcriber import Transcriber
from analysis.claude_analyzer import ClaudeAnalyzer

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")


def save_result(result: dict, call_id: str):
    """Save analysis result as JSON to output directory."""
    Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, f"{call_id}.json")
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2, default=str)
    logger.info(f"Saved result: {out_path}")


def process_audio_file(audio_path: str, call_meta: dict, transcriber: Transcriber, analyzer: ClaudeAnalyzer) -> bool:
    """Full pipeline: audio → transcript → analysis → save."""
    call_id = call_meta.get("id", Path(audio_path).stem)
    logger.info(f"\n{'='*60}")
    logger.info(f"Processing call: {call_id} | {audio_path}")

    # Check already processed
    out_path = os.path.join(OUTPUT_DIR, f"{call_id}.json")
    if os.path.exists(out_path):
        logger.info(f"Already processed, skipping: {call_id}")
        return True

    # Step 1: Transcribe
    transcription = transcriber.transcribe(audio_path)
    if not transcription:
        logger.error(f"Transcription failed for call {call_id}")
        return False

    # Step 2: Format for Claude
    formatted = transcriber.format_for_claude(transcription)

    # Step 3: Analyze
    analysis = analyzer.analyze(formatted, call_meta=call_meta)
    if not analysis:
        logger.error(f"Analysis failed for call {call_id}")
        return False

    # Enrich with transcription source and duration (fallback to audio duration if no API duration)
    analysis["transcription_source"] = transcription.get("source")
    analysis["transcript_raw"] = transcription.get("transcript", "")
    analysis["transcript_formatted"] = formatted
    if not analysis.get("call_duration") and transcription.get("audio_duration"):
        analysis["call_duration"] = transcription["audio_duration"]

    # Step 4: Save
    save_result(analysis, str(call_id))
    return True


def run_api_mode(hours: int):
    """Fetch calls from Freshcaller API and process them."""
    logger.info(f"MODE: API — fetching calls from last {hours} hours")

    freshcaller = FreshcallerClient()
    transcriber = Transcriber()
    analyzer = ClaudeAnalyzer()

    calls = freshcaller.fetch_and_download_recent_calls(since_hours=hours)

    if not calls:
        logger.warning("No calls found or downloaded.")
        return

    success = 0
    for call in calls:
        audio_path = call.get("local_recording_path")
        if not audio_path:
            continue
        ok = process_audio_file(audio_path, call_meta=call, transcriber=transcriber, analyzer=analyzer)
        if ok:
            success += 1

    logger.info(f"\nCompleted: {success}/{len(calls)} calls processed successfully.")


def run_folder_mode():
    """Process all audio files in the /recordings folder."""
    logger.info(f"MODE: FOLDER — processing files in {RECORDINGS_DIR}")

    recordings_path = Path(RECORDINGS_DIR)
    if not recordings_path.exists():
        logger.error(f"Recordings directory not found: {RECORDINGS_DIR}")
        sys.exit(1)

    audio_files = list(recordings_path.glob("*.mp3")) + list(recordings_path.glob("*.wav")) + list(recordings_path.glob("*.m4a"))

    if not audio_files:
        logger.warning(f"No audio files found in {RECORDINGS_DIR}")
        return

    logger.info(f"Found {len(audio_files)} audio files")

    transcriber = Transcriber()
    analyzer = ClaudeAnalyzer()

    success = 0
    for audio_file in audio_files:
        call_meta = {"id": audio_file.stem}
        ok = process_audio_file(str(audio_file), call_meta=call_meta, transcriber=transcriber, analyzer=analyzer)
        if ok:
            success += 1

    logger.info(f"\nCompleted: {success}/{len(audio_files)} files processed successfully.")


def run_single_mode(file_path: str):
    """Process a single audio file."""
    logger.info(f"MODE: SINGLE — {file_path}")

    transcriber = Transcriber()
    analyzer = ClaudeAnalyzer()

    call_meta = {"id": Path(file_path).stem}
    ok = process_audio_file(file_path, call_meta=call_meta, transcriber=transcriber, analyzer=analyzer)

    if ok:
        logger.info("Single file processed successfully.")
    else:
        logger.error("Single file processing failed.")
        sys.exit(1)


# ── Entry Point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ListenToAct - Call Intelligence Pipeline")
    parser.add_argument(
        "--mode",
        choices=["api", "folder", "single"],
        default="folder",
        help="api: fetch from Freshcaller | folder: process /recordings | single: one file",
    )
    parser.add_argument("--hours", type=int, default=24, help="Hours of history to fetch (api mode)")
    parser.add_argument("--file", type=str, help="Path to audio file (single mode)")

    args = parser.parse_args()

    if args.mode == "api":
        run_api_mode(args.hours)
    elif args.mode == "folder":
        run_folder_mode()
    elif args.mode == "single":
        if not args.file:
            logger.error("--file is required for single mode")
            sys.exit(1)
        run_single_mode(args.file)
