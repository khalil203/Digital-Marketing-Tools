"""AI Research Engine (Phase 5).

Rules enforced here:
  * The model only receives facts already in our database (listed in `inputs_used`).
  * It is told never to invent statistics, relationships, contacts or results.
  * Every output is stored in ai_outputs, labelled AI-generated, with the model name.
  * Classification results become PENDING findings / suggestions — never relationships.
  * Numbers in reports and proposals come from the database, not from the model.
  * With no OPENAI_API_KEY the engine works offline with transparent templates.
"""
import json

import httpx

from .config import get_settings

SYSTEM = (
    "You are a research assistant for a Thai influencer-marketing agency. Use ONLY the facts provided in "
    "the user's JSON. Never invent numbers, follower counts, engagement, brand relationships, contacts, "
    "prices or campaign results. If something is unknown, say it is unknown. Clearly separate observed "
    "facts from your suggestions. Reply with a single JSON object matching the requested keys. "
    "Write in English unless asked otherwise; keep Thai names as written."
)


class AIUnavailable(Exception):
    pass


def ai_enabled() -> bool:
    return bool(get_settings().openai_api_key)


def call_openai(task: str, facts: dict, keys: list[str], client: httpx.Client | None = None) -> dict:
    s = get_settings()
    if not s.openai_api_key:
        raise AIUnavailable("OPENAI_API_KEY is not set")
    client = client or httpx.Client(timeout=60)
    body = {
        "model": s.openai_model,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": json.dumps({"task": task, "return_keys": keys, "facts": facts},
                                                            ensure_ascii=False, default=str)}],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "result", "strict": False,
            "schema": {"type": "object", "properties": {k: {} for k in keys}, "required": keys}}},
    }
    r = client.post("https://api.openai.com/v1/chat/completions", json=body,
                    headers={"Authorization": f"Bearer {s.openai_api_key}"})
    if r.status_code != 200:
        raise AIUnavailable(f"OpenAI error {r.status_code}: {r.text[:300]}")
    content = r.json()["choices"][0]["message"]["content"]
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise AIUnavailable("Model did not return valid JSON") from e
    return {k: data.get(k) for k in keys}


# ---------------------------------------------------------------- offline templates (no API key)

def _fmt(n):
    return f"{n:,}" if isinstance(n, int) else "unknown"


def offline_creator_summary(f: dict) -> dict:
    rel = f.get("relationships", {})
    themes = [x for x in [f.get("category")] if x]
    opp = [{"brand_category": p["category"] or "related category", "reason": "; ".join(r["reason"] for r in p["reasons"])}
           for p in f.get("affinity_predictions", [])[:3]]
    return {
        "summary": f"{f['name']} is a {f.get('category') or 'uncategorised'} creator based in "
                   f"{f.get('province') or 'an unknown location'} with {_fmt(f.get('followers'))} followers at most "
                   f"across {', '.join(f.get('platforms', [])) or 'no recorded platforms'}.",
        "content_themes": themes or ["unknown"],
        "audience_relevance": "Audience demographics are not available in the database; relevance is based on "
                              "content category and location only.",
        "observed_brand_activity": {k: len(v) for k, v in rel.items()},
        "opportunities": opp,
        "caveats": ["Generated offline from stored facts (no AI model configured).",
                    "Data labelled mock/unverified must be checked before use."],
    }


def offline_outreach(f: dict) -> dict:
    c, b = f["creator"], f["brand"]
    camp = f.get("campaign") or {}
    return {
        "subject": f"Collaboration enquiry — {b['brand_name']}" + (f" × {camp.get('campaign_name')}" if camp else ""),
        "body": (f"Hello {c['display_name'] or c['name']},\n\n"
                 f"We are reaching out on behalf of {b['brand_name']}. We enjoy your {c.get('category') or ''} content"
                 f"{' from ' + c['province'] if c.get('province') else ''} and think there could be a good fit"
                 f"{' for our campaign ' + repr(camp.get('campaign_name')) if camp else ''}.\n\n"
                 "Would you be open to a short call to discuss? Please let us know your rates and availability.\n\n"
                 "Kind regards,\n[Your name]\n[Agency]"),
        "language": "en",
    }


def offline_report_narrative(f: dict) -> dict:
    t = f.get("totals", {})
    top_region = max(f.get("by_region", {"—": 0}).items(), key=lambda x: x[1])[0]
    top_cat = max(f.get("by_category", {"—": 0}).items(), key=lambda x: x[1])[0] if f.get("by_category") else "—"
    return {"executive_summary": f"The database holds {t.get('creators', 0)} creators and {t.get('brands', 0)} brands. "
                                 f"The largest region is {top_region} and the most common category is {top_cat}. "
                                 f"{t.get('confirmed_collaborations', 0)} collaborations are confirmed by evidence.",
            "observations": ["All figures above come directly from the database."],
            "recommendations": ["Verify relationships still marked 'needs review' before using them in proposals."]}


def offline_proposal(f: dict) -> dict:
    camp = f["campaign"]
    return {"introduction": f"This proposal outlines creator recommendations for {camp['campaign_name']}"
                            f"{' (' + camp['brand_name'] + ')' if camp.get('brand_name') else ''}.",
            "approach": f"Objective: {camp.get('campaign_objective') or 'to be confirmed'}. Creators were selected "
                        "using the platform's transparent matching score (category, location, size, engagement, "
                        "brand affinity).",
            "next_steps": ["Confirm budget and deliverables", "Contact shortlisted creators (human-reviewed messages)",
                           "Agree content calendar and reporting"]}


OFFLINE = {"creator_summary": offline_creator_summary, "outreach_draft": offline_outreach,
           "report_narrative": offline_report_narrative, "proposal": offline_proposal}

TASKS = {
    "creator_summary": ("Summarise this creator for a brand marketer: content themes, audience relevance (only from "
                        "facts given), and up to 3 brand-category opportunities with reasons.",
                        ["summary", "content_themes", "audience_relevance", "observed_brand_activity", "opportunities", "caveats"]),
    "outreach_draft": ("Draft a short, polite, professional first outreach message from the agency to the creator "
                       "about the brand (and campaign if given). No promises of payment amounts. Plain text.",
                       ["subject", "body", "language"]),
    "report_narrative": ("Write an executive summary, 3–5 observations and 2–4 recommendations about this Thai creator "
                         "market data. Quote numbers exactly as given.", ["executive_summary", "observations", "recommendations"]),
    "proposal": ("Write the prose sections of a brand-facing influencer proposal: introduction, approach and next steps. "
                 "Do not include any numbers; the creator table is added separately.", ["introduction", "approach", "next_steps"]),
    "classify_evidence": ("For each brand, decide if the text shows: collaborated (say which kind: paid_partnership, "
                          "sponsored_content, brand_ambassador, gifted_product, affiliate, event_attendance, campaign), "
                          "wishlist (explicit wish to work with the brand), mentioned, or none. Quote the exact supporting "
                          "sentence. If unsure, use 'mentioned'. Return items: [{brand_id, type, collaboration_kind, quote}].",
                          ["items"]),
}


def run(kind: str, facts: dict) -> tuple[dict, str]:
    """Returns (output, model_name). Falls back to offline templates when AI is unavailable."""
    task, keys = TASKS[kind]
    if ai_enabled():
        try:
            return call_openai(task, facts, keys), get_settings().openai_model
        except AIUnavailable:
            if kind not in OFFLINE:
                raise
    if kind not in OFFLINE:
        raise AIUnavailable("This feature needs OPENAI_API_KEY.")
    return OFFLINE[kind](facts), "offline-template"
