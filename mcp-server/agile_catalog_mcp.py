#!/usr/bin/env python3
"""
Agile Healthcare — Catalog MCP Server
=====================================

A Model Context Protocol (MCP) server that lets ANOTHER agent read the Agile
Healthcare product catalog and SUGGEST division corrections. Suggestions land in
the Agile admin Review Queue for human approval — this server can NEVER change the
live catalog directly.

It talks to the Agile backend over HTTPS using a service API key.

── Setup ─────────────────────────────────────────────────────────────────────
    pip install "mcp[cli]" httpx

── Run (env vars required) ─────────────────────────────────────────────────────
    export AGILE_API_BASE="https://jointsmart.emergent.host"      # production
    export AGILE_MCP_KEY="mcp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"     # your key
    python agile_catalog_mcp.py

── Connect from another agent / Claude Desktop (mcp config) ────────────────────
    {
      "mcpServers": {
        "agile-catalog": {
          "command": "python",
          "args": ["/absolute/path/agile_catalog_mcp.py"],
          "env": {
            "AGILE_API_BASE": "https://jointsmart.emergent.host",
            "AGILE_MCP_KEY": "mcp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
          }
        }
      }
    }

── Tools exposed ───────────────────────────────────────────────────────────────
    • list_divisions()                        → divisions + SKU counts
    • search_skus(query, division, status)    → find SKUs
    • get_sku(identifier)                      → full detail for one SKU
    • list_review_needed(max_confidence)       → low-confidence / mis-classified SKUs
    • suggest_reclassification(...)            → propose a division fix (goes to review)
"""
import os
import httpx
from mcp.server.fastmcp import FastMCP

API_BASE = os.environ.get("AGILE_API_BASE", "").rstrip("/")
API_KEY = os.environ.get("AGILE_MCP_KEY", "")

if not API_BASE or not API_KEY:
    raise SystemExit("Set AGILE_API_BASE and AGILE_MCP_KEY environment variables.")

HEADERS = {"X-API-Key": API_KEY}
TIMEOUT = 30.0

mcp = FastMCP(
    name="Agile Catalog",
    description="Read the Agile Healthcare medical-device catalog and suggest division corrections.",
)


async def _get(path: str, params: dict = None) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.get(f"{API_BASE}{path}", params=params or {}, headers=HEADERS)
        r.raise_for_status()
        return r.json()


async def _post(path: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.post(f"{API_BASE}{path}", json=payload, headers=HEADERS)
        r.raise_for_status()
        return r.json()


@mcp.tool()
async def list_divisions() -> dict:
    """List all catalog divisions with their live SKU counts, plus the set of
    canonical division names a suggestion may target."""
    return await _get("/api/mcp/divisions")


@mcp.tool()
async def search_skus(query: str = "", division: str = "", status: str = "",
                      limit: int = 25, offset: int = 0) -> dict:
    """Search SKUs by name/keyword/sku_code. Optionally filter by `division`
    (e.g. 'Diagnostics') or `status` ('published'/'draft'/'merged'). Returns each
    SKU's division, category, material, brand and status."""
    return await _get("/api/mcp/skus", {
        "q": query, "division": division, "status": status,
        "limit": limit, "offset": offset,
    })


@mcp.tool()
async def get_sku(identifier: str) -> dict:
    """Full details for one SKU, looked up by its sku_code OR slug — includes
    division, category, material, sizes, description, technical specs and the
    public catalog URL."""
    return await _get(f"/api/mcp/skus/{identifier}")


@mcp.tool()
async def list_review_needed(limit: int = 50, max_confidence: float = 0.75) -> dict:
    """List SKUs likely to be mis-classified: flagged for review, missing a
    division, or with a low semantic confidence (<= max_confidence). Use this to
    find candidates that need a division correction."""
    return await _get("/api/mcp/review-needed",
                      {"limit": limit, "max_confidence": max_confidence})


@mcp.tool()
async def suggest_reclassification(identifier: str, suggested_division: str,
                                   reason: str = "", suggested_category: str = "") -> dict:
    """Propose that a SKU (by sku_code or slug) be moved to `suggested_division`
    (optionally also set `suggested_category`). Provide a short `reason`. This does
    NOT change the live catalog — it queues the suggestion for admin approval in
    the Agile Products → Review Queue. Returns the suggestion id."""
    return await _post("/api/mcp/suggest-reclassification", {
        "slug": identifier, "sku_code": identifier,
        "suggested_division": suggested_division,
        "suggested_category": suggested_category,
        "reason": reason,
    })


if __name__ == "__main__":
    mcp.run(transport="stdio")
