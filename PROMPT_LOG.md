# Prompt Log — ListenToAct Claude Integration

Documents the prompts used in `analysis/claude_analyzer.py` for transparency, debugging, and future iteration.

---

## Overview

Claude is called once per call transcript. A single API request produces the full structured analysis — call score, 15-question coverage, agent performance, sentiment, flags, and coaching notes — in a single JSON response.

- **Model:** `claude-sonnet-4-6`
- **Max tokens:** 2500
- **Temperature:** default (not set — uses Anthropic default)
- **File:** `analysis/claude_analyzer.py`

---

## System Prompt

```
You are an expert sales call quality analyst for a kitchen cabinet company.
Your job is to analyze call transcripts between a sales agent and a customer.
You must always return valid JSON — no markdown, no code blocks, just raw JSON.
```

### Design decisions

- **Domain-specific role framing.** Naming the company type (kitchen cabinet) gives Claude industry context that improves evaluation of product-specific questions and objections.
- **"Always return valid JSON"** is included in the system prompt (not just the user prompt) so it applies at the highest priority level and reduces markdown-wrapping of the response.
- Kept intentionally short. The detailed instructions live in the analysis prompt where they are closer to the task and easier to update without touching the system-level role.

---

## Analysis Prompt

The full prompt template is in `ANALYSIS_PROMPT` in `claude_analyzer.py`. The transcript is injected via `{transcript}` at the end.

### Structure

1. **JSON schema definition** — exact output structure with all field names, types, and example values
2. **Sales question library** — Q1–Q15 listed inline with stage labels
3. **Evaluation instructions** — per-question scoring rules
4. **Call score rubric** — 5-band scoring scale with explicit weighting rules
5. **Transcript** — inserted at the end
6. **Final instruction** — "Return ONLY valid JSON. No markdown, no explanations."

---

## Output Schema

Claude is instructed to return a JSON object with exactly this structure:

```json
{
  "summary": "2-3 sentence summary of what was discussed and the outcome",
  "sentiment": "positive | negative | neutral | mixed",
  "sentiment_score": 0.75,
  "call_score": 7,
  "call_outcome": "resolved | unresolved | escalated | follow_up_required",
  "sales_stage_reached": "Discovery | Qualification | Sales | Objection Handling",

  "agent_performance": {
    "empathy": 7,
    "communication_clarity": 7,
    "problem_resolution": 7,
    "professionalism": 7,
    "product_knowledge": 7
  },

  "customer_sentiment": {
    "initial": "positive | negative | neutral",
    "final": "positive | negative | neutral",
    "frustration_detected": false
  },

  "sales_questions_coverage": {
    "Q1":  { "asked": false, "answered": false, "notes": "" },
    "Q2":  { "asked": false, "answered": false, "notes": "" },
    "Q3":  { "asked": false, "answered": false, "notes": "" },
    "Q4":  { "asked": false, "answered": false, "notes": "" },
    "Q5":  { "asked": false, "answered": false, "notes": "" },
    "Q6":  { "asked": false, "answered": false, "notes": "" },
    "Q7":  { "asked": false, "answered": false, "notes": "" },
    "Q8":  { "asked": false, "answered": false, "notes": "" },
    "Q9":  { "asked": false, "answered": false, "notes": "" },
    "Q10": { "asked": false, "answered": false, "notes": "" },
    "Q11": { "asked": false, "answered": false, "notes": "" },
    "Q12": { "asked": false, "answered": false, "notes": "" },
    "Q13": { "asked": false, "answered": false, "notes": "" },
    "Q14": { "asked": false, "answered": false, "notes": "" },
    "Q15": { "asked": false, "answered": false, "notes": "" }
  },

  "stage_coverage": {
    "Discovery":          { "questions_asked": 0, "questions_total": 4, "completed": false },
    "Qualification":      { "questions_asked": 0, "questions_total": 4, "completed": false },
    "Sales":              { "questions_asked": 0, "questions_total": 4, "completed": false },
    "Objection Handling": { "questions_asked": 0, "questions_total": 3, "completed": false }
  },

  "action_items": ["action item 1"],
  "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],

  "flags": {
    "escalation_risk": false,
    "compliance_concern": false,
    "upsell_opportunity": false,
    "churn_risk": false
  },

  "coaching_notes": "1-2 sentences on what the agent did well and what to improve"
}
```

Post-processing adds three fields after Claude returns:
- `call_id`, `call_duration`, `agent_id`, `agent_name`, `direction`, `created_at` — from call metadata
- `questions_asked_count` — integer count of questions where `asked: true`
- `questions_coverage_pct` — percentage of 15 questions asked (0–100)

---

## 15-Question Sales Framework

Questions originate from the CP Prompt-X Hackathon specification. They represent the key qualification and sales steps for a kitchen cabinet inbound sales call.

### Stage 1 — Discovery (Q1–Q4)

| ID | Question |
|---|---|
| Q1 | Are you remodeling the entire kitchen or just replacing cabinets? |
| Q2 | Is this kitchen for your primary home or a rental property? |
| Q3 | What is the approximate size or layout of your kitchen? |
| Q4 | Are you planning to keep the same layout or redesign the kitchen? |

### Stage 2 — Qualification (Q5–Q8)

| ID | Question |
|---|---|
| Q5 | Do you have a preferred cabinet style (Shaker, flat panel, traditional)? |
| Q6 | Do you have a preferred cabinet color or finish? |
| Q7 | What budget range are you targeting for your kitchen cabinets? |
| Q8 | Would you like to schedule a design consultation or review designs? |

### Stage 3 — Sales (Q9–Q12)

| ID | Question |
|---|---|
| Q9  | What are your thoughts about the design proposal we shared? |
| Q10 | Are you comparing quotes from other companies? |
| Q11 | What materials are the other companies offering? |
| Q12 | Would you like help reviewing the competitor quote? |

### Stage 4 — Objection Handling (Q13–Q15)

| ID | Question |
|---|---|
| Q13 | Are there any concerns about pricing or materials? |
| Q14 | Are you interested in additional features like soft-close drawers or organizers? |
| Q15 | Do you have any concerns about delivery timelines or installation? |

### Per-question evaluation rules

Claude is instructed to:
- Set `asked: true` if the agent asked the question — exact wording or a reasonable paraphrase
- Set `answered: true` if the customer provided a clear, substantive answer
- Populate `notes` with a brief quote or context from the transcript if either is true; leave empty otherwise
- Set `sales_stage_reached` to the deepest stage the conversation actually reached
- Set `stage_coverage[stage].completed: true` only if ALL questions in that stage were asked

---

## Call Score Rubric

The scoring model is customer-outcome-focused, not technique-focused. A short call with a clearly booked follow-up scores higher than a long call with good technique but no commitment.

### Score Bands

| Score | Label | Criteria |
|---|---|---|
| 9–10 | Excellent | Customer enthusiastic. Clear commitment to next step (consultation booked, design review scheduled, deposit discussed). Agent handled everything well. |
| 7–8  | Good | Call ended positively. Customer has a clear agreed next action. Customer sentiment improved or stayed positive throughout. |
| 5–6  | Average | Decent engagement, some questions covered, no firm commitment. Customer interested but call ended without a concrete next step. |
| 3–4  | Below average | Customer hesitant or still neutral at end. Missed key qualification. No next step established. Agent missed obvious opportunities. |
| 1–2  | Poor | Customer unhappy, frustrated, or expressed dissatisfaction. Call ended negatively or unresolved. Customer unlikely to proceed. |

### Scoring Weights

Claude is given explicit positive and negative weight rules:

**Score UP:**
- Customer ends the call positively (happy, encouraged, excited)
- Customer agrees to or books a consultation or next step — significant upward weight
- Customer objections were successfully resolved
- Agent identified needs well and positioned product clearly

**Score DOWN:**
- Customer ends the call frustrated, unhappy, or dissatisfied — sharp downward weight
- Call ends with no next step, vague follow-up, or customer ghosting
- Customer expresses doubts/concerns and agent fails to address them
- Call is very short with zero qualification or engagement — score very low (1–3)

**Special case:** A short call where the customer explicitly said "call back later" and a follow-up was booked is still a good call (7+). Outcome matters; duration does not.

---

## Prompt Engineering Decisions

### 1. Schema-first prompting
The full JSON schema — including every field name, type, and an example value — is included verbatim in the prompt. This significantly reduces hallucinated field names and type mismatches compared to describing the schema in prose.

### 2. Inline question library
The 15 questions are listed inside the prompt (not just referenced). This avoids Claude needing to infer the questions and makes exact-or-paraphrase matching more reliable.

### 3. Explicit scoring rubric with weighted signals
Rather than asking Claude to "score the call quality," the rubric names concrete scenarios and explicitly marks certain signals as strong upward or downward drivers. This reduces the tendency to score around 5–6 by default.

### 4. Customer outcome over technique
The rubric is deliberately framed around what the customer said and agreed to, not whether the agent followed a checklist. This matches the business use case: a manager wants to know if the call was likely to result in a sale, not whether the agent hit every script line.

### 5. "Return ONLY valid JSON" repeated at end
The instruction to return only raw JSON appears both in the system prompt (role-level) and as the final line of the analysis prompt. Repetition reduces the frequency of Claude wrapping output in markdown code fences, which would break `json.loads()`.

### 6. Python `str.format()` escaping
The prompt template uses `{{` and `}}` for all literal curly braces in the schema, since the template is filled with `ANALYSIS_PROMPT.format(transcript=formatted_transcript)`. This is a maintenance consideration: any additions to the schema must use double-brace escaping.

### 7. Single API call per call
All 15 question evaluations, the score, sentiment, agent performance, flags, and coaching notes are requested in a single Claude call. This keeps cost and latency low (one API call = one call processed) and avoids consistency issues that could arise from multiple passes over the same transcript.

---

## Error Handling

- `json.JSONDecodeError` — logged with the first 300 characters of the raw response for diagnosis; returns `None`
- `anthropic.APIError` — logged; returns `None`
- Empty transcript — detected before the API call; returns `None` with a warning log
- The pipeline in `main.py` treats a `None` analysis as a processing failure and logs it, but continues to the next call
