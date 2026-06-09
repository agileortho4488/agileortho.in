"""
Outbound Personalizer (Angle A) — Claude-generated personalized WhatsApp openers.

WhatsApp cold outbound MUST go through an approved template, so we cannot send
free-form AI text as a first-touch message. Instead we generate a short, warm,
specialty-aware OPENER LINE and inject it into the template via a body variable
(token `{{ai_opener}}`).

Cost control:
  • Each opener is cached on the lead doc (`ai_opener` + `ai_opener_at`).
  • Claude is only called once per lead unless `force=True`.
  • Batch generation is capped per call so admin actions never time out.

Safety:
  • Output is sanitized to a single line (no newlines/tabs), emojis stripped,
    whitespace collapsed, length capped — so Interakt/Meta won't reject the
    template body variable.
  • If Claude fails, a deterministic category-based fallback opener is used.
"""
from __future__ import annotations

import os
import re
import uuid
import logging
from datetime import datetime, timezone

from db import leads_col

EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")

OPENER_MODEL = "claude-sonnet-4-20250514"
MAX_OPENER_CHARS = 200

SYSTEM_PROMPT = """You write ONE short, warm, personalized opening line for a first-touch B2B WhatsApp message.

The sender is Agile Healthcare — Telangana's authorized Meril Life Sciences master franchise, supplying CDSCO-approved orthopedic implants, trauma plates, joint replacement & spine systems, endoscopy and cardiovascular devices to hospitals and clinics, with 24h delivery across Telangana.

The recipient is a medical facility (hospital / clinic / surgeon). You are given their name, type/specialty, district and what they were found searching for.

Write a single opening clause that:
- References their specific specialty or facility type so it feels hand-written (NOT generic).
- Naturally bridges to a relevant Meril product category for that specialty.
- Is professional, respectful, and concise — like a sales rep who did their homework.

HARD RULES:
- Output ONLY the line itself. No greeting ("Hi"/"Dear"), no signature, no quotes, no emojis.
- Maximum 20 words. Single sentence. NO line breaks.
- Do NOT mention prices, discounts, or guarantees.
- Do NOT invent facts about the facility beyond its type/specialty/location.
"""

# Specialty → relevant Meril category, used by the deterministic fallback.
_CATEGORY_HINTS = [
    (("orthop", "trauma", "fracture", "bone"), "orthopedic & trauma implants"),
    (("joint", "knee", "hip", "arthro"), "knee & hip replacement systems"),
    (("spine", "neuro"), "spine implants"),
    (("cardio", "heart", "cath"), "cardiovascular stents"),
    (("ent",), "ENT devices"),
    (("uro",), "urology devices"),
    (("eye", "ophthal"), "surgical specialities"),
    (("diagnostic", "lab", "patho"), "IVD & diagnostics"),
    (("endo", "gastro"), "endo-surgery instruments"),
    (("sports",), "sports medicine implants"),
]


def _sanitize(line: str) -> str:
    if not line:
        return ""
    # Strip code fences / quotes Claude sometimes adds
    line = line.strip().strip('"').strip("'").strip("`").strip()
    # Remove emojis & non-text symbols (keep basic punctuation)
    line = re.sub(r"[^\w\s,.\-&/()'+%:]", "", line, flags=re.UNICODE)
    # Collapse all whitespace (incl. newlines/tabs) to single spaces
    line = re.sub(r"\s+", " ", line).strip()
    if len(line) > MAX_OPENER_CHARS:
        line = line[:MAX_OPENER_CHARS].rsplit(" ", 1)[0]
        # Drop a trailing dangling word (preposition/article) left by truncation
        _DANGLERS = {"for", "your", "and", "to", "the", "of", "with",
                     "a", "an", "in", "on", "at", "by", "our", "their", "both"}
        words = line.split(" ")
        while words and words[-1].lower().strip(",.;:") in _DANGLERS:
            words.pop()
        line = " ".join(words).rstrip(",.;:") + "."
    return line


def _lead_profile(lead: dict) -> dict:
    return {
        "facility": (lead.get("hospital_clinic") or lead.get("name") or "").strip()[:120],
        "type": (lead.get("gmaps_category") or "").strip()[:60],
        "district": (lead.get("district") or "").strip()[:60],
        "specialty": (lead.get("gmaps_search_query") or lead.get("product_interest") or "").strip()[:80],
        "rating": str(lead.get("gmaps_rating") or "").strip()[:8],
    }


def _fallback_opener(profile: dict) -> str:
    facility = profile.get("facility") or "your facility"
    blob = " ".join([profile.get("type", ""), profile.get("specialty", "")]).lower()
    category = "orthopedic & trauma implants"
    for keys, cat in _CATEGORY_HINTS:
        if any(k in blob for k in keys):
            category = cat
            break
    district = profile.get("district") or "Telangana"
    return _sanitize(
        f"Saw that {facility} serves patients in {district} — we supply CDSCO-approved Meril {category} with 24h delivery."
    )


async def _call_claude(profile: dict) -> str:
    user_prompt = (
        f"Facility name: {profile.get('facility') or 'Unknown'}\n"
        f"Facility type/specialty: {profile.get('type') or 'general medical'}\n"
        f"District: {profile.get('district') or 'Telangana'}\n"
        f"Found searching for: {profile.get('specialty') or 'medical services'}\n"
        "Write the personalized opening line now."
    )
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"opener-{uuid.uuid4().hex[:8]}",
        system_message=SYSTEM_PROMPT,
    ).with_model("anthropic", OPENER_MODEL)
    raw = await chat.send_message(UserMessage(text=user_prompt))
    return _sanitize(raw or "")


async def generate_opener(lead: dict, force: bool = False) -> dict:
    """Generate (or return cached) personalized opener for a lead.

    Returns {opener, cached, source}. Persists the result on the lead doc.
    """
    cached = (lead.get("ai_opener") or "").strip()
    if cached and not force:
        return {"opener": cached, "cached": True, "source": "cache"}

    profile = _lead_profile(lead)
    source = "ai"
    try:
        opener = await _call_claude(profile)
    except Exception as e:
        logging.exception(f"opener generation failed: {e}")
        opener = ""
    if not opener:
        opener = _fallback_opener(profile)
        source = "fallback"

    # Persist on the lead (match by _id when available, else phone)
    target = None
    if lead.get("_id") is not None:
        target = {"_id": lead["_id"]}
    elif lead.get("phone_whatsapp"):
        target = {"phone_whatsapp": lead["phone_whatsapp"]}
    if target:
        await leads_col.update_one(target, {"$set": {
            "ai_opener": opener,
            "ai_opener_source": source,
            "ai_opener_at": datetime.now(timezone.utc).isoformat(),
        }})

    return {"opener": opener, "cached": False, "source": source}


async def ensure_opener_for_send(lead: dict) -> str:
    """Used by the outbound sender — returns a ready-to-inject opener string."""
    res = await generate_opener(lead, force=False)
    return res.get("opener", "")


# ============================================================
# Lead lookup helpers (for admin preview/batch endpoints)
# ============================================================
async def _find_lead(lead_id: str = "", phone: str = "") -> dict | None:
    if lead_id:
        from bson import ObjectId
        q = {"$or": [{"id": lead_id}]}
        try:
            q["$or"].append({"_id": ObjectId(lead_id)})
        except Exception:
            pass
        doc = await leads_col.find_one(q)
        if doc:
            return doc
    if phone:
        digits = "".join(c for c in phone if c.isdigit())
        if digits.startswith("91") and len(digits) > 10:
            digits = digits[2:]
        return await leads_col.find_one({"phone_whatsapp": digits})
    return None


async def preview_opener(lead_id: str = "", phone: str = "", force: bool = True) -> dict:
    """Generate a fresh opener for a single lead (admin preview)."""
    lead = await _find_lead(lead_id=lead_id, phone=phone)
    if not lead:
        return {"error": "lead_not_found"}
    res = await generate_opener(lead, force=force)
    return {
        "facility": lead.get("hospital_clinic") or lead.get("name", ""),
        "type": lead.get("gmaps_category", ""),
        "district": lead.get("district", ""),
        "phone": lead.get("phone_whatsapp", ""),
        **res,
    }


async def sample_leads_with_openers(source: str = "google_maps", limit: int = 8) -> list:
    """Return a few leads (with cached opener if present) for the UI preview panel."""
    filt = {"phone_whatsapp": {"$nin": [None, ""]}}
    if source:
        filt["source"] = source
    docs = await leads_col.find(
        filt,
        {"_id": 0, "name": 1, "hospital_clinic": 1, "district": 1,
         "gmaps_category": 1, "gmaps_search_query": 1, "phone_whatsapp": 1,
         "ai_opener": 1, "ai_opener_source": 1, "ai_opener_at": 1},
    ).sort("created_at", -1).limit(limit).to_list(limit)
    return docs


async def generate_batch(source: str = "google_maps", status: str = "",
                         limit: int = 50, force: bool = False) -> dict:
    """Pre-generate + cache openers for a batch of matching leads.

    Capped so the request never times out. Skips leads that already have a
    cached opener unless force=True.
    """
    limit = max(1, min(int(limit), 100))
    filt = {"phone_whatsapp": {"$nin": [None, ""]}}
    if source:
        filt["source"] = source
    if status:
        filt["status"] = status
    if not force:
        filt["$or"] = [{"ai_opener": {"$exists": False}}, {"ai_opener": ""}]

    docs = await leads_col.find(filt).sort("created_at", -1).limit(limit).to_list(limit)
    generated = 0
    fallback = 0
    for lead in docs:
        res = await generate_opener(lead, force=force)
        if res.get("source") == "fallback":
            fallback += 1
        else:
            generated += 1
    return {
        "processed": len(docs),
        "ai_generated": generated,
        "fallback_used": fallback,
        "source": source,
        "force": force,
    }
