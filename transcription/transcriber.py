"""
Transcription Orchestrator — fully local, zero API cost.

Primary:  LocalTranscriber (faster-whisper + pyannote diarization)
Fallback: WhisperTranscriber (original openai-whisper, no diarization)
"""

import logging
from typing import Optional

from transcription.local_transcriber import LocalTranscriber
from transcription.whisper_transcriber import WhisperTranscriber

logger = logging.getLogger(__name__)


class Transcriber:
    def __init__(self):
        self._local = LocalTranscriber()
        self._whisper_fallback = WhisperTranscriber()
        logger.info("Transcriber ready: faster-whisper + pyannote (primary) | openai-whisper (fallback)")

    def transcribe(self, audio_path: str) -> Optional[dict]:
        """
        Transcribe audio. Tries local stack first, falls back to whisper.
        Both run 100% on your machine — no API calls.
        """
        logger.info(f"Transcribing: {audio_path}")

        result = self._local.transcribe(audio_path)
        if result and result.get("transcript"):
            return result

        logger.warning("Local transcriber failed — falling back to openai-whisper")
        result = self._whisper_fallback.transcribe(audio_path)
        if result and result.get("transcript"):
            return result

        logger.error(f"All transcription methods failed for: {audio_path}")
        return None

    def format_for_claude(self, transcription: dict) -> str:
        """
        Format transcript into labeled dialogue for Claude analysis.
        Speakers are labeled Agent / Customer when diarization is available.
        """
        if not transcription:
            return ""

        utterances = transcription.get("utterances", [])
        if not utterances:
            return transcription.get("transcript", "")

        lines = []
        prev_speaker = None

        for utt in utterances:
            speaker = utt.get("speaker", "Unknown")
            text = utt.get("text", "").strip()
            if not text:
                continue

            # Group consecutive utterances from same speaker
            if speaker == prev_speaker:
                # Append to last line
                lines[-1] = lines[-1] + " " + text
            else:
                lines.append(f"[{speaker}]: {text}")
                prev_speaker = speaker

        return "\n".join(lines)
