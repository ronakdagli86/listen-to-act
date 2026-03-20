import os
from dotenv import load_dotenv

load_dotenv(override=True)

# Freshcaller
FRESHCALLER_API_KEY = os.getenv("FRESHCALLER_API_KEY")
FRESHCALLER_DOMAIN = os.getenv("FRESHCALLER_DOMAIN")
# Base URL is constructed in freshcaller/client.py using FRESHCALLER_DOMAIN

# Deepgram
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")

# Anthropic / Claude
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
CLAUDE_MODEL = "claude-sonnet-4-6"

# Whisper
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "medium")

# Paths
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./output")
RECORDINGS_DIR = os.getenv("RECORDINGS_DIR", "./recordings")

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
SKIP_DIARIZATION = os.getenv("SKIP_DIARIZATION", "false").lower() == "true"
