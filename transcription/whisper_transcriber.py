"""
OpenAI Whisper Transcription (Fallback)
Runs 100% locally — no API key, no cost, no rate limits.
Requires: pip install openai-whisper && brew install ffmpeg
"""

import logging
from pathlib import Path
from typing import Optional

from config.settings import WHISPER_MODEL

logger = logging.getLogger(__name__)

# Lazy-load whisper to avoid slow startup when not needed
_whisper_model = None


def _get_model():
    global _whisper_model
    if _whisper_model is None:
        try:
            import whisper
            logger.info(f"Loading Whisper model: {WHISPER_MODEL} (first load may take a moment)")
            _whisper_model = whisper.load_model(WHISPER_MODEL)
            logger.info("Whisper model loaded.")
        except ImportError:
            raise RuntimeError(
                "Whisper not installed. Run: pip install openai-whisper && brew install ffmpeg"
            )
    return _whisper_model


class WhisperTranscriber:
    def transcribe(self, audio_path: str) -> Optional[dict]:
        """
        Transcribe an audio file using local OpenAI Whisper.

        Returns a dict:
        {
            "transcript": "full plain text",
            "utterances": [
                {"speaker": "unknown", "text": "...", "start": 0.0, "end": 2.5},
                ...
            ],
            "source": "whisper"
        }

        Note: Whisper does NOT support speaker diarization natively.
        Speaker labels will be "unknown" unless pyannote is integrated.
        """
        path = Path(audio_path)
        if not path.exists():
            logger.error(f"Audio file not found: {audio_path}")
            return None

        try:
            logger.info(f"Transcribing with Whisper ({WHISPER_MODEL}): {path.name}")
            model = _get_model()

            result = model.transcribe(
                str(audio_path),
                language="en",
                verbose=False,
                word_timestamps=True,
            )

            return self._parse_response(result)

        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            return None

    def _parse_response(self, result: dict) -> dict:
        """Extract transcript and segment-based utterances from Whisper output."""
        full_transcript = result.get("text", "").strip()

        utterances = []
        for segment in result.get("segments", []):
            utterances.append({
                "speaker": "unknown",   # Whisper has no diarization
                "text": segment.get("text", "").strip(),
                "start": round(segment.get("start", 0), 2),
                "end": round(segment.get("end", 0), 2),
                "confidence": round(segment.get("avg_logprob", 0) + 1, 3),  # normalize
            })

        logger.info(
            f"Whisper: {len(full_transcript)} chars, {len(utterances)} segments"
        )

        return {
            "transcript": full_transcript,
            "utterances": utterances,
            "source": "whisper",
        }
