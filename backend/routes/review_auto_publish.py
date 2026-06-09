"""Admin endpoints for the auto-publish reviewer service."""
from fastapi import APIRouter, Depends, HTTPException
from helpers import admin_required
from services import auto_publish_reviewer as svc

router = APIRouter()


@router.get("/api/admin/review/auto-publish-config")
async def get_cfg(_=Depends(admin_required)):
    return await svc.get_config()


@router.put("/api/admin/review/auto-publish-config")
async def put_cfg(payload: dict, _=Depends(admin_required)):
    if not payload:
        raise HTTPException(400, "empty payload")
    return await svc.update_config(payload)


@router.get("/api/admin/review/auto-publish-preview")
async def preview(_=Depends(admin_required)):
    """Show how many products would be auto-published under current config."""
    return await svc.preview_candidates(limit=50)


@router.post("/api/admin/review/auto-publish-run")
async def run_now(payload: dict | None = None, _=Depends(admin_required)):
    """Manual trigger. Body: { dry_run: bool }."""
    dry = bool((payload or {}).get("dry_run"))
    return await svc.run(dry_run=dry, triggered_by="admin_manual")


@router.get("/api/admin/review/auto-publish-log")
async def log(limit: int = 50, _=Depends(admin_required)):
    items = await svc.recent_log(limit=limit)
    return {"count": len(items), "items": items}
