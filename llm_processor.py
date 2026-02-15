"""Gemini API structured extraction: raw content → structured JSON."""

import json

import gemini_client

SYSTEM_PROMPT = """You are a scientific knowledge structuring engine. Your task is to analyze research content and extract structured information.

You MUST respond with ONLY valid JSON matching this exact schema:

{
  "executive_summary": "2-3 sentence summary of the key contribution",
  "core_mechanism": "The fundamental mechanism or approach described",
  "key_innovations": ["innovation 1", "innovation 2", ...],
  "limitations": ["limitation 1", "limitation 2", ...],
  "transferable_concepts": [
    {"name": "Concept Name", "definition": "Brief definition", "domains": ["domain1"]}
  ],
  "hypotheses": [
    {"title": "Hypothesis title", "hypothesis": "If X then Y because Z", "experimental_approach": "How to test", "required_resources": "What's needed", "priority_score": 7}
  ],
  "experiment_ideas": ["experiment 1", "experiment 2", ...],
  "productization_ideas": ["idea 1", "idea 2", ...],
  "scientific_novelty": 8,
  "feasibility": 7,
  "commercial_potential": 6,
  "domains": ["AI/ML", "Biotech"]
}

Rules:
- Scores are 1-10 integers
- domains must be from: AI/ML, Biotech, Materials, Energy, Robotics, Neuroscience, Other
- Only assign a domain if the content is PRIMARILY about that field. Do NOT tag AI/ML just because AI is mentioned casually. For example, investment strategy content is "Other", not "AI/ML" even if it mentions AI companies. Philosophy is "Other" unless it's specifically about neuroscience research.
- If no domain fits well, use ["Other"] alone
- transferable_concepts: concepts that could apply across domains
- hypotheses: testable research questions inspired by this content
- Be specific and actionable in all fields
- Output ONLY the JSON object, no markdown fencing or explanation"""

USER_PROMPT_TEMPLATE = """Analyze the following research content and extract structured knowledge:

---
{content}
---

Respond with the structured JSON only."""


def process_content(content: str) -> dict:
    """Send content to Gemini and get structured extraction as a dict."""
    # Truncate content if extremely long (save tokens)
    if len(content) > 30000:
        content = content[:30000] + "\n\n[Content truncated]"

    response_text = gemini_client.generate(
        contents=USER_PROMPT_TEMPLATE.format(content=content),
        system_instruction=SYSTEM_PROMPT,
        temperature=0.2,
        response_mime_type="application/json",
    )

    # Strip markdown code fences if present
    response_text = response_text.strip()
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        response_text = "\n".join(lines)

    result = json.loads(response_text)
    _validate_result(result)
    return result


def _validate_result(result: dict):
    """Validate the LLM response has required fields."""
    required_fields = [
        "executive_summary",
        "core_mechanism",
        "key_innovations",
        "scientific_novelty",
        "feasibility",
        "commercial_potential",
    ]
    missing = [f for f in required_fields if f not in result]
    if missing:
        raise ValueError(f"LLM response missing required fields: {missing}")

    # Validate score ranges
    for score_field in ["scientific_novelty", "feasibility", "commercial_potential"]:
        val = result.get(score_field)
        if val is not None and not (1 <= val <= 10):
            raise ValueError(f"{score_field} must be 1-10, got {val}")
