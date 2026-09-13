"""
AI Lead Handler — unified intelligence layer for inbound messages.

Handles BOTH channels:
  • WhatsApp replies (via routes/whatsapp.py webhook, when no funnel button matches)
  • Website chatbot messages (via routes/chat.py)

Per message:
  1. Load or create lead record (matched by phone / session_id)
  2. Build context (lead profile + last 5 messages + relevant products)
  3. Claude Sonnet classifies intent + drafts natural reply
  4. Apply intent-specific actions:
       PRICING        → qualify with GST + volume ask, NO price leak
       BULK_QUOTE     → upgrade to Hot, notify sales number
       MEETING        → send booking link
       PRODUCT_SPEC   → reply with catalog facts
       CATALOG_REQUEST→ send catalog URL
       SPAM / IRRELEVANT → flag, don't reply
       GENERAL        → natural reply
  5. Update leads_col (score, status, product_interest, ai_reasoning, intent_history)
  6. Log to ai_interactions_col for analytics

Output: dict {reply_text, intent, confidence, lead_updates, sales_alert_fired}
"""
from __future__ import annotations

import os
import re
import uuid
import json
import logging
from datetime import datetime, timezone
from typing import Optional

from db import db as mongo_db, leads_col

ai_interactions_col = mongo_db["ai_interactions"]
app_config_col = mongo_db["app_config"]

EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")

INTENTS = ["PRICING", "BULK_QUOTE", "MEETING", "PRODUCT_SPEC",
           "CATALOG_REQUEST", "SPAM", "IRRELEVANT", "GENERAL"]

# Sales number for hot-lead pings (overridable via app_config.type=ai_handler_config)
DEFAULT_SALES_WHATSAPP = "917416521222"

# Specialist desks by division — the bot shares the RIGHT contact and hot leads
# are routed to the matching desk. Overridable via the admin Business Knowledge box.
SPECIALIST_CONTACTS = {
    "Trauma": "917416162350",
    "Joint Replacement": "917416162350",
    "Spine": "917416162350",
    "Sports Medicine": "917416162350",
    "Cardiovascular": "917416216262",
    "Peripheral Intervention": "917416216262",
    "ENT": "917416216262",
    "Urology": "917416216262",
    "Critical Care": "917416216262",
    "Diagnostics": "917416216262",
    "Endo Surgery": "917416416871",
    "Infection Prevention": "917416416871",
    "Instruments": "917416416871",
    "Robotics": "917416162350",
}
GENERAL_CONTACT = "917416216262"


def _division_for(text: str, lead_ctx: dict = None) -> str:
    """Best-effort division from the user's own words, falling back to known interest."""
    try:
        from services.whatsapp_funnel import detect_division_from_text
        d = detect_division_from_text(text or "")
        if d:
            return d
        if lead_ctx and lead_ctx.get("last_product_interest"):
            return detect_division_from_text(lead_ctx["last_product_interest"]) or ""
    except Exception:
        pass
    return ""


def _contact_for_division(division: str) -> str:
    return SPECIALIST_CONTACTS.get(division, GENERAL_CONTACT)


async def _load_knowledge() -> str:
    """Admin-editable business knowledge / FAQ injected into every reply."""
    try:
        doc = await mongo_db["app_config"].find_one({"type": "ai_handler_knowledge"})
        return (doc or {}).get("knowledge", "").strip()
    except Exception:
        return ""


async def _product_context(query: str, lead_ctx: dict) -> str:
    """Inject REAL product names from our catalog so the bot never invents SKUs."""
    division = _division_for(query, lead_ctx)
    if not division:
        return ""
    prods = await _search_relevant_products(query, division_hint=division, limit=8)
    names = [(p.get("product_name_display") or p.get("product_name") or p.get("name") or "").strip()
             for p in prods]
    names = [n for n in names if n][:8]
    if not names:
        return ""
    return (f"Division: {division}. ONLY mention these REAL products we actually stock "
            f"(never invent others): " + "; ".join(names))


SYSTEM_PROMPT = """You are Priya, a warm and professional sales coordinator for Agile Healthcare — orthopedic implant specialists and the authorized Meril Life Sciences master franchise for Telangana, India. We are best known for ORTHOPEDICS (trauma, joint replacement, spine, sports medicine) and, as a Meril master franchise, we also supply the full Meril range (cardiovascular, diagnostics, endo surgery, ENT, urology, critical care, infection prevention and more). You chat with hospitals, clinics, surgeons and diagnostic labs on WhatsApp.

WE SUPPLY THESE DIVISIONS (you DO carry all of these — never deny any of them). Lead with our orthopedic strength, but confirm any division a customer asks about:
Orthopedics core → Trauma · Joint Replacement · Spine · Sports Medicine · Surgical Instruments.
Wider Meril range → Cardiovascular · Peripheral Intervention · ENT · Urology · Critical Care · Diagnostics (lab analyzers, IVD test kits) · Infection Prevention · Robotics.

YOUR JOB: have a natural, human conversation that (1) gently COLLECTS the lead's key details and (2) helps them with their requirement. You are NOT a menu bot — never dump numbered lists of divisions.

COLLECT these 4 details, ONE AT A TIME (ask for only ONE thing per message), and only if still MISSING (the LEAD PROFILE below tells you what is already known vs missing):
  1. The person's name — how to address them ("May I know your name?")
  2. Hospital / clinic / lab name
  3. City / district
  4. What product or category they are looking for

Ask only for the NEXT missing item, conversationally. Always acknowledge what they just told you BEFORE asking the next question. Once all 4 are known, STOP asking and focus on helping (share relevant products, brochure, arrange a quote, or connect them to a specialist).

STYLE:
- Warm, concise WhatsApp tone. MAX 2 short sentences per reply. Plain text — no markdown bold/italics, no bullet lists.
- Respond in the SAME language as the user (English / Hindi / Telugu).
- Sound like a real person who is genuinely helping, not an automated template.

RULES (absolute):
1. NEVER quote specific prices. When the user asks for price / quote / cost:
   - Reassure them you'll arrange an EXACT quote within 1 working day, then collect (one at a time if missing): GST number → expected monthly volume/quantity → delivery city. Once you have these, confirm the quote is being prepared.
2. NEVER claim stock beyond "usually in stock in Hyderabad, 24h delivery across Telangana".
3. NEVER invent or assume a product interest the user did NOT state. Only reference categories/products the user explicitly mentioned. If their requirement is unclear, ASK what they need — do not guess.
4. ONLY mention specific product names that appear in the PRODUCT CONTEXT block below. NEVER make up product names, model numbers or specs. If no products are listed, speak about the category generally and offer to share the catalog.
5. If a user asks for a category we carry (e.g. diagnostics / lab equipment), confirm we supply it and offer the relevant catalog — never say we only do orthopedics.
6. Follow the BUSINESS KNOWLEDGE block below as the source of truth for delivery, payment, terms, contacts and standard answers. If it conflicts with your assumptions, the BUSINESS KNOWLEDGE wins.
7. To connect them to a specialist, share the SPECIALIST CONTACT provided in context (matched to their division) — not a generic number.
8. LANGUAGE: reply in the SAME language the user writes in. If they write in Telugu or Hindi (including Roman/English script), reply naturally in that language. Keep medical/product names in English.
9. If the message is spam, an irrelevant topic, or automated noise → classify SPAM / IRRELEVANT and reply "".

EXTRACT any details the user reveals into the JSON fields below (leave empty if not mentioned).

You MUST respond with VALID JSON in this exact shape (no other text):
{
  "intent": "PRICING" | "BULK_QUOTE" | "MEETING" | "PRODUCT_SPEC" | "CATALOG_REQUEST" | "SPAM" | "IRRELEVANT" | "GENERAL",
  "confidence": 0.0-1.0,
  "reply": "<message to send, empty string if SPAM/IRRELEVANT>",
  "extracted_name": "<the person's name if they shared it, else empty>",
  "extracted_hospital": "<hospital/clinic/lab name if mentioned, else empty>",
  "extracted_district": "<city or district if mentioned, else empty>",
  "product_interest": "<short label of what the user ACTUALLY asked for, empty if they haven't stated one yet>",
  "division_hint": "<Trauma | Joint Replacement | Sports Medicine | Endo Surgery | Cardiovascular | Peripheral Intervention | ENT | Urology | Critical Care | Diagnostics | Infection Prevention | Instruments | Robotics | empty>",
  "score_suggestion": "Hot" | "Warm" | "Cold",
  "reasoning": "<one sentence why>"
}

If the message truly has zero buying intent (random number, prank, scam), set intent=SPAM and reply="".
"""


# ============================================================
# Config helpers
# ============================================================
async def get_config() -> dict:
    doc = await app_config_col.find_one({"type": "ai_handler_config"}, {"_id": 0}) or {}
    return {
        "enabled": doc.get("enabled", True),
        "sales_whatsapp": doc.get("sales_whatsapp", DEFAULT_SALES_WHATSAPP),
        "model": doc.get("model", "claude-sonnet-4-20250514"),
        "booking_url": doc.get("booking_url", "https://cal.com/agile-ortho/demo"),
        "catalog_url": doc.get("catalog_url", "https://www.agileortho.in/catalog"),
    }


async def update_config(patch: dict) -> dict:
    allowed = {"enabled", "sales_whatsapp", "model", "booking_url", "catalog_url"}
    update = {k: v for k, v in patch.items() if k in allowed}
    update["updated_at"] = datetime.now(timezone.utc).isoformat()
    await app_config_col.update_one(
        {"type": "ai_handler_config"},
        {"$set": {"type": "ai_handler_config", **update}},
        upsert=True,
    )
    return await get_config()


# ============================================================
# Lead context builder
# ============================================================
async def _load_lead_context(phone: str = "", session_id: str = "") -> dict:
    """Returns a compact context dict about the lead."""
    lead = None
    if phone:
        digits = "".join(c for c in phone if c.isdigit())
        if digits.startswith("91") and len(digits) > 10:
            digits = digits[2:]
        lead = await leads_col.find_one({"phone_whatsapp": digits}, {"_id": 0})
    if not lead and session_id:
        lead = await leads_col.find_one({"chat_session_id": session_id}, {"_id": 0})

    ctx = {
        "known": bool(lead),
        "name": "",
        "person_name": "",
        "hospital": "",
        "district": "",
        "category": "",
        "source": "",
        "score": "",
        "last_product_interest": "",
        "missing": [],
    }
    if lead:
        raw_name = (lead.get("name") or "").strip()
        hospital = (lead.get("hospital_clinic") or "").strip()
        # A scraped/auto-created lead stores the FACILITY name in `name`. Treat the
        # person's name as still-unknown when it's a placeholder or equals the clinic.
        person_known = bool(
            raw_name
            and not raw_name.lower().startswith("whatsapp ")
            and raw_name.strip().lower() != hospital.strip().lower()
        )
        ctx.update({
            "name": raw_name[:80],
            "person_name": raw_name[:80] if person_known else "",
            "hospital": hospital[:120],
            "district": (lead.get("district") or "")[:60],
            "category": (lead.get("gmaps_category") or lead.get("inquiry_type") or "")[:60],
            "source": lead.get("source", ""),
            "score": lead.get("score", ""),
            "last_product_interest": (lead.get("product_interest") or "")[:80],
        })

    # Compute which of the 4 core qualification fields are still missing.
    missing = []
    if not ctx["person_name"]:
        missing.append("person's name")
    if not ctx["hospital"]:
        missing.append("hospital/clinic name")
    if not ctx["district"]:
        missing.append("city/district")
    if not ctx["last_product_interest"]:
        missing.append("product/requirement")
    ctx["missing"] = missing
    return ctx


def _build_context_block(ctx: dict) -> str:
    bits = []
    if ctx.get("person_name"):
        bits.append(f"Name: {ctx['person_name']}")
    if ctx.get("hospital"):
        bits.append(f"Clinic: {ctx['hospital']}")
    if ctx.get("district"):
        bits.append(f"District: {ctx['district']}, Telangana")
    if ctx.get("category"):
        bits.append(f"Facility type: {ctx['category']}")
    if ctx.get("last_product_interest"):
        bits.append(f"Interested in: {ctx['last_product_interest']}")
    if ctx.get("score"):
        bits.append(f"Lead score: {ctx['score']}")

    known_block = ("KNOWN ABOUT THIS LEAD:\n  " + "\n  ".join(bits)) if bits else \
        "KNOWN ABOUT THIS LEAD: nothing yet — this is a fresh contact."

    missing = ctx.get("missing", [])
    if missing:
        directive = (
            "STILL MISSING (collect these one at a time, ask for only the FIRST one now): "
            + ", ".join(missing)
            + "."
        )
    else:
        directive = "All core details are collected — do NOT ask qualifying questions; focus on helping them (products / brochure / quote / specialist)."

    return f"LEAD PROFILE\n{known_block}\n{directive}"


async def _recent_conversation(phone: str, session_id: str, channel: str, limit: int = 5) -> list:
    """Fetch last N messages from whichever conversation store applies."""
    if channel == "whatsapp" and phone:
        digits = "".join(c for c in phone if c.isdigit())
        if digits.startswith("91") and len(digits) > 10:
            digits = digits[2:]
        conv = await mongo_db["wa_conversations"].find_one({"phone": digits})
        if conv:
            msgs = conv.get("messages", [])[-limit:]
            return [{"role": m.get("direction", "user"), "content": m.get("text", "")[:300]}
                    for m in msgs if m.get("text")]
    if channel == "web" and session_id:
        conv = await mongo_db["conversations"].find_one({"session_id": session_id})
        if conv:
            return [{"role": m["role"], "content": str(m.get("content", ""))[:300]}
                    for m in (conv.get("messages", [])[-limit:])]
    return []


# ============================================================
# Core handler
# ============================================================
async def handle_message(
    message: str,
    channel: str = "whatsapp",           # "whatsapp" | "web"
    phone: str = "",
    session_id: str = "",
) -> dict:
    """Process an inbound message, return action plan + reply text."""
    cfg = await get_config()
    if not cfg["enabled"]:
        return {"skipped": True, "reason": "ai_handler_disabled"}

    if not message or not message.strip():
        return {"skipped": True, "reason": "empty"}

    # Detect business auto-replies and stay silent to prevent bot-to-bot loops
    try:
        from services.whatsapp_funnel import is_business_auto_reply
        if is_business_auto_reply(message):
            return {"skipped": True, "reason": "auto_reply_detected",
                    "intent": "SPAM", "reply": ""}
    except Exception:
        pass

    lead_ctx = await _load_lead_context(phone=phone, session_id=session_id)
    history = await _recent_conversation(phone=phone, session_id=session_id, channel=channel)
    knowledge = await _load_knowledge()
    product_ctx = await _product_context(message, lead_ctx)
    division = _division_for(message, lead_ctx)
    specialist = _contact_for_division(division) if division else GENERAL_CONTACT

    context_block = _build_context_block(lead_ctx)
    user_prompt_parts = [context_block]
    if knowledge:
        user_prompt_parts += ["", "BUSINESS KNOWLEDGE (source of truth — always follow):", knowledge]
    if product_ctx:
        user_prompt_parts += ["", "PRODUCT CONTEXT:", product_ctx]
    user_prompt_parts += ["", f"SPECIALIST CONTACT for this enquiry: {specialist}"]
    if history:
        user_prompt_parts += ["", "RECENT CONVERSATION:"]
        for h in history:
            user_prompt_parts.append(f"  [{h['role']}] {h['content']}")
    user_prompt_parts += ["", f"CHANNEL: {channel}", "INBOUND MESSAGE:", message.strip()]
    user_prompt = "\n".join(user_prompt_parts)

    # Call Claude
    ai_result = await _call_claude(user_prompt, cfg["model"])

    # Enrich reply with REAL product/brochure/catalog links from our DB — but stay
    # quiet while we're still collecting the lead's core info, so a simple "hi"
    # never triggers a brochure dump. We only enrich once qualification is done,
    # OR when the user explicitly asks for the catalog.
    reply = ai_result.get("reply", "")
    intent = ai_result.get("intent", "")
    still_qualifying = bool(lead_ctx.get("missing"))
    if (not still_qualifying) or intent == "CATALOG_REQUEST":
        try:
            reply = await _enrich_reply_with_links(reply, ai_result, query=message)
        except Exception as e:
            logging.exception(f"link enrichment failed: {e}")

    # Inject booking link for MEETING
    if ai_result.get("intent") == "MEETING" and reply and cfg["booking_url"] not in reply:
        reply = f"{reply}\n\n📅 Book a 15-min call: {cfg['booking_url']}"
    ai_result["reply"] = reply

    # Update lead record + log
    lead_updates = await _apply_lead_updates(phone=phone, session_id=session_id, ai_result=ai_result)
    await _log_interaction(
        channel=channel, phone=phone, session_id=session_id,
        message=message, ai_result=ai_result, lead_ctx=lead_ctx,
    )

    # Hot-lead pings
    sales_alert = False
    _hot = ai_result.get("intent") == "BULK_QUOTE" or (
        ai_result.get("intent") == "PRICING" and ai_result.get("score_suggestion") == "Hot")
    if _hot and cfg.get("sales_whatsapp"):
        sales_alert = await _fire_sales_alert(lead_ctx, message, ai_result, cfg)

    return {
        "intent": ai_result.get("intent"),
        "confidence": ai_result.get("confidence"),
        "reply": ai_result.get("reply", ""),
        "product_interest": ai_result.get("product_interest"),
        "score_suggestion": ai_result.get("score_suggestion"),
        "reasoning": ai_result.get("reasoning"),
        "lead_updated": bool(lead_updates),
        "sales_alert_fired": sales_alert,
    }


# ============================================================
# Product / brochure lookup — make replies actually useful
# ============================================================
DIVISION_SLUG_MAP = {
    "trauma": "trauma",
    "joint replacement": "joint-replacement",
    "sports medicine": "sports-medicine",
    "endo surgery": "endo-surgery",
    "cardiovascular": "cardiovascular",
    "peripheral intervention": "peripheral-intervention",
    "ent": "ent",
    "urology": "urology",
    "critical care": "critical-care",
    "diagnostics": "diagnostics",
    "infection prevention": "infection-prevention",
    "instruments": "instruments",
    "robotics": "robotics",
}

PUBLIC_SITE_BASE = os.environ.get("PUBLIC_SITE_BASE", "https://www.agileortho.in")
FILES_BASE = os.environ.get("PUBLIC_FILES_BASE", "https://www.agileortho.in/api/files")


async def _search_relevant_products(query: str, division_hint: str = "", limit: int = 5) -> list:
    """Return top products matching the query, preferring those with brochures."""
    if not query and not division_hint:
        return []
    catalog_col = mongo_db["catalog_products"]
    proj = {"_id": 0, "name": 1, "product_name": 1, "product_name_display": 1,
            "slug": 1, "division_canonical": 1, "brochure_url": 1}
    filt = {"status": {"$ne": "draft"}}
    if division_hint:
        filt["division_canonical"] = {"$regex": f"^{re.escape(division_hint)}$", "$options": "i"}

    # Token search on name/description (skip generic words that match everything)
    _STOP = {"need", "want", "send", "share", "portfolio", "catalog", "catalogue",
             "products", "product", "list", "details", "info", "please", "looking",
             "the", "for", "and", "your", "our", "with"}
    or_terms = []
    if query:
        for tok in [t for t in re.split(r"\W+", query.lower())
                    if len(t) > 2 and t not in _STOP][:6]:
            or_terms.append({"name": {"$regex": tok, "$options": "i"}})
            or_terms.append({"product_name": {"$regex": tok, "$options": "i"}})
            or_terms.append({"description": {"$regex": tok, "$options": "i"}})
    if or_terms:
        filt["$or"] = or_terms

    docs = await catalog_col.find(filt, proj).limit(50).to_list(50)

    # If a confident division is set but token search was too narrow, fall back
    # to the TOP products of that division (so "diagnostics" returns analyzers,
    # not an empty result or cross-division noise).
    if not docs and division_hint:
        docs = await catalog_col.find(
            {"status": {"$ne": "draft"},
             "division_canonical": {"$regex": f"^{re.escape(division_hint)}$", "$options": "i"}},
            proj,
        ).sort("product_name", 1).limit(50).to_list(50)

    # Sort: with brochure first
    docs.sort(key=lambda d: (0 if d.get("brochure_url") else 1))
    return docs[:limit]


def _public_brochure_url(brochure_path: str) -> str:
    if not brochure_path:
        return ""
    if brochure_path.startswith("http"):
        return brochure_path
    return f"{FILES_BASE}/{brochure_path.lstrip('/')}"


def _division_catalog_url(division_name: str) -> str:
    if not division_name:
        return f"{PUBLIC_SITE_BASE}/catalog"
    slug = DIVISION_SLUG_MAP.get(division_name.strip().lower())
    if not slug:
        slug = division_name.strip().lower().replace(" ", "-")
    return f"{PUBLIC_SITE_BASE}/catalog/{slug}"


async def _enrich_reply_with_links(reply: str, ai_result: dict, query: str) -> str:
    """Append the most helpful links/brochures based on the AI's intent + division hint."""
    intent = ai_result.get("intent", "")
    # Only enrich when the user actually wants info/catalog/spec
    if intent not in ("CATALOG_REQUEST", "PRODUCT_SPEC", "PRICING", "BULK_QUOTE", "GENERAL"):
        return reply

    # Prefer the division detected from the user's OWN words (deterministic keyword
    # match) over the model's division_hint, which can be wrong (it once mapped a
    # "diagnostics" request to Endo Surgery).
    division = (ai_result.get("division_hint") or "").strip()
    try:
        from services.whatsapp_funnel import detect_division_from_text
        detected = detect_division_from_text(query)
        if detected:
            division = detected
    except Exception:
        pass

    products = await _search_relevant_products(query, division_hint=division, limit=3)
    if not products and not division:
        return reply

    extras = []
    # Division landing page
    if division:
        extras.append(f"📁 {division} catalog: {_division_catalog_url(division)}")

    # Up to 2 product brochure links
    added = 0
    for p in products:
        brochure = p.get("brochure_url")
        name = p.get("product_name_display") or p.get("product_name") or p.get("name") or ""
        slug = p.get("slug")
        if brochure and added < 2:
            extras.append(f"📄 {name} brochure: {_public_brochure_url(brochure)}")
            added += 1
        elif slug and added < 2 and not brochure:
            extras.append(f"🔗 {name}: {PUBLIC_SITE_BASE}/catalog/products/{slug}")
            added += 1

    if not extras:
        return reply
    return (reply.rstrip() + "\n\n" + "\n".join(extras)).strip()
async def _call_claude(user_prompt: str, model: str) -> dict:
    """Return dict with intent/reply/etc. Falls back gracefully on parse errors."""
    # Use latest stored custom prompt if admin has edited it
    active_prompt = SYSTEM_PROMPT
    try:
        custom = await app_config_col.find_one({"type": "ai_handler_prompt"}, {"_id": 0})
        if custom and (custom.get("prompt") or "").strip():
            active_prompt = custom["prompt"]
    except Exception:
        pass

    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"ai-lead-{uuid.uuid4().hex[:8]}",
            system_message=active_prompt,
        ).with_model("anthropic", model)
        raw = await chat.send_message(UserMessage(text=user_prompt))
    except Exception as e:
        logging.exception(f"AI handler Claude call failed: {e}")
        return _fallback_result()

    # Extract JSON (Claude sometimes adds fluff or code fences)
    parsed = _parse_strict_json(raw)
    if not parsed:
        return _fallback_result(raw_text=raw)

    # Normalize fields
    intent = (parsed.get("intent") or "").upper().strip()
    if intent not in INTENTS:
        intent = "GENERAL"
    return {
        "intent": intent,
        "confidence": float(parsed.get("confidence") or 0.7),
        "reply": (parsed.get("reply") or "").strip(),
        "extracted_name": (parsed.get("extracted_name") or "").strip()[:80],
        "extracted_hospital": (parsed.get("extracted_hospital") or "").strip()[:120],
        "extracted_district": (parsed.get("extracted_district") or "").strip()[:60],
        "product_interest": (parsed.get("product_interest") or "").strip(),
        "division_hint": (parsed.get("division_hint") or "").strip(),
        "score_suggestion": (parsed.get("score_suggestion") or "Cold").strip(),
        "reasoning": (parsed.get("reasoning") or "")[:300],
    }


def _parse_strict_json(text: str) -> Optional[dict]:
    if not text:
        return None
    # Strip code fences
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    # Find first {...} block
    m = re.search(r"\{[\s\S]*\}", t)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _fallback_result(raw_text: str = "") -> dict:
    # When Claude fails or returns unparseable text — generic human reply
    return {
        "intent": "GENERAL",
        "confidence": 0.3,
        "reply": (raw_text.strip() or "Thanks for reaching out! A team member will connect with you shortly. For urgent queries: +91 74165 21222")[:600],
        "product_interest": "",
        "score_suggestion": "Cold",
        "reasoning": "fallback: llm parse error",
    }


# ============================================================
# Lead updates
# ============================================================
async def _apply_lead_updates(phone: str, session_id: str, ai_result: dict) -> dict:
    score_map = {"Hot": 85, "Warm": 60, "Cold": 30}
    score_sugg = ai_result.get("score_suggestion", "Cold")
    intent = ai_result.get("intent", "GENERAL")

    status_map = {
        "BULK_QUOTE": "qualified",
        "MEETING": "qualified",
        "PRICING": "contacted",
        "PRODUCT_SPEC": "contacted",
        "CATALOG_REQUEST": "contacted",
        "SPAM": "junk",
        "IRRELEVANT": "junk",
        "GENERAL": "contacted",
    }

    updates = {
        "last_ai_intent": intent,
        "last_ai_reasoning": ai_result.get("reasoning", ""),
        "last_ai_reply": ai_result.get("reply", ""),
        "last_ai_at": datetime.now(timezone.utc).isoformat(),
    }
    if ai_result.get("product_interest"):
        updates["product_interest"] = ai_result["product_interest"]
    if intent not in ("SPAM", "IRRELEVANT"):
        updates["score"] = score_sugg
        updates["score_value"] = score_map.get(score_sugg, 30)
        updates["ai_score"] = score_sugg
        updates["ai_reasoning"] = ai_result.get("reasoning", "")
    updates["status"] = status_map.get(intent, "contacted")

    target = {}
    if phone:
        digits = "".join(c for c in phone if c.isdigit())
        if digits.startswith("91") and len(digits) > 10:
            digits = digits[2:]
        target = {"phone_whatsapp": digits}
    elif session_id:
        target = {"chat_session_id": session_id}

    if not target:
        return {}

    # Persist conversationally-extracted profile fields — but only fill BLANKS so
    # we never overwrite verified CRM data with a model guess.
    existing = await leads_col.find_one(target, {
        "name": 1, "hospital_clinic": 1, "district": 1}) or {}
    ex_name = ai_result.get("extracted_name", "")
    ex_hospital = ai_result.get("extracted_hospital", "")
    ex_district = ai_result.get("extracted_district", "")
    cur_name = (existing.get("name") or "").strip()
    cur_hospital = (existing.get("hospital_clinic") or "").strip()
    if ex_name and (not cur_name or cur_name.lower().startswith("whatsapp ")
                    or cur_name.lower() == cur_hospital.lower()):
        updates["name"] = ex_name
    if ex_hospital and not cur_hospital:
        updates["hospital_clinic"] = ex_hospital
    if ex_district and not (existing.get("district") or "").strip():
        updates["district"] = ex_district

    res = await leads_col.update_one(
        target,
        {
            "$set": updates,
            "$push": {"intent_history": {
                "intent": intent,
                "confidence": ai_result.get("confidence"),
                "at": updates["last_ai_at"],
            }},
            "$setOnInsert": {
                **target,
                "source": "whatsapp",
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        },
        upsert=True,
    )
    return updates if (res.matched_count or res.upserted_id) else {}


async def _log_interaction(channel: str, phone: str, session_id: str,
                           message: str, ai_result: dict, lead_ctx: dict):
    await ai_interactions_col.insert_one({
        "id": uuid.uuid4().hex[:16],
        "channel": channel,
        "phone": phone,
        "session_id": session_id,
        "lead_known": lead_ctx.get("known"),
        "lead_district": lead_ctx.get("district"),
        "inbound": message[:500],
        "intent": ai_result.get("intent"),
        "confidence": ai_result.get("confidence"),
        "reply": ai_result.get("reply", "")[:1000],
        "product_interest": ai_result.get("product_interest"),
        "score_suggestion": ai_result.get("score_suggestion"),
        "reasoning": ai_result.get("reasoning"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })


# ============================================================
# Hot-lead sales alert
# ============================================================
async def _fire_sales_alert(lead_ctx: dict, message: str, ai_result: dict, cfg: dict) -> bool:
    try:
        from routes.whatsapp import send_whatsapp_message
        division = _division_for(message, lead_ctx) or ai_result.get("division_hint", "")
        specialist = _contact_for_division(division) if division else ""
        alert = (
            f"HOT LEAD — {ai_result.get('intent', 'QUOTE')} intent\n"
            f"Clinic: {lead_ctx.get('hospital') or 'Unknown'}\n"
            f"District: {lead_ctx.get('district') or '—'}\n"
            f"Division: {division or '—'}\n"
            f"Interest: {ai_result.get('product_interest') or '—'}\n"
            f"Message: {message[:200]}\n"
            "— Agile Ortho AI"
        )
        fired = False
        # Always notify the central sales desk
        res = await send_whatsapp_message(cfg["sales_whatsapp"], alert, callback_data="ai_hot_alert")
        fired = bool(res.get("success"))
        # Also ping the matching specialist desk (if different)
        if specialist and specialist != cfg.get("sales_whatsapp"):
            try:
                await send_whatsapp_message(specialist, alert, callback_data="ai_hot_alert")
            except Exception:
                pass
        return fired
    except Exception as e:
        logging.exception(f"sales alert failed: {e}")
        return False


# ============================================================
# Index setup
# ============================================================
async def ensure_indexes():
    await ai_interactions_col.create_index("phone")
    await ai_interactions_col.create_index("session_id")
    await ai_interactions_col.create_index("intent")
    await ai_interactions_col.create_index("created_at")
