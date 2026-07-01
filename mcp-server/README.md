# Agile Healthcare — Catalog MCP Server

Lets another AI agent (another Emergent app, Claude Desktop, or any MCP client)
**read the product catalog** and **suggest division corrections** that land in your
Agile admin **Review Queue** for approval. The agent can never edit the live catalog.

## 1. Install
```bash
pip install "mcp[cli]" httpx
```

## 2. Configure & run
```bash
export AGILE_API_BASE="https://jointsmart.emergent.host"   # your production URL
export AGILE_MCP_KEY="mcp_7Gj9J7_r_ZwlhFDo2hLRla-7rfucGZ1_M9R2Q9JbFBM"
python agile_catalog_mcp.py
```

## 3. Connect from another Emergent app / Claude Desktop
Add to your MCP client config:
```json
{
  "mcpServers": {
    "agile-catalog": {
      "command": "python",
      "args": ["/absolute/path/to/agile_catalog_mcp.py"],
      "env": {
        "AGILE_API_BASE": "https://jointsmart.emergent.host",
        "AGILE_MCP_KEY": "mcp_7Gj9J7_r_ZwlhFDo2hLRla-7rfucGZ1_M9R2Q9JbFBM"
      }
    }
  }
}
```

## Tools
| Tool | Purpose |
|------|---------|
| `list_divisions()` | All divisions + live SKU counts |
| `search_skus(query, division, status, limit, offset)` | Find SKUs |
| `get_sku(identifier)` | Full detail for one SKU (by sku_code or slug) |
| `list_review_needed(limit, max_confidence)` | Low-confidence / mis-classified SKUs |
| `suggest_reclassification(identifier, suggested_division, reason, suggested_category)` | Propose a division fix → admin Review Queue |

## Direct REST access (if you don't want to run the MCP server)
Every tool maps 1:1 to an HTTPS endpoint. Send header `X-API-Key: <AGILE_MCP_KEY>`:
- `GET  /api/mcp/divisions`
- `GET  /api/mcp/skus?q=&division=&status=&limit=&offset=`
- `GET  /api/mcp/skus/{sku_code_or_slug}`
- `GET  /api/mcp/review-needed?limit=&max_confidence=`
- `POST /api/mcp/suggest-reclassification`  body: `{ "slug|sku_code", "suggested_division", "reason", "suggested_category?" }`

## Approving suggestions
Open the Agile admin → **Products → Review Queue**. Pending agent suggestions
appear at the top ("AI agent reclassification suggestions"). Click **Apply** to
update the SKU's division live, or **Reject**.

## Security
- Auth is a static service key (`X-API-Key`), separate from admin login — the agent
  has zero admin powers and cannot change the catalog directly.
- Rotate the key anytime by updating `MCP_API_KEY` in the backend `.env` and redeploying.
