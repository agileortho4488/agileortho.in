"""
Auto-publish high-confidence catalog enrichments.

Scans `catalog_products_col` for items with `review_required=True` that meet a
configurable confidence threshold and flips `review_required=False`, making
them live on the public catalog.

Defaults (kept conservative):
  - semantic_confidence >= 0.90
  - mapping_confidence ∈ {"high", "medium"}

Every auto-publish is logged to `auto_publish_log_col` with the snapshot of
fields used in the decision, so it's fully auditable and reversible.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

from db import catalog_products_col, db

auto_publish_log_col = db["auto_publish_log"]
app_config_col = db["app_config"]

CONFIG_DOC_ID = "auto_publish_config"

DEFAULT_CONFIG = {
    "_id": CONFIG_DOC_ID,
    "enabled": True,
    "min_semantic_confidence": 0.90,
    "allowed_mapping_confidence": ["high", "medium"],
    "min_match_score": 0.0,
    "interval_hours": 6,
}


async def ensure_indexes():
    await auto_publish_log_col.create_index([("ran_at", -1)])
    await auto_publish_log_col.create_index([("slug", 1), ("ran_at", -1)])


async def get_config() -> dict:
    cfg = await app_config_col.find_one({"_id": CONFIG_DOC_ID})
    if not cfg:
        await app_config_col.insert_one(DEFAULT_CONFIG.copy())
        return DEFAULT_CONFIG.copy()
    # Backfill any missing keys from defaults so config evolves safely.
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, v)
    return cfg


async def update_config(updates: dict) -> dict:
    allowed_keys = {
        "enabled", "min_semantic_confidence", "allowed_mapping_confidence",
        "min_match_score", "interval_hours",
    }
    clean = {k: v for k, v in updates.items() if k in allowed_keys}
    if not clean:
        return await get_config()
    await app_config_col.update_one(
        {"_id": CONFIG_DOC_ID},
        {"$set": clean},
        upsert=True,
    )
    return await get_config()


def _build_filter(cfg: dict) -> dict:
    """Mongo filter for products that qualify for auto-publish."""
    return {
        "review_required": True,
        "semantic_confidence": {"$gte": float(cfg["min_semantic_confidence"])},
        "mapping_confidence": {"$in": cfg["allowed_mapping_confidence"]},
        "match_score": {"$gte": float(cfg.get("min_match_score", 0.0) or 0.0)},
    }


async def preview_candidates(limit: int = 50) -> dict:
    cfg = await get_config()
    flt = _build_filter(cfg)
    total = await catalog_products_col.count_documents(flt)
    sample = []
    async for d in catalog_products_col.find(
        flt,
        {"_id": 0, "slug": 1, "product_name": 1, "product_name_display": 1,
         "division_canonical": 1, "semantic_confidence": 1,
         "mapping_confidence": 1, "match_score": 1, "brand": 1},
    ).limit(limit):
        sample.append(d)
    return {
        "config": cfg,
        "total_eligible": total,
        "still_in_review": await catalog_products_col.count_documents(
            {"review_required": True}
        ),
        "sample": sample,
    }


async def run(dry_run: bool = False, triggered_by: str = "scheduler") -> dict:
    """Execute auto-publish pass. Returns summary."""
    cfg = await get_config()
    if not cfg.get("enabled", True) and not dry_run:
        return {"ok": False, "reason": "auto_publish_disabled"}

    flt = _build_filter(cfg)
    now_iso = datetime.now(timezone.utc).isoformat()
    candidates = []
    async for d in catalog_products_col.find(flt, {"_id": 0}):
        candidates.append(d)

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "candidates_count": len(candidates),
            "would_publish": [
                {"slug": c.get("slug"),
                 "product_name": c.get("product_name"),
                 "semantic_confidence": c.get("semantic_confidence"),
                 "mapping_confidence": c.get("mapping_confidence")}
                for c in candidates[:25]
            ],
        }

    published_slugs = []
    failed = []
    for c in candidates:
        slug = c.get("slug")
        if not slug:
            continue
        try:
            res = await catalog_products_col.update_one(
                {"slug": slug, "review_required": True},
                {"$set": {
                    "review_required": False,
                    "auto_published_at": now_iso,
                    "auto_published_reason": (
                        f"sem={c.get('semantic_confidence')} "
                        f"map={c.get('mapping_confidence')} "
                        f"match={c.get('match_score')}"
                    ),
                }},
            )
            if res.modified_count:
                published_slugs.append(slug)
                # audit log
                await auto_publish_log_col.insert_one({
                    "slug": slug,
                    "product_name": c.get("product_name"),
                    "division_canonical": c.get("division_canonical"),
                    "semantic_confidence": c.get("semantic_confidence"),
                    "mapping_confidence": c.get("mapping_confidence"),
                    "match_score": c.get("match_score"),
                    "ran_at": now_iso,
                    "triggered_by": triggered_by,
                })
        except Exception as e:
            failed.append({"slug": slug, "error": str(e)[:200]})

    return {
        "ok": True,
        "triggered_by": triggered_by,
        "ran_at": now_iso,
        "candidates_count": len(candidates),
        "published_count": len(published_slugs),
        "failed_count": len(failed),
        "published_sample": published_slugs[:20],
        "failed_sample": failed[:5],
        "still_in_review": await catalog_products_col.count_documents(
            {"review_required": True}
        ),
    }


_running = False


def start_scheduler():
    """Boot the periodic background loop. Idempotent."""
    global _running
    if _running:
        return
    _running = True

    async def _loop():
        while True:
            try:
                cfg = await get_config()
                interval = max(1, int(cfg.get("interval_hours", 6)))
                if cfg.get("enabled", True):
                    summary = await run(triggered_by="scheduler")
                    if summary.get("published_count"):
                        print(f"[AUTO_PUBLISH] published {summary['published_count']} "
                              f"(still in review: {summary.get('still_in_review')})")
            except Exception as e:
                print(f"[AUTO_PUBLISH] scheduler error: {e}")
            await asyncio.sleep(interval * 3600)

    asyncio.create_task(_loop())


async def recent_log(limit: int = 50) -> list:
    items = []
    cursor = auto_publish_log_col.find({}, {"_id": 0}).sort("ran_at", -1).limit(limit)
    async for d in cursor:
        items.append(d)
    return items
