"""
Freshcaller API Client
Docs: https://developers.freshcaller.com/api/

Auth:     X-Api-Auth header (NOT Authorization)
Base URL: https://<account>.freshcaller.com/api/v1/
Recording endpoint: GET /api/v1/calls/{call_id}/recording/{recording_id}
  → returns 302 redirect; follow Location header to download.
"""

import os
import time
import logging
import requests
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from config.settings import FRESHCALLER_API_KEY, FRESHCALLER_DOMAIN, RECORDINGS_DIR

logger = logging.getLogger(__name__)


class FreshcallerClient:
    def __init__(self):
        if not FRESHCALLER_API_KEY:
            raise ValueError("FRESHCALLER_API_KEY is not set in .env")
        if not FRESHCALLER_DOMAIN:
            raise ValueError("FRESHCALLER_DOMAIN is not set in .env")

        self.api_key = FRESHCALLER_API_KEY
        self.base_url = f"https://{FRESHCALLER_DOMAIN}/api/v1"

        # Correct auth: X-Api-Auth header per Freshcaller docs
        self.session = requests.Session()
        self.session.headers.update({
            "X-Api-Auth": self.api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        })

        Path(RECORDINGS_DIR).mkdir(parents=True, exist_ok=True)

    def _get(self, endpoint: str, params: dict = None) -> dict:
        url = f"{self.base_url}/{endpoint}"
        response = self.session.get(url, params=params)
        response.raise_for_status()
        return response.json()

    # ── Calls ──────────────────────────────────────────────────────────────────

    def list_calls(
        self,
        page: int = 1,
        per_page: int = 100,
        from_time: datetime = None,
        to_time: datetime = None,
    ) -> list[dict]:
        """
        Fetch calls using call_metrics endpoint which supports time filtering.
        by_time[from] and by_time[to] are UTC datetime strings.
        """
        if from_time is None:
            from_time = datetime.utcnow() - timedelta(hours=24)
        if to_time is None:
            to_time = datetime.utcnow()

        params = {
            "page": page,
            "per_page": per_page,
            "by_time[from]": from_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "by_time[to]": to_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "include": "life_cycle",
        }

        try:
            data = self._get("call_metrics", params=params)
            # Response key is "call_metrics" array
            metrics = data.get("call_metrics", [])
            logger.info(f"Fetched {len(metrics)} call metrics from Freshcaller")
            return metrics
        except requests.HTTPError as e:
            logger.error(f"Failed to list calls: {e} | Response: {e.response.text[:200]}")
            return []

    def get_call(self, call_id: str) -> Optional[dict]:
        """Fetch a single call by ID."""
        try:
            data = self._get(f"calls/{call_id}")
            return data.get("call")
        except requests.HTTPError as e:
            logger.error(f"Failed to get call {call_id}: {e}")
            return None

    # ── Recordings ─────────────────────────────────────────────────────────────

    def get_recording_download_url(self, call_id: str, recording_id: str) -> Optional[str]:
        """
        GET /api/v1/calls/{call_id}/recording/{recording_id}
        Returns 200 JSON with a signed S3 download_url (expires in ~10 min).
        Download immediately after calling this.
        """
        url = f"{self.base_url}/calls/{call_id}/recording/{recording_id}"
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            # Response: {"recording": {"id": ..., "download_url": "https://s3..."}}
            download_url = data.get("recording", {}).get("download_url")
            if not download_url:
                logger.warning(f"No download_url in response for call={call_id} recording={recording_id}")
            return download_url
        except Exception as e:
            logger.error(f"Failed to get recording URL for call={call_id}: {e}")
            return None

    def download_recording(
        self, call_id: str, recording_id: str
    ) -> Optional[str]:
        """
        Downloads a recording MP3 file.
        Saves to RECORDINGS_DIR/{call_id}_{recording_id}.mp3
        Returns local file path or None on failure.
        """
        # Freshcaller recordings are WAV files
        local_path = os.path.join(RECORDINGS_DIR, f"{call_id}_{recording_id}.wav")

        if os.path.exists(local_path):
            logger.info(f"Recording already downloaded: {local_path}")
            return local_path

        download_url = self.get_recording_download_url(call_id, recording_id)
        if not download_url:
            logger.warning(f"No download URL — call {call_id}, recording {recording_id}")
            return None

        try:
            logger.info(f"Downloading: call={call_id} recording={recording_id}")
            # Download URL is a signed S3/CDN URL — no auth header needed
            response = requests.get(download_url, stream=True, timeout=120)
            response.raise_for_status()

            with open(local_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            size_kb = os.path.getsize(local_path) // 1024
            logger.info(f"Saved {size_kb}KB → {local_path}")
            return local_path

        except Exception as e:
            logger.error(f"Download failed for call {call_id}: {e}")
            return None

    # ── Main Pipeline Method ───────────────────────────────────────────────────

    def fetch_and_download_recent_calls(
        self, since_hours: int = 24
    ) -> list[dict]:
        """
        Fetch all recent call metrics + download recordings.
        Returns list of enriched dicts with local_recording_path added.

        Note: recording_id is embedded in the call object from the calls API.
        We fetch call details individually to get recording_id.
        """
        from_time = datetime.utcnow() - timedelta(hours=since_hours)
        metrics = self.list_calls(from_time=from_time)

        results = []
        for metric in metrics:
            call_id = str(metric.get("call_id"))
            recording_duration = metric.get("recording_duration", 0)

            # Skip calls with no recording
            if not recording_duration:
                logger.debug(f"Skipping call {call_id} — no recording")
                continue

            # Fetch full call object to get recording_id
            call = self.get_call(call_id)
            if not call:
                logger.warning(f"Could not fetch call details for {call_id}")
                continue

            # recording is a nested object: call.recording.id
            recording_obj = call.get("recording") or {}
            recording_id = str(recording_obj.get("id", ""))
            if not recording_id:
                logger.warning(f"No recording_id found for call {call_id}")
                continue

            local_path = self.download_recording(call_id, recording_id)
            enriched = {**metric, **call}
            enriched["local_recording_path"] = local_path
            results.append(enriched)

            time.sleep(0.3)  # polite rate limiting

        logger.info(f"Processed {len(results)} recordings from Freshcaller")
        return results

    # ── Connectivity Test ──────────────────────────────────────────────────────

    def test_connection(self) -> bool:
        """Quick auth check — fetches one call metric."""
        try:
            to_time = datetime.utcnow()
            from_time = to_time - timedelta(hours=1)
            params = {
                "per_page": 1,
                "page": 1,
                "by_time[from]": from_time.strftime("%Y-%m-%dT%H:%M:%S"),
                "by_time[to]": to_time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            response = self.session.get(
                f"{self.base_url}/call_metrics", params=params, timeout=10
            )
            response.raise_for_status()
            logger.info(f"Freshcaller connection OK — {self.base_url}")
            return True
        except requests.HTTPError as e:
            logger.error(f"Freshcaller connection failed: {e.response.status_code} {e.response.text[:200]}")
            return False
        except Exception as e:
            logger.error(f"Freshcaller connection error: {e}")
            return False
