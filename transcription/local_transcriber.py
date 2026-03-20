"""
Fully Local Transcription Engine
Uses faster-whisper for speech-to-text + pyannote.audio for speaker diarization.
Zero API calls. Zero cost. Works offline after first model download.

Setup required (one-time):
  1. pip install faster-whisper pyannote.audio
  2. brew install ffmpeg
  3. Accept pyannote model terms at:
       https://hf.co/pyannote/speaker-diarization-3.1
       https://hf.co/pyannote/segmentation-3.0
  4. Set HF_TOKEN in .env (free HuggingFace account token)

If HF_TOKEN is not set, diarization is skipped and speaker labels will
be "Speaker 0", "Speaker 1" using VAD-based segmentation only.
"""

import os
import logging
import warnings
from pathlib import Path
from typing import Optional

# Suppress noisy deprecation warnings from torchaudio/speechbrain
warnings.filterwarnings("ignore", category=UserWarning, module="torchaudio")
warnings.filterwarnings("ignore", category=UserWarning, module="speechbrain")
warnings.filterwarnings("ignore", category=UserWarning, module="pyannote")
warnings.filterwarnings("ignore", category=RuntimeWarning, module="faster_whisper")

from config.settings import WHISPER_MODEL, SKIP_DIARIZATION

logger = logging.getLogger(__name__)

# Lazy-loaded globals
_whisper_model = None
_diarization_pipeline = None


def _load_whisper():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        logger.info(f"Loading faster-whisper model: {WHISPER_MODEL} (first load downloads model)")
        # cpu with int8 quantization — fast on Mac, no GPU needed
        _whisper_model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
        logger.info("faster-whisper model ready.")
    return _whisper_model


def _load_diarization():
    global _diarization_pipeline
    if _diarization_pipeline is None:
        hf_token = os.getenv("HF_TOKEN")
        if not hf_token:
            logger.warning(
                "HF_TOKEN not set — speaker diarization disabled. "
                "Add HF_TOKEN to .env for Agent/Customer labeling."
            )
            return None
        try:
            # Fix 1: PyTorch 2.6 changed torch.load default to weights_only=True,
            # which breaks pyannote. Patch torch.load to use weights_only=False
            # (safe since these models are downloaded from trusted HuggingFace source).
            import torch
            _orig_torch_load = torch.load

            def _patched_torch_load(*args, **kwargs):
                kwargs['weights_only'] = False
                return _orig_torch_load(*args, **kwargs)

            torch.load = _patched_torch_load

            # Fix 2: pyannote 3.4 calls hf_hub_download with deprecated
            # 'use_auth_token' arg; patch to forward it as 'token'.
            import huggingface_hub as _hf
            _orig_dl = _hf.hf_hub_download

            def _patched_dl(*args, use_auth_token=None, token=None, **kwargs):
                return _orig_dl(*args, token=token or use_auth_token, **kwargs)

            _hf.hf_hub_download = _patched_dl

            from pyannote.audio import Pipeline

            logger.info("Loading pyannote speaker diarization pipeline...")
            _diarization_pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                use_auth_token=hf_token,
            )
            logger.info("Diarization pipeline ready.")
        except Exception as e:
            logger.error(f"Failed to load diarization pipeline: {e}")
            logger.warning("Continuing without speaker diarization.")
            return None
    return _diarization_pipeline


class LocalTranscriber:
    """
    Primary transcriber — fully local, no API cost.
    Pipeline:
      1. faster-whisper  → word-level transcript with timestamps
      2. pyannote.audio  → speaker segments (who spoke when)
      3. Merge           → assign each word/segment to Agent or Customer
    """

    def transcribe(self, audio_path: str) -> Optional[dict]:
        path = Path(audio_path)
        if not path.exists():
            logger.error(f"Audio file not found: {audio_path}")
            return None

        logger.info(f"Transcribing locally: {path.name}")

        # Step 1: Transcribe with faster-whisper
        whisper_result = self._transcribe_whisper(str(path))
        if not whisper_result:
            return None
        segments_data, audio_duration = whisper_result

        # Step 2: Diarize (speaker identification) — skip if disabled for speed
        speaker_segments = None if SKIP_DIARIZATION else self._diarize(str(path))

        # Step 3: Merge transcript + speaker labels
        if speaker_segments:
            utterances = self._merge_with_speakers(segments_data, speaker_segments)
        else:
            # No diarization — use whisper segments as-is with generic labels
            utterances = self._segments_without_diarization(segments_data)

        full_transcript = " ".join(u["text"] for u in utterances)

        logger.info(
            f"Local transcription done: {len(full_transcript)} chars, "
            f"{len(utterances)} utterances, "
            f"speakers: {set(u['speaker'] for u in utterances)}"
        )

        return {
            "transcript": full_transcript,
            "utterances": utterances,
            "source": "local",
            "audio_duration": audio_duration,
        }

    # ── Whisper ────────────────────────────────────────────────────────────────

    def _transcribe_whisper(self, audio_path: str) -> Optional[list]:
        try:
            model = _load_whisper()
            logger.info("Running faster-whisper...")

            segments, info = model.transcribe(
                audio_path,
                language="en",
                beam_size=5,
                word_timestamps=True,  # needed for accurate speaker merging
                vad_filter=True,       # skip silence
            )

            logger.info(f"Audio duration: {info.duration:.1f}s, language: {info.language}")

            result = []
            for seg in segments:
                result.append({
                    "start": round(seg.start, 2),
                    "end": round(seg.end, 2),
                    "text": seg.text.strip(),
                    "words": [
                        {"word": w.word, "start": round(w.start, 2), "end": round(w.end, 2)}
                        for w in (seg.words or [])
                    ],
                })

            logger.info(f"Whisper produced {len(result)} segments")
            return result, round(info.duration)

        except Exception as e:
            logger.error(f"faster-whisper failed: {e}")
            return None

    # ── Pyannote Diarization ───────────────────────────────────────────────────

    def _diarize(self, audio_path: str) -> Optional[list]:
        """Returns list of {start, end, speaker} dicts."""
        pipeline = _load_diarization()
        if not pipeline:
            return None

        try:
            logger.info("Running pyannote speaker diarization...")
            diarization = pipeline(audio_path)

            speaker_segs = []
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                speaker_segs.append({
                    "start": round(turn.start, 2),
                    "end": round(turn.end, 2),
                    "speaker": speaker,  # e.g. "SPEAKER_00", "SPEAKER_01"
                })

            unique = set(s["speaker"] for s in speaker_segs)
            logger.info(f"Diarization found {len(unique)} speakers: {unique}")
            return speaker_segs

        except Exception as e:
            logger.error(f"Pyannote diarization failed: {e}")
            return None

    # ── Merge Logic ────────────────────────────────────────────────────────────

    def _merge_with_speakers(self, segments: list, speaker_segments: list) -> list:
        """
        Assign each whisper segment to a speaker by finding maximum overlap
        with pyannote speaker segments.
        Maps SPEAKER_00 → Agent, SPEAKER_01 → Customer (first speaker = agent).
        """
        # Build speaker label map: first speaker encountered = Agent
        speaker_ids = []
        for s in speaker_segments:
            if s["speaker"] not in speaker_ids:
                speaker_ids.append(s["speaker"])

        speaker_map = {}
        for i, sid in enumerate(speaker_ids):
            speaker_map[sid] = "Agent" if i == 0 else f"Customer" if i == 1 else f"Speaker {i}"

        utterances = []
        for seg in segments:
            seg_mid = (seg["start"] + seg["end"]) / 2

            # Find speaker segment that contains or is closest to the midpoint
            best_speaker = "Unknown"
            best_overlap = -1

            for spk in speaker_segments:
                overlap_start = max(seg["start"], spk["start"])
                overlap_end = min(seg["end"], spk["end"])
                overlap = overlap_end - overlap_start

                if overlap > best_overlap:
                    best_overlap = overlap
                    best_speaker = speaker_map.get(spk["speaker"], spk["speaker"])

            utterances.append({
                "speaker": best_speaker,
                "text": seg["text"],
                "start": seg["start"],
                "end": seg["end"],
            })

        return utterances

    def _segments_without_diarization(self, segments: list) -> list:
        """Fallback when diarization is unavailable — label all as Unknown."""
        return [
            {
                "speaker": "Unknown",
                "text": seg["text"],
                "start": seg["start"],
                "end": seg["end"],
            }
            for seg in segments
        ]
