# ListenToAct

AI-powered call intelligence for a kitchen cabinet sales company. Fetches call recordings from Freshcaller, transcribes them locally at zero API cost, analyzes them with Claude against a 15-question sales framework, and displays insights in a Streamlit dashboard.

---

## What It Does

1. **Fetches** call recordings from Freshcaller via REST API (or reads from a local folder)
2. **Transcribes** audio locally using faster-whisper with speaker diarization via pyannote.audio
3. **Analyzes** the transcript with Claude against a 15-question kitchen cabinet sales framework
4. **Saves** structured JSON results to `/output`
5. **Displays** results in a 3-page Streamlit dashboard with call scores, sales coverage, and coaching notes

---

## Project Structure

```
ListenToAct/
├── main.py                        # Pipeline entry point (3 modes: api, folder, single)
├── requirements.txt
├── .env                           # Secrets — gitignored (copy from .env.example)
├── .streamlit/
│   └── config.toml                # Streamlit theme config
│
├── freshcaller/
│   └── client.py                  # Freshcaller API client
│                                  #   GET /api/v1/call_metrics  — list calls with time filter
│                                  #   GET /api/v1/calls/{id}    — fetch recording_id
│                                  #   GET /api/v1/calls/{id}/recording/{rid} — signed download URL
│
├── transcription/
│   ├── transcriber.py             # Orchestrator: primary → fallback logic
│   ├── local_transcriber.py       # Primary: faster-whisper + pyannote.audio diarization
│   └── whisper_transcriber.py     # Fallback: openai-whisper (no diarization)
│
├── analysis/
│   └── claude_analyzer.py         # Claude API call, prompt, JSON parsing, coverage scoring
│
├── config/
│   └── settings.py                # Reads env vars, exports constants
│
├── dashboard/
│   └── app.py                     # Streamlit app — Dashboard, Sales Coverage, Call Details
│
├── recordings/                    # Downloaded or manually placed audio files (gitignored)
└── output/                        # JSON analysis results, one file per call (gitignored)
```

---

## Setup

### 1. System Requirements

```bash
# macOS
brew install ffmpeg

# Python 3.9 or higher required
python3 --version
```

### 2. Install Python Dependencies

```bash
pip3 install -r requirements.txt
```

> **Note:** `pyannote.audio` installs PyTorch and several ML libraries. The first install takes a few minutes.

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

```dotenv
# Freshcaller — required for api mode
FRESHCALLER_API_KEY=your_api_key_here
FRESHCALLER_DOMAIN=yourcompany.freshcaller.com

# Anthropic — required for analysis
ANTHROPIC_API_KEY=sk-ant-...

# Hugging Face — required for speaker diarization
# Free token at https://huggingface.co/settings/tokens
# Also accept model terms at:
#   https://huggingface.co/pyannote/speaker-diarization-3.1
#   https://huggingface.co/pyannote/segmentation-3.0
HF_TOKEN=hf_...

# Whisper model size: tiny | base | small | medium | large
# Smaller = faster, less accurate. Default: base
WHISPER_MODEL=base

# Set to true to skip speaker diarization (~30 sec/call vs ~5 min/call)
SKIP_DIARIZATION=false
```

### 4. First Run — pyannote Model Download

The first run with diarization enabled will download the pyannote models (~500 MB). This is a one-time download cached locally.

If you haven't accepted the model terms on Hugging Face, you will get a 403 error. Visit both model pages linked above, log in, and accept the terms.

---

## Run Commands

### Process audio files from the `/recordings` folder

```bash
python3 main.py --mode folder
```

Place `.mp3`, `.wav`, or `.m4a` files in the `recordings/` directory. Already-processed files are skipped automatically (checked against `output/{call_id}.json`).

### Fetch and process calls from Freshcaller

```bash
python3 main.py --mode api --hours 24
```

Fetches all calls with recordings from the last N hours, downloads the audio, and runs the full pipeline.

### Process a single file

```bash
python3 main.py --mode single --file path/to/call.mp3
```

### Launch the dashboard

```bash
python3 -m streamlit run dashboard/app.py
```

> Use `python3 -m streamlit run` rather than `streamlit run` to ensure the correct Python environment is used.

---

## Output Format

Each processed call produces a JSON file at `output/{call_id}.json`. Key fields:

| Field | Description |
|---|---|
| `call_score` | 1–10 score based on customer outcome |
| `sales_stage_reached` | Deepest stage reached: Discovery / Qualification / Sales / Objection Handling |
| `sales_questions_coverage` | Per-question: asked, answered, notes (Q1–Q15) |
| `stage_coverage` | Per-stage: questions asked count and completion flag |
| `agent_performance` | 5 sub-scores: empathy, communication_clarity, problem_resolution, professionalism, product_knowledge |
| `customer_sentiment` | initial, final, frustration_detected |
| `flags` | escalation_risk, compliance_concern, upsell_opportunity, churn_risk |
| `coaching_notes` | 1–2 sentence coaching summary |
| `action_items` | List of follow-up actions from the call |
| `transcript_formatted` | Speaker-labeled transcript sent to Claude |

---

## Performance Notes

| Configuration | Approx. time per call |
|---|---|
| faster-whisper + pyannote diarization | ~5 minutes |
| faster-whisper, SKIP_DIARIZATION=true | ~30 seconds |
| openai-whisper fallback | ~1–3 minutes |

Processing time depends on call duration and machine specs. The `medium` Whisper model offers a good accuracy/speed tradeoff for sales calls.

---

## Architecture Overview

```
Freshcaller API
      │
      ▼
FreshcallerClient          ← freshcaller/client.py
  list_calls (call_metrics)
  get_call (recording_id)
  download_recording (signed S3 URL)
      │
      ▼ audio file (.wav)
Transcriber                ← transcription/transcriber.py
  LocalTranscriber         ← faster-whisper + pyannote.audio
    │  (on failure)
  WhisperTranscriber       ← openai-whisper
      │
      ▼ formatted transcript [Agent]: / [Customer]:
ClaudeAnalyzer             ← analysis/claude_analyzer.py
  claude-sonnet-4-6
  15-question sales framework
      │
      ▼ structured JSON
output/{call_id}.json
      │
      ▼
Streamlit Dashboard        ← dashboard/app.py
  Page 1: Dashboard        ← KPIs, score distribution, trends
  Page 2: Sales Coverage   ← Q1–Q15 heatmap, stage funnel
  Page 3: Call Details     ← individual call deep-dive
```

---

## Freshcaller API Notes

- Auth header: `X-Api-Auth` (not `Authorization Bearer`)
- Call list endpoint: `GET /api/v1/call_metrics` with `by_time[from]` and `by_time[to]` UTC params
- Recording download: `GET /api/v1/calls/{call_id}/recording/{recording_id}` returns a signed S3 URL (expires ~10 minutes)
- Recordings are WAV files saved as `recordings/{call_id}_{recording_id}.wav`

---

## Dependencies

| Package | Purpose |
|---|---|
| `faster-whisper` | Local speech-to-text (primary transcription) |
| `pyannote.audio` | Speaker diarization — identifies Agent vs Customer |
| `openai-whisper` | Fallback transcription |
| `anthropic` | Claude API client |
| `streamlit` | Dashboard UI |
| `plotly` | Charts and visualizations |
| `pandas` | Data manipulation |
| `requests` | HTTP client for Freshcaller API |
| `python-dotenv` | Environment variable loading |
| `ffmpeg` (system) | Audio decoding — required by all Whisper variants |
