"""
Claude Analysis Layer
Analyzes call transcripts against the 15-question sales framework
from the CP Prompt-X Hackathon spec.
"""

import json
import logging
from typing import Optional

import anthropic

from config.settings import ANTHROPIC_API_KEY, CLAUDE_MODEL

logger = logging.getLogger(__name__)

# ── Sales Question Library (from Hackathon spec) ───────────────────────────────
SALES_QUESTIONS = {
    "Q1":  {"text": "Are you remodeling the entire kitchen or just replacing cabinets?",       "stage": "Discovery"},
    "Q2":  {"text": "Is this kitchen for your primary home or a rental property?",             "stage": "Discovery"},
    "Q3":  {"text": "What is the approximate size or layout of your kitchen?",                 "stage": "Discovery"},
    "Q4":  {"text": "Are you planning to keep the same layout or redesign the kitchen?",       "stage": "Discovery"},
    "Q5":  {"text": "Do you have a preferred cabinet style (Shaker, flat panel, traditional)?","stage": "Qualification"},
    "Q6":  {"text": "Do you have a preferred cabinet color or finish?",                        "stage": "Qualification"},
    "Q7":  {"text": "What budget range are you targeting for your kitchen cabinets?",          "stage": "Qualification"},
    "Q8":  {"text": "Would you like to schedule a design consultation or review designs?",     "stage": "Qualification"},
    "Q9":  {"text": "What are your thoughts about the design proposal we shared?",             "stage": "Sales"},
    "Q10": {"text": "Are you comparing quotes from other companies?",                          "stage": "Sales"},
    "Q11": {"text": "What materials are the other companies offering?",                        "stage": "Sales"},
    "Q12": {"text": "Would you like help reviewing the competitor quote?",                     "stage": "Sales"},
    "Q13": {"text": "Are there any concerns about pricing or materials?",                      "stage": "Objection Handling"},
    "Q14": {"text": "Are you interested in additional features like soft-close drawers or organizers?", "stage": "Objection Handling"},
    "Q15": {"text": "Do you have any concerns about delivery timelines or installation?",      "stage": "Objection Handling"},
}

STAGES = ["Discovery", "Qualification", "Sales", "Objection Handling"]

SYSTEM_PROMPT = """You are an expert sales call quality analyst for a kitchen cabinet company.
Your job is to analyze call transcripts between a sales agent and a customer.
You must always return valid JSON — no markdown, no code blocks, just raw JSON."""

ANALYSIS_PROMPT = """Analyze the following sales call transcript and return a JSON object with EXACTLY this structure:

{{
  "summary": "2-3 sentence summary of what was discussed and the outcome",
  "sentiment": "positive | negative | neutral | mixed",
  "sentiment_score": 0.75,
  "call_score": 7,
  "call_outcome": "resolved | unresolved | escalated | follow_up_required",
  "sales_stage_reached": "Discovery | Qualification | Sales | Objection Handling",
  "agent_performance": {{
    "empathy": 7,
    "communication_clarity": 7,
    "problem_resolution": 7,
    "professionalism": 7,
    "product_knowledge": 7
  }},
  "customer_sentiment": {{
    "initial": "positive | negative | neutral",
    "final": "positive | negative | neutral",
    "frustration_detected": false
  }},
  "sales_questions_coverage": {{
    "Q1":  {{"asked": false, "answered": false, "notes": ""}},
    "Q2":  {{"asked": false, "answered": false, "notes": ""}},
    "Q3":  {{"asked": false, "answered": false, "notes": ""}},
    "Q4":  {{"asked": false, "answered": false, "notes": ""}},
    "Q5":  {{"asked": false, "answered": false, "notes": ""}},
    "Q6":  {{"asked": false, "answered": false, "notes": ""}},
    "Q7":  {{"asked": false, "answered": false, "notes": ""}},
    "Q8":  {{"asked": false, "answered": false, "notes": ""}},
    "Q9":  {{"asked": false, "answered": false, "notes": ""}},
    "Q10": {{"asked": false, "answered": false, "notes": ""}},
    "Q11": {{"asked": false, "answered": false, "notes": ""}},
    "Q12": {{"asked": false, "answered": false, "notes": ""}},
    "Q13": {{"asked": false, "answered": false, "notes": ""}},
    "Q14": {{"asked": false, "answered": false, "notes": ""}},
    "Q15": {{"asked": false, "answered": false, "notes": ""}}
  }},
  "stage_coverage": {{
    "Discovery":          {{"questions_asked": 0, "questions_total": 4, "completed": false}},
    "Qualification":      {{"questions_asked": 0, "questions_total": 4, "completed": false}},
    "Sales":              {{"questions_asked": 0, "questions_total": 4, "completed": false}},
    "Objection Handling": {{"questions_asked": 0, "questions_total": 3, "completed": false}}
  }},
  "action_items": ["action item 1"],
  "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],
  "flags": {{
    "escalation_risk": false,
    "compliance_concern": false,
    "upsell_opportunity": false,
    "churn_risk": false
  }},
  "coaching_notes": "1-2 sentences on what the agent did well and what to improve"
}}

SALES QUESTION LIBRARY — evaluate each against the transcript:
Q1  [Discovery]          Are you remodeling the entire kitchen or just replacing cabinets?
Q2  [Discovery]          Is this kitchen for your primary home or a rental property?
Q3  [Discovery]          What is the approximate size or layout of your kitchen?
Q4  [Discovery]          Are you planning to keep the same layout or redesign the kitchen?
Q5  [Qualification]      Do you have a preferred cabinet style (Shaker, flat panel, traditional)?
Q6  [Qualification]      Do you have a preferred cabinet color or finish?
Q7  [Qualification]      What budget range are you targeting for your kitchen cabinets?
Q8  [Qualification]      Would you like to schedule a design consultation or review designs?
Q9  [Sales]              What are your thoughts about the design proposal we shared?
Q10 [Sales]              Are you comparing quotes from other companies?
Q11 [Sales]              What materials are the other companies offering?
Q12 [Sales]              Would you like help reviewing the competitor quote?
Q13 [Objection Handling] Are there any concerns about pricing or materials?
Q14 [Objection Handling] Are you interested in additional features like soft-close drawers or organizers?
Q15 [Objection Handling] Do you have any concerns about delivery timelines or installation?

Instructions:
- For each question, set "asked": true if the agent asked it (exact or paraphrased)
- Set "answered": true if the customer provided a clear answer
- In "notes" add a brief quote or context if asked/answered, else leave empty
- "sales_stage_reached": the deepest stage the conversation reached
- "stage_coverage.completed": true if ALL questions in that stage were asked

CALL SCORE RUBRIC (1-10) — score is driven by CUSTOMER OUTCOME and BUSINESS VALUE, not just technique:
  9-10  Excellent  : Customer is enthusiastic. Clear commitment to next step (consultation booked,
                     design review scheduled, deposit discussed). Agent handled everything well.
  7-8   Good       : Call ended positively. Customer has a clear agreed next action.
                     Customer sentiment improved or stayed positive throughout.
  5-6   Average    : Decent engagement, some questions covered, but no firm commitment.
                     Customer interested but conversation ended without a concrete next step.
  3-4   Below avg  : Customer was hesitant or still neutral at end. Missed key qualification.
                     No next step established. Agent missed obvious opportunities.
  1-2   Poor       : Customer was UNHAPPY, FRUSTRATED, or expressed dissatisfaction.
                     Call ended negatively or unresolved. Customer unlikely to proceed.

SCORING RULES — weight these factors heavily:
  ++ Customer ends the call positively (happy, encouraged, excited) → score UP
  ++ Customer agrees to or books a consultation / next step → score UP significantly
  ++ Customer's objections were successfully resolved → score UP
  ++ Agent identified needs well and positioned product clearly → score UP
  -- Customer ends the call FRUSTRATED, UNHAPPY, or DISSATISFIED → score DOWN sharply
  -- Call ends with no next step, vague follow-up, or customer ghosting → score DOWN
  -- Customer expresses doubts/concerns and agent fails to address them → score DOWN
  -- Call is very short with zero qualification or engagement → score very low (1-3)
  NOTE: A short call where customer gave a clear "call back later" with a follow-up booked
        is still a GOOD call (7+). Judge outcome, not duration.

TRANSCRIPT:
{transcript}

Return ONLY valid JSON. No markdown, no explanations."""


class ClaudeAnalyzer:
    def __init__(self):
        if not ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not set in .env")
        self.client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    def analyze(self, formatted_transcript: str, call_meta: dict = None) -> Optional[dict]:
        if not formatted_transcript or not formatted_transcript.strip():
            logger.warning("Empty transcript — skipping analysis")
            return None

        prompt = ANALYSIS_PROMPT.format(transcript=formatted_transcript)

        try:
            logger.info("Sending transcript to Claude for analysis...")

            message = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=2500,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )

            raw_response = message.content[0].text.strip()
            analysis = json.loads(raw_response)

            # Attach metadata
            if call_meta:
                analysis["call_id"] = call_meta.get("id")
                analysis["call_duration"] = call_meta.get("duration")
                analysis["agent_id"] = call_meta.get("agent_id")
                analysis["agent_name"] = call_meta.get("assigned_agent_name", "Unknown")
                analysis["direction"] = call_meta.get("direction", "unknown")
                analysis["created_at"] = call_meta.get("created_time")

            # Compute question coverage score
            coverage = analysis.get("sales_questions_coverage", {})
            asked_count = sum(1 for q in coverage.values() if q.get("asked"))
            analysis["questions_asked_count"] = asked_count
            analysis["questions_coverage_pct"] = round((asked_count / 15) * 100)

            logger.info(
                f"Analysis complete — Score: {analysis.get('call_score')}/10 | "
                f"Stage: {analysis.get('sales_stage_reached')} | "
                f"Questions: {asked_count}/15 | "
                f"Sentiment: {analysis.get('sentiment')}"
            )
            return analysis

        except json.JSONDecodeError as e:
            logger.error(f"Claude returned invalid JSON: {e}\nRaw: {raw_response[:300]}")
            return None
        except anthropic.APIError as e:
            logger.error(f"Claude API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return None
