"""
SEO Insights — uses GSC API data to surface actionable growth signals.

Buckets:
  - Near Page 1: queries at position 5–20 (boost candidates)
  - Quick Wins: high impressions + low CTR (rewrite title/description)
  - Top Winners: position 1–4 with healthy clicks
  - Top Pages: pages with most impressions

Suggests new programmatic landing pages for under-served queries.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
import re

from helpers import admin_required
from services import gsc as gsc_svc

router = APIRouter()


def _slugify(text: str) -> str:
    """URL-safe lower-case kebab slug for buy-page suggestions."""
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:80]


def _normalize_query(q: str) -> str:
    """Strip quotes/whitespace, normalise spacing for grouping."""
    q = (q or "").strip().strip('"').strip("'").lower()
    return re.sub(r"\s+", " ", q)


def _aggregate_queries(rows: list) -> list:
    """Merge duplicate query rows (same query, multiple landing pages or countries)."""
    bucket = {}
    for r in rows:
        q = _normalize_query(r.get("query", ""))
        if not q:
            continue
        b = bucket.setdefault(q, {
            "query": q,
            "clicks": 0,
            "impressions": 0,
            "positions": [],
            "pages": set(),
            "countries": set(),
        })
        b["clicks"] += int(r.get("clicks", 0))
        b["impressions"] += int(r.get("impressions", 0))
        if r.get("position"):
            b["positions"].append(float(r.get("position")))
        if r.get("landing_page"):
            b["pages"].add(r["landing_page"])
        if r.get("country"):
            b["countries"].add(r["country"])

    out = []
    for q in bucket.values():
        if not q["impressions"]:
            continue
        avg_pos = sum(q["positions"]) / len(q["positions"]) if q["positions"] else 0
        out.append({
            "query": q["query"],
            "clicks": q["clicks"],
            "impressions": q["impressions"],
            "ctr": round(q["clicks"] / q["impressions"], 4) if q["impressions"] else 0,
            "position": round(avg_pos, 1) if avg_pos else 0,
            "pages": list(q["pages"])[:3],
            "countries": list(q["countries"])[:3],
        })
    return out


@router.get("/api/admin/seo/insights")
async def seo_insights(
    site_url: str = "sc-domain:agileortho.in",
    days: int = 28,
    _=Depends(admin_required),
):
    """
    Bucketed GSC insights for SEO action.

    Returns:
      summary: totals + averages
      near_page_one: queries at position 5–20, sorted by impressions desc
      quick_wins:    high impressions + below-average CTR
      top_winners:   position 1–4 with clicks
      top_pages:     pages by impressions
      branded_share: % of impressions from brand-name queries
    """
    try:
        resp = await gsc_svc.query_search_analytics(
            site_url=site_url,
            days=days,
            dimensions=["query", "country", "page"],
            row_limit=5000,
        )
    except Exception as e:
        raise HTTPException(400, f"GSC fetch failed: {str(e)[:200]}")

    raw_rows = []
    for r in resp.get("rows", []):
        keys = r.get("keys") or []
        if not keys:
            continue
        raw_rows.append({
            "query": keys[0],
            "country": keys[1] if len(keys) > 1 else "",
            "landing_page": keys[2] if len(keys) > 2 else "",
            "clicks": int(r.get("clicks", 0)),
            "impressions": int(r.get("impressions", 0)),
            "position": float(r.get("position", 99)),
        })

    queries = _aggregate_queries(raw_rows)

    # --- Summary KPIs ---
    total_clicks = sum(q["clicks"] for q in queries)
    total_impr = sum(q["impressions"] for q in queries)
    avg_ctr = (total_clicks / total_impr) if total_impr else 0
    avg_position = (sum(q["position"] * q["impressions"] for q in queries) / total_impr
                    ) if total_impr else 0

    # --- Branded share (queries containing brand name) ---
    brand_terms = ["agile", "agileortho", "agile ortho", "agile healthcare", "agile orthopedics"]
    brand_queries = [q for q in queries
                     if any(t in q["query"] for t in brand_terms)]
    brand_impr = sum(q["impressions"] for q in brand_queries)
    branded_share = round(100 * brand_impr / total_impr, 1) if total_impr else 0

    # --- Buckets ---
    # Near Page 1: position 5–20, impressions >=5
    near_page_one = sorted(
        [q for q in queries if 5 <= q["position"] <= 20 and q["impressions"] >= 5],
        key=lambda q: q["impressions"],
        reverse=True,
    )[:50]

    # Quick wins: impressions >=20 and CTR below half of overall avg, position<=15
    threshold_ctr = max(0.02, avg_ctr * 0.5)
    quick_wins = sorted(
        [q for q in queries
         if q["impressions"] >= 20 and q["ctr"] < threshold_ctr and q["position"] <= 15],
        key=lambda q: q["impressions"],
        reverse=True,
    )[:30]

    # Top winners: position 1–4, clicks >=1
    top_winners = sorted(
        [q for q in queries if q["position"] < 5 and q["clicks"] >= 1],
        key=lambda q: q["clicks"],
        reverse=True,
    )[:30]

    # --- Pages aggregate ---
    page_bucket = {}
    for r in raw_rows:
        p = r.get("landing_page") or ""
        if not p:
            continue
        b = page_bucket.setdefault(p, {"page": p, "clicks": 0, "impressions": 0,
                                       "positions": []})
        b["clicks"] += r["clicks"]
        b["impressions"] += r["impressions"]
        b["positions"].append(r["position"])

    top_pages = []
    for p in page_bucket.values():
        if not p["impressions"]:
            continue
        top_pages.append({
            "page": p["page"],
            "clicks": p["clicks"],
            "impressions": p["impressions"],
            "ctr": round(p["clicks"] / p["impressions"], 4) if p["impressions"] else 0,
            "position": round(sum(p["positions"]) / len(p["positions"]), 1)
                        if p["positions"] else 0,
        })
    top_pages = sorted(top_pages, key=lambda x: x["impressions"], reverse=True)[:30]

    return {
        "site_url": site_url,
        "days": days,
        "summary": {
            "total_clicks": total_clicks,
            "total_impressions": total_impr,
            "avg_ctr": round(avg_ctr, 4),
            "avg_position": round(avg_position, 1),
            "queries_count": len(queries),
            "branded_share_pct": branded_share,
        },
        "near_page_one": near_page_one,
        "quick_wins": quick_wins,
        "top_winners": top_winners,
        "top_pages": top_pages,
    }


@router.post("/api/admin/seo/buy-page-suggestion")
async def buy_page_suggestion(payload: dict, _=Depends(admin_required)):
    """
    Given a GSC query, generate a ready-to-paste BUY_PAGES config row.

    Body: { "query": "knee replacement hyderabad" }
    """
    raw_query = (payload or {}).get("query", "").strip()
    if not raw_query:
        raise HTTPException(400, "query required")

    q = _normalize_query(raw_query)

    # Detect intent flavour: city, family, division, procedure
    city_match = None
    for city in ["hyderabad", "telangana", "warangal", "karimnagar", "nizamabad",
                 "secunderabad", "khammam", "mahabubnagar", "india"]:
        if city in q:
            city_match = city.capitalize()
            break

    division_hint = None
    for div in ["trauma", "joint replacement", "spine", "cardiovascular",
                "diagnostics", "endo surgery", "infection prevention",
                "sports medicine", "ent", "urology", "critical care"]:
        if div in q:
            division_hint = div.title().replace("Ent", "ENT")
            break

    # Title polish: capitalise first letter of each word
    pretty = " ".join(w.capitalize() for w in q.split())

    slug = _slugify(q) or "new-buy-page"
    if not city_match:
        city_match = "Hyderabad"

    h1 = f"Buy {pretty}"
    meta_title = (f"{pretty} — Meril Distributor in {city_match}")[:60]
    description = (
        f"Buy {pretty} from the authorized Meril Life Sciences distributor in "
        f"{city_match}. CDSCO-approved, in-stock, fast hospital delivery — "
        f"WhatsApp +91 74165 21222 for quotes."
    )[:160]

    keywords = [q, f"{q} {city_match.lower()}", f"buy {q}", f"Meril {q}"]
    if division_hint:
        keywords.append(f"{division_hint} distributor {city_match.lower()}")
    keywords = list(dict.fromkeys(keywords))[:6]

    filters: dict = {"search": q}
    if division_hint:
        filters["division"] = division_hint

    intro = (
        f"Authorized Meril Life Sciences distributor of {pretty.lower()} for "
        f"hospitals in {city_match}. CDSCO-approved, ISO 13485 certified — full "
        f"size range typically in stock at our Hyderabad warehouse with same-day "
        f"surgical-case dispatch."
    )

    config = {
        "slug": slug,
        "h1": h1,
        "metaTitle": meta_title,
        "description": description,
        "keywords": keywords,
        "intro": intro,
        "filters": filters,
        "city": city_match,
        "areaServed": f"{city_match}, Telangana, India" if city_match != "India" else "India",
        "faqs": [
            {"q": f"Where can I buy {pretty.lower()} in {city_match}?",
             "a": f"Agile Healthcare is the authorized Meril Life Sciences distributor "
                  f"for {city_match}. Same-day dispatch from our Hyderabad warehouse. "
                  f"WhatsApp +91 74165 21222 for quotes."},
            {"q": f"Is {pretty.lower()} CDSCO approved?",
             "a": "Yes — all Meril Life Sciences medical devices supplied are "
                  "CDSCO-registered and manufactured at ISO 13485-certified facilities."},
            {"q": "Do you offer bulk B2B pricing?",
             "a": "Yes — hospitals and surgical centres receive tiered B2B pricing. "
                  "Send a list with quantity and GST for an exact quote within one "
                  "working day."},
            {"q": "How fast is delivery?",
             "a": "Same-day or 24h to Hyderabad and surrounding districts; 24–48h to "
                  "the rest of Telangana; 2–5 days for the rest of India."},
        ],
    }

    return {
        "query": raw_query,
        "config_snippet": config,
        "instructions": "Paste this object into the BUY_PAGES array in /next-app/lib/buyPages.js, then redeploy.",
    }
