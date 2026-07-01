"""
MCP Bridge API — secure, API-key-gated endpoints an external agent (via an MCP
server) uses to read the catalog and SUGGEST division corrections.

Design decisions (confirmed with the product owner):
  • Read + suggest only. The agent NEVER writes to the live catalog directly.
  • Reclassification suggestions land in a review queue (reclass_suggestions) that
    the admin approves/rejects from the Products hub. Approval applies the change.
  • Auth is a static service API key (MCP_API_KEY) sent as `X-API-Key` — separate
    from the admin JWT, so the agent has no admin powers.
"""
import os
import re
import hmac
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Depends, Query, Header, Request

from db import catalog_products_col, promotion_log_col, db
from helpers import admin_required

router = APIRouter()

reclass_col = db["reclass_suggestions"]
MCP_API_KEY = os.environ.get("MCP_API_KEY", "")

# Canonical divisions we recognise (used to validate suggestions)
KNOWN_DIVISIONS = [
    "Trauma", "Joint Replacement", "Sports Medicine", "Endo Surgery",
    "Cardiovascular", "Peripheral Intervention", "ENT", "Urology",
    "Critical Care", "Diagnostics", "Infection Prevention", "Instruments", "Robotics",
]


async def mcp_auth(x_api_key: str = Header(default="")):
    """Validate the MCP service key (constant-time)."""
    if not MCP_API_KEY:
        raise HTTPException(503, "MCP bridge not configured")
    if not x_api_key or not hmac.compare_digest(x_api_key, MCP_API_KEY):
        raise HTTPException(401, "invalid or missing X-API-Key")
    return True


def _sku_out(d: dict) -> dict:
    return {
        "sku_code": d.get("sku_code", ""),
        "slug": d.get("slug", ""),
        "product_name": d.get("product_name_display") or d.get("product_name", ""),
        "product_family": d.get("product_family_display") or d.get("product_family", ""),
        "division": d.get("division_canonical", ""),
        "category": d.get("category", ""),
        "material": d.get("material_canonical", ""),
        "brand": d.get("brand", ""),
        "parent_brand": d.get("parent_brand", ""),
        "status": d.get("status", ""),
        "semantic_confidence": d.get("semantic_confidence"),
        "review_required": d.get("review_required", False),
    }


# ============================================================
# READ endpoints (MCP agent, API-key auth)
# ============================================================
@router.get("/api/mcp/divisions")
async def mcp_divisions(_=Depends(mcp_auth)):
    pipe = [
        {"$match": {"status": {"$ne": "draft"}}},
        {"$group": {"_id": "$division_canonical", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    rows = await catalog_products_col.aggregate(pipe).to_list(50)
    return {
        "divisions": [{"division": r["_id"] or "(none)", "sku_count": r["count"]} for r in rows],
        "known_divisions": KNOWN_DIVISIONS,
    }


@router.get("/api/mcp/skus")
async def mcp_search_skus(
    _=Depends(mcp_auth),
    q: str = "",
    division: str = "",
    status: str = "",
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    filt = {}
    if status:
        filt["status"] = status
    else:
        filt["status"] = {"$ne": "draft"}
    if division:
        filt["division_canonical"] = {"$regex": f"^{re.escape(division)}$", "$options": "i"}
    if q:
        rx = {"$regex": re.escape(q), "$options": "i"}
        filt["$or"] = [
            {"product_name_display": rx}, {"product_name": rx},
            {"sku_code": rx}, {"product_family": rx}, {"category": rx},
        ]
    total = await catalog_products_col.count_documents(filt)
    docs = await catalog_products_col.find(filt).sort("product_name_display", 1)\
        .skip(offset).limit(limit).to_list(limit)
    return {"total": total, "count": len(docs), "offset": offset,
            "skus": [_sku_out(d) for d in docs]}


@router.get("/api/mcp/skus/{identifier}")
async def mcp_get_sku(identifier: str, _=Depends(mcp_auth)):
    doc = await catalog_products_col.find_one(
        {"$or": [{"sku_code": identifier}, {"slug": identifier}]})
    if not doc:
        raise HTTPException(404, "SKU not found by sku_code or slug")
    out = _sku_out(doc)
    out["description"] = (doc.get("description_live") or "")[:600]
    out["technical_specifications"] = doc.get("technical_specifications", {})
    out["sizes"] = doc.get("size_variables", [])
    out["catalog_url"] = f"https://www.agileortho.in/catalog/products/{doc.get('slug','')}"
    return out


@router.get("/api/mcp/review-needed")
async def mcp_review_needed(
    _=Depends(mcp_auth),
    limit: int = Query(50, ge=1, le=200),
    max_confidence: float = Query(0.75, ge=0, le=1),
):
    """SKUs likely mis-classified: review_required OR low semantic confidence."""
    filt = {
        "status": {"$ne": "draft"},
        "$or": [
            {"review_required": True},
            {"semantic_review_required": True},
            {"semantic_confidence": {"$lte": max_confidence}},
            {"division_canonical": {"$in": [None, ""]}},
        ],
    }
    total = await catalog_products_col.count_documents(filt)
    docs = await catalog_products_col.find(filt)\
        .sort("semantic_confidence", 1).limit(limit).to_list(limit)
    return {"total": total, "count": len(docs), "skus": [_sku_out(d) for d in docs]}


@router.post("/api/mcp/suggest-reclassification")
async def mcp_suggest_reclassification(request: Request, _=Depends(mcp_auth)):
    """Agent proposes a division (and optional category) correction.
    Lands in the admin review queue — NOT applied live."""
    body = await request.json()
    identifier = (body.get("sku_code") or body.get("slug") or "").strip()
    suggested_division = (body.get("suggested_division") or "").strip()
    reason = (body.get("reason") or "").strip()[:1000]
    suggested_category = (body.get("suggested_category") or "").strip()

    if not identifier:
        raise HTTPException(400, "sku_code or slug required")
    if not suggested_division:
        raise HTTPException(400, "suggested_division required")

    doc = await catalog_products_col.find_one(
        {"$or": [{"sku_code": identifier}, {"slug": identifier}]})
    if not doc:
        raise HTTPException(404, "SKU not found")

    # Soft-validate division against known list (case-insensitive match → canonical)
    canonical = next((d for d in KNOWN_DIVISIONS
                      if d.lower() == suggested_division.lower()), suggested_division)

    if canonical.lower() == (doc.get("division_canonical") or "").lower() and not suggested_category:
        raise HTTPException(400, "suggested_division equals current division — nothing to change")

    sug = {
        "id": uuid.uuid4().hex,
        "sku_code": doc.get("sku_code", ""),
        "slug": doc.get("slug", ""),
        "product_name": doc.get("product_name_display") or doc.get("product_name", ""),
        "current_division": doc.get("division_canonical", ""),
        "suggested_division": canonical,
        "current_category": doc.get("category", ""),
        "suggested_category": suggested_category,
        "reason": reason,
        "source": "mcp_agent",
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reviewed_at": None,
    }
    await reclass_col.insert_one(dict(sug))
    return {"status": "queued_for_review", "suggestion_id": sug["id"],
            "current_division": sug["current_division"],
            "suggested_division": sug["suggested_division"]}


# ============================================================
# ADMIN endpoints — review the suggestion queue (JWT auth)
# ============================================================
@router.get("/api/admin/reclass-suggestions")
async def admin_list_reclass(status: str = "pending", _=Depends(admin_required)):
    filt = {} if status == "all" else {"status": status}
    docs = await reclass_col.find(filt, {"_id": 0}).sort("created_at", -1).limit(300).to_list(300)
    counts = {}
    for s in ["pending", "approved", "rejected"]:
        counts[s] = await reclass_col.count_documents({"status": s})
    return {"suggestions": docs, "counts": counts}


@router.post("/api/admin/reclass-suggestions/{sug_id}/approve")
async def admin_approve_reclass(sug_id: str, _=Depends(admin_required)):
    sug = await reclass_col.find_one({"id": sug_id})
    if not sug:
        raise HTTPException(404, "suggestion not found")
    if sug.get("status") != "pending":
        raise HTTPException(400, f"already {sug.get('status')}")

    product = await catalog_products_col.find_one(
        {"$or": [{"sku_code": sug["sku_code"]}, {"slug": sug["slug"]}]})
    if not product:
        raise HTTPException(404, "linked SKU no longer exists")

    update = {
        "division_canonical": sug["suggested_division"],
        "division_reclassified_at": datetime.now(timezone.utc).isoformat(),
        "review_required": False,
    }
    if sug.get("suggested_category"):
        update["category"] = sug["suggested_category"]

    await catalog_products_col.update_one({"_id": product["_id"]}, {"$set": update})
    await promotion_log_col.insert_one({
        "product_id": str(product["_id"]),
        "slug": product.get("slug", ""),
        "action": "mcp_reclassify_approve",
        "reviewer": "admin",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "old_values": {"division_canonical": sug["current_division"], "category": sug["current_category"]},
        "new_values": {"division_canonical": sug["suggested_division"], "category": sug.get("suggested_category")},
        "suggestion_id": sug_id,
    })
    await reclass_col.update_one({"id": sug_id}, {"$set": {
        "status": "approved", "reviewed_at": datetime.now(timezone.utc).isoformat()}})
    return {"status": "approved", "sku": product.get("slug"),
            "new_division": sug["suggested_division"]}


@router.post("/api/admin/reclass-suggestions/{sug_id}/reject")
async def admin_reject_reclass(sug_id: str, _=Depends(admin_required)):
    res = await reclass_col.update_one(
        {"id": sug_id, "status": "pending"},
        {"$set": {"status": "rejected", "reviewed_at": datetime.now(timezone.utc).isoformat()}})
    if not res.matched_count:
        raise HTTPException(404, "pending suggestion not found")
    return {"status": "rejected"}
