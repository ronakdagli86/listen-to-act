"""
Deepgram Transcription (Primary)
Uses Deepgram REST API directly (no SDK version dependency).
Nova-2 model with speaker diarization to separate Agent vs Customer speech.
API docs: https://developers.deepgram.com/reference/pre-recorded
"""

import logging
from pathlib import Path
from typing import Optional

import requests

from config.settings import DEEPGRAM_API_KEY

logger = logging.getLogger(__name__)

DEEPGRAM_URL = "https://api.deepgram.com/v1/listen"


class DeepgramTranscriber:
    def __init__(self):
        if not DEEPGRAM_API_KEY:
            raise ValueError("DEEPGRAM_API_KEY is not set in .env")
        self.api_key = DEEPGRAM_API_KEY
        self.headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "audio/wav",
        }
        self.params = {
            "model": "nova-2",
            "language": "en",
            "smart_format": "true",
            "punctuate": "true",
            "diarize": "true",       # Speaker separation (Agent vs Customer)
            "utterances": "true",    # Per-utterance timestamps
            "filler_words": "false",
        }

    def transcribe(self, audio_path: str) -> Optional[dict]:
        """
        Transcribe an audio file using Deepgram Nova-2.

        Returns:
        {
            "transcript": "full plain text",
            "utterances": [
                {"speaker": 0, "text": "...", "start": 0.0, "end": 2.5},
                ...
            ],
            "source": "deepgram"
        }
        """
        path = Path(audio_path)
        if not path.exists():
            logger.error(f"Audio file not found: {audio_path}")
            return None

        # Set content type based on file extension
        ext = path.suffix.lower()
        content_type = "audio/wav" if ext == ".wav" else "audio/mpeg"
        headers = {**self.headers, "Content-Type": content_type}

        try:
            logger.info(f"Sending to Deepgram: {path.name} ({path.stat().st_size // 1024}KB)")

            with open(audio_path, "rb") as f:
                response = requests.post(
                    DEEPGRAM_URL,
                    headers=headers,
                    params=self.params,
                    data=f,
                    timeout=300,  # 5 min for long calls
                )

            response.raise_for_status()
            result = response.json()
            return self._parse_response(result)

        except requests.HTTPError as e:
            logger.error(f"Deepgram API error {e.response.status_code}: {e.response.text[:300]}")
            return None
        except Exception as e:
            logger.error(f"Deepgram transcription failed: {e}")
            return None

    def _parse_response(self, result: dict) -> dict:
        """Extract clean transcript and speaker-labeled utterances."""
        try:
            channel = result["results"]["channels"][0]
            full_transcript = channel["alternatives"][0]["transcript"]

            utterances = []
            for utt in result["results"].get("utterances", []):
                utterances.append({
                    "speaker": utt.get("speaker", 0),
                    "text": utt.get("transcript", ""),
                    "start": round(utt.get("start", 0), 2),
                    "end": round(utt.get("end", 0), 2),
                    "confidence": round(utt.get("confidence", 0), 3),
                })

            speakers = set(u["speaker"] for u in utterances)
            logger.info(
                f"Deepgram done: {len(full_transcript)} chars, "
                f"{len(utterances)} utterances, {len(speakers)} speakers"
            )

            return {
                "transcript": full_transcript,
                "utterances": utterances,
                "source": "deepgram",
            }

        except (KeyError, IndexError) as e:
            logger.error(f"Failed to parse Deepgram response: {e}")
            return None
