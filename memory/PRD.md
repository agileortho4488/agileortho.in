# Agile Healthcare - B2B Medical Device Platform PRD


## Recent Changes (Jul 1, 2026 — Positioning: Ortho-first brand, full-range fulfillment)
Repositioned per owner decision (option C): market as orthopedic specialists while keeping the full Meril range visible.

**Public site (`/app/next-app`)**:
- `components/HomeHero.jsx`: H1 → "Orthopedic Implant Specialists for Hyderabad & Telangana"; subtitle leads with ortho + notes full Meril range.
- `app/page.jsx`: SEO title/description ortho-first; divisions now sorted ortho-first (Trauma, Joint Replacement, Sports Medicine, Spine, Instruments → then rest by size); section heading "Orthopedics First — Full Meril Range"; footer link → `/full-range`.
- `app/full-range/page.jsx` (NEW): SSG page "Beyond Orthopedics — the Complete Meril Portfolio" with two groups (Orthopedics Core + Wider Meril Range) + CDSCO/24h trust strip + breadcrumb schema.
- `components/SiteHeader.jsx`: added "Full Range" nav (desktop + mobile); division dropdown reordered ortho-first.

**Bot (`services/ai_lead_handler.py`)**: SYSTEM_PROMPT reframed — "orthopedic implant specialists AND authorized Meril master franchise"; divisions grouped Orthopedics core vs Wider range; still confirms any division on request (never denies diagnostics etc.).

**Verified (local next dev)**: `/` and `/full-range` render 200 with new copy, ortho-first ordering, divisions loaded, nav link present, no errors. Backend `ai_lead_handler` imports clean.

**⚠️ Two deploys needed**: (1) **Vercel** redeploy for the public site (`next-app`); (2) **jointsmart** backend redeploy for the bot prompt change.


## Recent Changes (Jul 1, 2026 — MCP catalog bridge: external agent can read SKUs + suggest division fixes)
Lets another agent (another Emergent app / any MCP client) read the catalog and propose division corrections that land in the admin Review Queue for approval. Read + suggest only — the agent can never edit the live catalog.

**Backend** (`routes/mcp_bridge.py`, registered in server.py):
- API-key auth (`X-API-Key` = `MCP_API_KEY` in backend/.env, constant-time compare) — separate from admin JWT.
- MCP endpoints: `GET /api/mcp/divisions`, `GET /api/mcp/skus` (search q/division/status), `GET /api/mcp/skus/{sku_code|slug}`, `GET /api/mcp/review-needed`, `POST /api/mcp/suggest-reclassification`.
- Admin queue: `GET /api/admin/reclass-suggestions`, `POST .../{id}/approve` (applies division/category change + logs to promotion_log), `POST .../{id}/reject`. New collection `reclass_suggestions`.

**MCP server** (`/app/mcp-server/agile_catalog_mcp.py` + README): FastMCP stdio server exposing `list_divisions`, `search_skus`, `get_sku`, `list_review_needed`, `suggest_reclassification`; talks to backend over HTTPS with the API key.

**Frontend**: `pages/ReclassSuggestions.jsx` panel at the top of Products → Review Queue ("AI agent reclassification suggestions") with Apply/Reject; auto-hides when nothing is pending.

**Verified (preview)**: 401 without key; divisions/search/review-needed return correct data; full round-trip agent-suggest → admin-approve → division changed → reverted; UI panel renders with pending item. MCP script syntax OK.

**⚠️ Deploy notes**: (1) redeploy to expose on production; (2) `MCP_API_KEY` must exist in the PRODUCTION backend env — if `/api/mcp/*` returns 503 after deploy, the key isn't set in production. Key value is in backend/.env.


## Recent Changes (Jun 10, 2026 — Bot "training" upgrade: 5 enhancements)
Implemented all five training improvements (`services/ai_lead_handler.py`, `routes/outbound.py`, `pages/AdminAIHandler.jsx`):

1. **Real-catalog grounding** — before each reply, top real product names for the detected division are injected into the prompt (`_product_context`); strict rule "ONLY mention products in PRODUCT CONTEXT, never invent". Verified: replies now cite real SKUs (Destiknee, FREEDOM knee) instead of made-up names.
2. **Admin-editable Business Knowledge / FAQ** — new `ai_handler_knowledge` config (GET/PUT `/api/admin/ai/config`) + an emerald "Business Knowledge" box in the AI Handler prompt editor. Injected as source-of-truth on every reply, hot-swappable with no redeploy. Verified: "delivery & payment terms?" → answered verbatim from the box (24h delivery, 30-day credit).
3. **Smart specialist routing** — `SPECIALIST_CONTACTS` map by division; the matching desk number is injected into the prompt and hot-lead alerts now ping both central sales AND the division specialist (`_fire_sales_alert`).
4. **Telugu/Hindi handling** — explicit same-language rule; understands Romanized Telugu and answers with real products + quote capture.
5. **Tighter quote capture** — PRICING/BULK_QUOTE now reassures + collects GST → volume → delivery city one at a time; hot-lead ping also fires on PRICING+Hot. Verified: "price for trauma plates, bulk" → "…exact quote within 1 working day. Could you share your GST number first?"

**Verified (preview)**: multi-scenario sims pass; config endpoint round-trips knowledge; regression suites 10/10. **Requires redeploy for production.** The admin should populate the Business Knowledge box with real delivery/payment/warranty/pitch facts.


## Recent Changes (Jun 10, 2026 — AI reply quality: stop hallucinating + fix division matching)
**Symptoms (live)**: After the conversational flow started working, the bot (1) claimed the user was "interested in cardiovascular products" when they never said it, and (2) for a "diagnostics portfolio" request it returned Endo-Surgery sutures and then implied we only do orthopedics.

**Root causes**:
- System prompt only mentioned orthopedics/endoscopy/cardio — it never told the model we carry **Diagnostics (105 SKUs: analyzers, IVD kits), Infection Prevention, Instruments, ENT, Urology, Critical Care, Peripheral Intervention, Robotics** — so the bot denied/mis-handled them.
- Product enrichment trusted Claude's `division_hint`, which mis-mapped "diagnostics" → Endo Surgery.
- No rule against inventing a product interest.

**Fixes** (`services/ai_lead_handler.py`):
1. Prompt now lists **all real divisions** (from `division_canonical`) and forbids denying any; `division_hint` enum aligned to actual divisions.
2. New absolute rule: **never invent/assume a product interest the user didn't state** — ask instead.
3. `_enrich_reply_with_links` now derives the division from the **user's own words** via `detect_division_from_text` (deterministic) and prefers it over the model hint.
4. `_search_relevant_products`: stop-word filter on generic tokens (need/portfolio/catalog…); when a confident division is set but token search is empty, **fall back to that division's top products** (so "diagnostics" → analyzers/reagents, not sutures).
5. `DIVISION_SLUG_MAP` aligned to real divisions (added diagnostics, critical-care, peripheral-intervention, robotics; removed stale ivd/spine/orthobiologics).

**Verified (preview)**: "diagnostics portfolio" → detects Diagnostics, returns real diagnostic products + `/catalog/diagnostics`; the hi→apollo→district→city sequence no longer invents a cardiovascular interest. Regression suites pass (10/10).

**⚠️ Requires redeploy to reach production.**


## Recent Changes (Jun 9, 2026 — Critical fix: false human-takeover silenced the AI mid-chat)
**Symptom**: After deploy, the conversational AI greeted and asked for the hospital, but when the user replied "Apollo" the bot went silent — conversation dead-ended after one bot reply.

**Root cause**: Interakt's `message_api_sent` webhook returns an **empty `callback_data`** for session text messages. The agent-reply auto-detection in `routes/whatsapp.py` assumed "empty callback_data = a human agent replied" and auto-paused the AI for 6h. So the bot's OWN reply triggered a false takeover, and the user's next message was ignored.

**Fix** (`routes/whatsapp.py`, message_api_sent handler):
- Primary signal is now the **message_id**: every backend send logs its message_id + callback_data to `wa_message_status_col` at send time. On `message_api_sent`, we look up the message_id BEFORE the status-upsert — if we logged it (has our `callback_data`), it's our bot send → never pause. Only truly unknown message_ids (real agent-dashboard replies) trigger the 6h pause.
- Callback-prefix check kept as a secondary signal; added `brochure_missing_alert` / `ai_hot_alert` prefixes.

**Verified**: webhook-driven test — bot send with empty echoed cb → NO pause; genuine agent send (unknown id) → correctly pauses. Regression: `tests/test_agent_handover_detection.py` (4/4 pass).

**⚠️ Production note**: requires redeploy. Existing prod conversations falsely paused before the fix stay paused up to 6h — clear via Admin → Marketing & Leads → AI & WhatsApp → "Release all", or wait for expiry.


## Recent Changes (Jun 9, 2026 — WhatsApp: Conversational Lead Qualification (replaces menu dump))
**Problem reported**: Inbound WhatsApp/Interakt chats got a rigid 13-item catalog menu template as the first reply — the bot never greeted by name, never asked who the person was, and never collected hospital/district/requirement. Leads weren't being qualified.

**Root cause**: `handle_wa_incoming` ran the menu-funnel (`whatsapp_funnel.py`) FIRST on every message; any greeting hit `is_root_trigger` → dumped the welcome menu before the AI ever ran.

**Fix shipped**:
1. **AI Lead Handler is now the primary first-touch brain** (`routes/whatsapp.py`): the numbered catalog menu only runs when the user explicitly types `menu`/`catalog`, taps an interactive row (`div:`/`prod:`/`act:`), or is already mid-navigation. Otherwise the conversational AI handles it.
2. **`ai_lead_handler.py` upgraded into a progressive qualifier ("Priya")**:
   - New system prompt: warm WhatsApp sales coordinator that collects 4 core fields **one question at a time** — person's name → hospital/clinic → city/district → product requirement — acknowledging each answer before the next.
   - `_load_lead_context` computes the still-missing fields (with a heuristic that treats a scraped facility-name in `name` as "person unknown"); `_build_context_block` injects a KNOWN/MISSING directive so the model asks only for the next gap and stops once complete.
   - JSON schema extended with `extracted_name` / `extracted_hospital` / `extracted_district`; `_apply_lead_updates` **upserts** the lead and back-fills only blank fields (never overwrites verified CRM data).
   - Link/brochure enrichment is suppressed while still qualifying (a plain "hi" no longer triggers a brochure dump) — enabled once qualified or on explicit catalog request.
3. **Catalog menu preserved** — fully available on demand via `menu`/`catalog`.

**Verified (multi-turn sim, no Interakt send)**: hi → "May I know your name?" → collects Dr. Ramesh → Sunrise Hospital → Warangal → knee/trauma; final CRM lead auto-filled `{name, hospital_clinic, district, product_interest, score=Hot}`. Routing confirmed: hi/product-questions → AI; menu/1 → catalog funnel.


## Recent Changes (Jun 9, 2026 — Angle A: Personalized AI Outbound Openers)
**Goal**: Replace rigid generic first-touch WhatsApp templates with Claude-generated, specialty-aware opener lines per scraped hospital.

**Constraint respected**: WhatsApp cold outbound requires an approved template, so personalization flows through a template **body variable** (`{{ai_opener}}`), not free-form text.

**Backend**:
- New `services/outbound_personalizer.py`:
  - `generate_opener(lead, force)` — Claude Sonnet writes a ≤20-word, single-line, emoji-free opener referencing the lead's `gmaps_category` / `gmaps_search_query` / district, bridging to the relevant Meril category. Cached on the lead (`ai_opener`, `ai_opener_source`, `ai_opener_at`) so Claude is called once per lead.
  - `_sanitize()` — strips newlines/tabs/emojis/quotes, collapses whitespace, caps 200 chars, drops dangling trailing prepositions (template-safe for Interakt/Meta).
  - `_fallback_opener()` — deterministic category-based opener when Claude fails.
  - `preview_opener`, `sample_leads_with_openers`, `generate_batch` (capped ≤100) helpers.
- `services/outbound_engine.py`: `{{ai_opener}}` token wired into `_render_tokens`; `send_outbound` only generates the opener when a rule actually uses the token (cost control).
- `routes/outbound.py`: `GET /api/admin/outbound/opener/samples`, `POST /opener/preview`, `POST /opener/generate-batch`.

**Frontend** (`pages/AdminOutbound.jsx` → Campaigns tab):
- New "Personalized AI openers (Angle A)" panel: lists Google-Maps lead samples with their cached opener, per-row Generate/Regenerate, and "Pre-generate 50" batch button.
- RuleEditor token hint updated with `{{ai_opener}}` + explainer.

**Verified**: curl preview returns clean specialty-aware openers (ortho/dental-trauma/multispecialty/cardio all correct); batch generated 5/5 AI openers; caching confirmed (force=false → cache); 6/6 pytest pass (`tests/test_outbound_personalizer.py`); UI screenshot shows panel rendering with live openers.



## Recent Changes (Feb 2026 — Admin Navigation Consolidated: 14 tabs → 3)
**User feedback**: too many sidebar tabs, wanted minimal/automated. Revamped the admin shell so all functionality is still accessible but the surface area shrinks dramatically.

**New sidebar (3 items + logout)**:
1. **Overview** — `/admin` — quick dashboard (unchanged).
2. **Products** — `/admin/products` — hub with 4 inner tabs:
   - Catalog (was `/admin/products`)
   - CSV Import (was `/admin/imports`)
   - Brochures (was `/admin/brochures`)
   - Review Queue (was `/admin/review`)
3. **Marketing & Leads** — `/admin/marketing` — hub with 5 outer + nested inner tabs:
   - Pipeline (was `/admin/pipeline`)
   - Leads (was `/admin/leads`)
   - Campaigns (was `/admin/outbound`) — labelled "Automated daily outbound — runs on cron, zero manual work"
   - AI & WhatsApp — inner pill row: AI Handler / Conversations / Funnel rules
   - Insights — inner pill row: SEO (GSC) / Analytics / Market Intel / Knowledge Graph

**Files added/modified**:
- `pages/AdminProductsHub.jsx` (new) — tab container; sub-tab state persisted in `?tab=` URL param.
- `pages/AdminMarketingHub.jsx` (new) — tab + inner-pill container; state in `?tab=&sub=` URL params.
- `App.js` rewritten — only 3 active sidebar routes + 12 legacy redirects (`/admin/leads`, `/admin/outbound`, `/admin/ai`, `/admin/whatsapp`, `/admin/seo-insights`, etc. → new hub URLs with right tab). Old bookmarks keep working.
- `components/layout/AdminLayout.jsx` — sidebar items pruned from 15 to 3.

**Implementation note**: zero refactor of underlying pages — they're imported into the hub containers as-is. All existing data-testids, API calls, and behaviour preserved.

**Verified end-to-end**: screenshot confirms `/admin/marketing` defaults to Pipeline (117 leads across 6 stages rendering correctly). Legacy redirect `/admin/leads` → `/admin/marketing?tab=leads` working. Sidebar clean.

**Side fix**: removed stale `eslint-disable react-hooks/set-state-in-effect` directive from `AdminAIHandler.jsx` that broke CRA dev compilation (the rule doesn't exist in CRA's ESLint config).



## Recent Changes (Feb 2026 — AI Handover Fix: Auto-Pause When Live Agent Active)
**Root cause**: AI handler had a `status == "human"` bypass check but **nothing ever set it** — when an Interakt agent replied from their dashboard, our backend had zero detection, so the AI kept replying alongside the agent (race condition the user complained about).

**Fix shipped in `routes/whatsapp.py`**:
1. **Auto-detection** on `message_api_sent` webhook events: inspect `callback_data`. Every outbound from our backend tags one of our prefixes (`wa_bot_`, `wa_template`, `funnel_`, `ai_handler`, `ai_reply`, `template_`, `wa_outbound`, `outbound_`, `admin_test_`). If callback_data is **empty or unknown** → it's an agent sending from Interakt dashboard → set `human_takeover_until = now + 6h` and `human_takeover_reason = "agent_reply_detected"` on the conversation, push the agent's message into conversation history.
2. **Bypass on inbound**: updated `message_received` handler — checks BOTH `status=="human"` AND `human_takeover_until > now` before triggering `handle_wa_incoming`. When paused, message is recorded into conversation but AI handler is skipped. Logs `[AI_HANDOVER] Skipping AI for {phone}` for forensics.
3. **Full webhook payload now persisted** (truncated to 5KB) to `wa_webhook_logs_col.raw_body_snippet` so future Interakt payload shape changes can be diagnosed.

**New admin endpoints**:
- `GET /api/admin/whatsapp/handovers` — list all active handovers with phone, customer, reason (`agent_reply_detected` / `admin_manual_pause`), `expires_in_minutes`, last-update.
- `POST /api/admin/whatsapp/handover` `{phone, action: "pause"|"resume", hours: 6}` — manual control.
- `POST /api/admin/whatsapp/handover/release-all` — emergency release.

**Admin UI** (`pages/AdminAIHandler.jsx`):
- New "Live chat / agent handover" panel above the tester.
- Shows count of currently-paused conversations + descriptive subtext.
- Manual pause form (phone + 1/6/24/72h dropdown + Pause AI button).
- Per-row table showing phone / customer / reason badge / expires-in / "Resume AI" action.
- "Release all" emergency button (with confirm).
- Refresh button; auto-loads alongside other AI data.

**Verified end-to-end with curl**:
- Agent send with empty callback_data → auto-paused 6h ✅
- Bot send with `callback_data="ai_reply_0"` → NOT paused ✅
- Inbound message during pause → AI skipped, logged `[AI_HANDOVER] Skipping AI for {phone}` ✅
- Inbound stored on conversation with `unread` increment ✅
- Manual resume + release-all both clear the pause ✅

**Defaults & tuning**:
- Auto-pause window: 6 hours (rationale: agent typically wraps a conversation within a working day; if the customer pings again 6h+ later, the AI can re-engage).
- Manual pause: 1h / 6h / 24h / 72h options.
- Bot-prefix list is expandable; if Interakt changes payload shape, update `KNOWN_BOT_CB_PREFIXES` in `whatsapp.py` line ~795.



## Recent Changes (Feb 2026 — SEO Insights Admin Dashboard + Live GSC Pipeline)
1. **Backend** — new `routes/seo_insights.py`:
   - `GET /api/admin/seo/insights?site_url=…&days=…` — pulls live GSC query data via existing `services/gsc.py`, aggregates duplicate rows, computes:
     - Summary: total impressions/clicks, avg CTR, avg position, query count, **branded share %** (queries containing "agile/agileortho/agile healthcare").
     - **Near Page 1** bucket: queries at position 5–20 with ≥5 impressions, sorted by impressions desc.
     - **Quick Wins** bucket: queries with ≥20 impressions, CTR below half of overall avg, position ≤15 (rewrite title/description candidates).
     - **Top Winners**: queries at position 1–4 with ≥1 click.
     - **Top Pages**: pages ranked by impressions with per-page clicks/CTR/position.
   - `POST /api/admin/seo/buy-page-suggestion` — given a query, returns a ready-to-paste BUY_PAGES config row with detected city/division, generated slug/h1/metaTitle/description/keywords/intro/filters/areaServed/4 FAQs.

2. **Frontend** — new `pages/AdminSeoInsights.jsx` (`/admin/seo-insights`):
   - Connection-status guard: shows "Connect Search Console" CTA if not connected; otherwise live data view.
   - 6 KPI tiles (Impressions / Clicks / Avg CTR / Avg Position / Queries / Branded share).
   - 7/28/90-day toggle + Refresh.
   - 4 sortable tabs with live counts: Near page 1, Quick wins, Top winners, Top pages.
   - Per-row "Suggest page" action → modal showing the BUY_PAGES config JSON with copy-to-clipboard button.
   - Position pills color-coded (green <5, amber ≤10, slate >10).
   - Clickable landing-page links (open in new tab).

3. **Routing & nav** — `/admin/seo-insights` route added to App.js; "SEO Insights" link added to AdminLayout sidebar (Target icon).

4. **Verified end-to-end** with the user's live data:
   - GSC connected since 2026-04-19, 4 properties available, `sc-domain:agileortho.in` is the working site.
   - Last-28-day snapshot: 591 impressions / 22 clicks / 3.72% CTR / position 21 / 138 queries / 30.1% branded share.
   - 9 near-page-1 opportunities identified (flomero valve pos 9.3 / 34 impr, surgical shop near me pos 10.3 / 21 impr, misso robotic system pos 19.1 / 18 impr, etc.) — actionable list visible in admin UI.
   - `POST /buy-page-suggestion` confirmed working — returns clean JSON snippet ready to paste.
   - Screenshot smoke test passed: all 6 KPIs, 4 tabs with correct counts, 9-row near-page-1 table rendering correctly.

**Workflow now possible**: Admin opens /admin/seo-insights → sees near-page-1 queries → clicks "Suggest page" on a high-impression underserved query → copies the generated config → pastes into `/next-app/lib/buyPages.js` → redeploys to ship a new SSG landing page exactly matching what Google is already showing the site for. This closes the loop between *what users search for* and *what pages we have indexed*.



## Recent Changes (Feb 2026 — Buying-Guide Articles: 6 Long-Form Pages)
1. **`next-app/lib/guides.js` (new)** — config of 6 long-form research articles (1000–1500 words each), each with structured `body` array of typed sections (p, h2, h3, ul, ol, table, callout, cta, quote) so content can be edited without touching renderer.

   **Articles shipped**:
   - `/guides/freedom-knee-vs-destiknee` (8 min) — Joint Replacement
   - `/guides/meril-vs-zimmer-biomet-orthopedic-implants` (7 min) — Joint Replacement
   - `/guides/daapro-uncemented-vs-cemented-hip-stems` (6 min) — Joint Replacement
   - `/guides/biomime-drug-eluting-stent-guide-india` (7 min) — Cardiovascular
   - `/guides/cdsco-approved-orthopedic-implants-procurement-guide` (8 min) — Procurement
   - `/guides/variabilis-2-4mm-vs-2-7mm-locking-plates` (6 min) — Trauma

   Each entry has: title, metaTitle, description, 5-keyword array, summary, datePublished, dateModified, author, body sections (with comparison tables where relevant), 5 FAQs, and `relatedBuy` slugs that link into the existing /buy landing pages.

2. **`next-app/app/guides/[slug]/page.jsx` (new)** — SSG renderer:
   - Hero with category pill, H1, summary, read-time, last-updated date, author byline.
   - Body renderer that handles 9 section types (paragraphs, h2/h3, bulleted/ordered lists, comparison tables, info/warning/success callouts, inline CTAs, quotes).
   - FAQ section with collapsible items (visible content + FAQPage schema).
   - "Ready to procure?" cards linking to 3 related /buy pages.
   - "More {category} guides" cross-link block.
   - Bottom CTA bar (WhatsApp + phone + all-guides).
   - 3× JSON-LD: Article schema (with publisher @id pointing to sitewide Organization, datePublished/dateModified, articleSection, keywords, inLanguage=en-IN), BreadcrumbList, FAQPage.

3. **`next-app/app/guides/page.jsx` (new)** — Index grouped by category (Joint Replacement / Cardiovascular / Procurement / Trauma).

4. **Site header** — added "Guides" nav link (desktop + mobile menu) for discoverability.

5. **Home page** — added "Buying guides" 6-card block right before the FAQ section, internal-linking to all guides.

6. **Sitemap** — `/guides` index + 6 guide URLs added (priority 0.8, changeFrequency monthly, lastModified=dateModified).

7. **Build verified** — 904 SSG pages total (was 897; +7 for guides + index). Smoke tests pass:
   - `/guides/freedom-knee-vs-destiknee` → 9 h2 sections, 1 comparison table, 5 FAQ items, 3 related buy links, all 3 JSON-LD schemas (Article/BreadcrumbList/FAQPage) present.
   - Lint clean across all touched files.

**Expected impact**: top-of-funnel research traffic (queries like "Meril vs Zimmer", "knee replacement guide India", "DAAPRO uncemented") usually starts surfacing within 2–4 weeks. Comparison-table content is highly featured-snippet-eligible and tends to capture position 0 results. Each guide also internal-links to 2–3 /buy pages, accelerating PageRank flow into the high-commercial-intent landing pages.



## Recent Changes (Feb 2026 — Programmatic Landing Pages: 30 High-Intent Buy URLs)
1. **`next-app/lib/buyPages.js` (new)** — config of 30 curated high-commercial-intent landing pages, grouped:
   - **Category A (10)**: Procedure × City — `knee-replacement-implants-hyderabad`, `hip-replacement-implants-hyderabad`, `trauma-implants-hyderabad`, `cardiac-stents-hyderabad`, `orthopedic-implants-hyderabad`, `orthopedic-implants-telangana`, `spine-implants-hyderabad`, `sports-medicine-implants-hyderabad`, plus Telangana variants.
   - **Category B (10)**: Real product family × Hyderabad — `freedom-knee-hyderabad`, `destiknee-hyderabad`, `daapro-hip-hyderabad`, `biomime-stent-hyderabad`, `variabilis-locking-plates-hyderabad`, `im-nailing-system-hyderabad`, `ket-nailing-system-hyderabad`, `rotafix-anchors-hyderabad`, `latitud-acetabular-cup-hyderabad`, `mirus-endocutter-hyderabad`.
   - **Category C (10)**: Division × India — `orthopedic-implants-distributor-india`, `joint-replacement-distributor-india`, `cardiovascular-stents-supplier-india`, `spine-implants-distributor-india`, `diagnostics-equipment-supplier-india`, `endo-surgery-instruments-india`, `sports-medicine-implants-india`, `urology-devices-supplier-india`, `ent-medical-devices-india`, `critical-care-devices-supplier-india`, `infection-prevention-supplier-india`.
   - Each entry has slug, h1, metaTitle (<60 char), description (<160 char), 4–5 keywords, intro paragraph, catalog filters (division/search), city/areaServed, and 4 custom FAQs (3 shared standard + 1 page-unique).
2. **`next-app/app/buy/[slug]/page.jsx` (new)** — SSG page with `generateStaticParams` over all 30 entries:
   - Hero with H1, location badge, intro, 4 trust badges + dynamic stock count.
   - 3 primary CTAs (WhatsApp pre-filled with H1, phone, browse catalog).
   - Live product grid (12 SKUs from `searchCatalogProducts(filters)` server-side).
   - Visible FAQ section mirrored to `FAQPage` schema (featured-snippet eligible).
   - Internal-link cluster of 6 related buy pages (same city or same division).
   - District callout (12 districts) on Hyderabad/Telangana pages.
   - 4× JSON-LD: BreadcrumbList, ItemList of products, FAQPage, multi-type LocalBusiness+MedicalEquipmentSupplier with parentOrganization @id linkback.
3. **`next-app/app/buy/page.jsx` (new)** — Index page listing all 30 by category (Hyderabad / Telangana / India).
4. **Home page** — added "Popular searches" section with 9 internal links to top buy pages, placed before the FAQ section. Boosts internal PageRank flow + lets visitors discover the new pages.
5. **Sitemap** — `app/sitemap.js` now includes `/buy` index + all 30 `/buy/[slug]` entries with `priority=0.85, changeFrequency=weekly`.
6. **Build verified** — 897 SSG pages total (was 865; +32 for buy pages + index + 1 internal). Zero warnings, lint clean.
7. **Smoke-tested**: `/buy/knee-replacement-implants-hyderabad` → correct title, 12 products, 4 FAQ items, 4 schema types (BreadcrumbList/FAQPage/ItemList/LocalBusiness multi-type) all present.

**Expected impact**: programmatic landing pages typically 3–5× organic impressions for B2B catalog sites within 60 days because they exactly match buyer search syntax ("buy {product family} {city}"). Combined with the previous SEO push (Org schema, FAQ on home/division/district, full Product+Offer schema), this gives Google ~900 highly-targeted indexable pages.



## Recent Changes (Feb 2026 — SEO Growth Push: Keywords + Schema Stack)
**Goal**: drive organic impressions on agileortho.in by aligning copy, metadata, and schema with high-volume B2B medical-device buyer intent.

1. **Sitewide schema graph** in `next-app/app/layout.jsx`:
   - `WebSite` with `SearchAction` (sitelinks search box eligibility).
   - `Organization` + `MedicalEquipmentSupplier` + `LocalBusiness` (multi-type) with `@id` for entity linking, GeoCoordinates, openingHours, currenciesAccepted (INR), paymentAccepted, areaServed (Telangana + 5 cities), 2× contactPoint (Sales + WhatsApp), sameAs links, knowsAbout list, makesOffer.
   - Sitewide metadata: high-intent default title ("Orthopedic Implants & Medical Devices Distributor in Hyderabad — Meril Telangana"), expanded description, 13-keyword array, robots googleBot config (max-image-preview=large, max-snippet=-1).

2. **Home page** (`app/page.jsx`):
   - New title: "Orthopedic Implants Distributor in Hyderabad — Meril Medical Devices Telangana".
   - Description rewritten with high-volume terms (orthopedic implants, trauma plates, knee/hip replacement, cardiovascular stents, CDSCO, B2B bulk).
   - Removed duplicated Org/LocalBiz schema (now sitewide).
   - **New `FAQPage` schema** with 7 buyer-intent questions (where to buy, CDSCO approval, divisions, delivery time, bulk pricing, knee/hip portfolio, catalog request).
   - **New visible FAQ section** mirroring the schema (Google requires visible content for FAQ rich results) with `data-testid="faq-section"` + per-item testids.
   - `BreadcrumbList` schema.

3. **Product pages** (`catalog/products/[slug]/page.jsx`):
   - New title pattern: "{Product} — Buy in Hyderabad | {Brand} {Division} | Agile Healthcare".
   - Description: includes "buy", "Hyderabad", "Telangana", "CDSCO-approved", WhatsApp CTA.
   - 7-keyword auto-generated array per product (slug + city + state + distributor + price + buy + brand-division).
   - **Enhanced Product schema** with full `Offer`: priceCurrency=INR, availability=InStock, itemCondition=NewCondition, businessFunction=Sell, areaServed=Telangana, seller=@organization, PriceSpecification, sku, mpn, isRelatedTo product_family.
   - **`BreadcrumbList`** schema (Home → Catalog → Division → Product).

4. **Division pages** (`catalog/[divisionSlug]/page.jsx`):
   - Title: "Buy {Division} Implants in Hyderabad — Meril {Division} Distributor Telangana".
   - 6-keyword array (division+city, division+state, Meril+division, buy verb, supplier-India, top categories).
   - **`CollectionPage` schema** with `ItemList` of top 10 products (linkable in SERP).
   - **Division-specific `FAQPage`** (4 questions) for featured-snippet capture.
   - Existing `BreadcrumbList` retained.

5. **District pages** (`districts/[districtSlug]/page.jsx`):
   - Title: "Orthopedic Implants & Medical Device Distributor in {District}, Telangana — Meril Authorized".
   - Keywords array per district (medical-device-distributor + city, orthopedic-implants + city, etc.).
   - LocalBusiness schema upgraded to multi-type (`MedicalBusiness` + `MedicalEquipmentSupplier`), linked to sitewide Org via parentOrganization @id, includes openingHours, priceRange, currenciesAccepted, knowsAbout from district medicalFocus.
   - **District-specific `FAQPage`** (3 questions) for geo-intent featured snippets.

6. **Build verified clean** — 865 SSG pages, lint passes everywhere, all schema types present in rendered HTML (FAQPage / BreadcrumbList / CollectionPage / Product+Offer / MedicalEquipmentSupplier).

**User next-step**: redeploy to Vercel (build cache unchecked). Submit refreshed sitemap in GSC → expect impressions to climb over 2–4 weeks as Google reindexes 865 pages with new metadata + rich schema. Watch GSC "Performance > Queries" for new long-tail captures and "Enhancements > FAQ / Breadcrumbs / Products" for rich-result eligibility growth.



## Recent Changes (Feb 2026 — Bulk Brochure Import (ZIP + Manifest))
1. **New `routes/brochures.py`**:
   - `GET /api/admin/brochures/summary` — coverage stats (total / with / missing / by_division + percent).
   - `GET /api/admin/brochures/manifest-template` — downloadable starter CSV listing every 0%-covered division and every missing product_family (pre-filled `scope_type=division|product_family`).
   - `POST /api/admin/brochures/bulk-import` — accepts ONE `.zip` containing `manifest.csv` + PDFs. Extracts in-memory, uploads each PDF to object storage at `agile-ortho/brochures/<slugified>.pdf`, then applies every manifest row (`filename,scope_type,scope_value` with scope_type ∈ product_slug|product_family|division). Returns per-row report: matched/updated counts + error per row.
2. **Safety**: `product_family` and `division` scopes only write to products that currently have no brochure (never overwrites manual uploads). `product_slug` scope is an explicit override.
3. **New admin page** `/admin/brochures` (AdminBrochures.jsx): 4 coverage stat cards, drag-and-drop ZIP uploader with progress spinner, download-manifest-template button, live coverage table per division with progress bars, and a detailed per-row import report post-upload.
4. **Routed & navigated**: added to `App.js` routes and `AdminLayout.jsx` sidebar ("Brochures" with FileText icon).
5. **E2E verified**: 3-PDF + 3-row manifest ZIP processed in <1s, 525 products updated (Diagnostics 199 + Endo Surgery 170 + Infection Prevention 156), coverage jumped 18% → 61.5% in one call. Test data rolled back afterward.



## Recent Changes (Feb 2026 — Vercel Bot Shield / Edge Request Mitigation)
1. **`next-app/app/robots.js` rewritten** — explicit Disallow for GPTBot, ClaudeBot, anthropic-ai, CCBot, Google-Extended, PerplexityBot, Bytespider, Amazonbot, FacebookBot, Meta-ExternalAgent/Fetcher, Applebot-Extended, Diffbot, Omgilibot, AhrefsBot, SemrushBot, DataForSeoBot, MJ12bot, etc. Googlebot/Bingbot/DuckDuckBot/Yandex/Baiduspider explicitly allowed.
2. **`next-app/middleware.js` (new)** — edge middleware returns 403 early for non-compliant scrapers (Bytespider, AhrefsBot, python-requests, Scrapy, HeadlessChrome, etc.) so the page function never runs. Matcher skips `_next/static`, `_next/image`, images, fonts, robots, sitemap so static asset serving stays cheap.
3. **`next-app/next.config.mjs` headers()**:
   - `/_next/static/*` → `public, max-age=31536000, immutable`
   - images → `public, max-age=86400, s-maxage=86400, stale-while-revalidate=604800`
   - robots/sitemap → `public, max-age=3600, s-maxage=3600`
   - all pages → `public, max-age=0, s-maxage=3600, stale-while-revalidate=86400` (CDN absorbs the load)
   - Security headers: X-Content-Type-Options, X-Frame-Options, Referrer-Policy.
4. **Full ISR audit confirmed** — no `force-dynamic`, all routes use `revalidate` (home/catalog/product=1h, districts=24h). Build output: 865 pages SSG.
5. **Local verification** (curl on production build): Bytespider/GPTBot/ClaudeBot/AhrefsBot → **403**; Googlebot + real browser → **200**. `robots.txt` serves full block-list correctly.
6. **Follow-up cleanup after first Vercel deploy**:
   - Renamed `middleware.js` → `proxy.js` (Next.js 16 convention; `export function proxy()`). Removed deprecation warning.
   - Removed redundant `Cache-Control` override for `/_next/static/:path*` (Next.js sets `immutable` automatically). Removed build warning.
   - Build rerun: clean, 865 SSG pages, Proxy compiled, bot blocks still verified (Bytespider/AhrefsBot → 403, Googlebot/browser → 200).
7. **User next-step**: redeploy to Vercel ("Use existing Build Cache" unchecked once more for the rename); monitor Vercel Analytics for edge-request reduction over 24h.


## Recent Changes (Feb 2026 — Auto-Reply Shield + Smarter Division Matcher)
1. **Auto-reply detection** (`services/whatsapp_funnel.is_business_auto_reply`) — regex patterns catch "thank you for your message", "we're unavailable", "please wait", "greetings from", "welcome to", "assalamu alaikum", etc.
2. **WhatsApp webhook silent on auto-replies** — prevents bot-to-bot loops that hurt Meta quality rating. Flags thread `status=auto_reply_skipped`.
3. **AI Lead Handler** also checks auto-reply pattern before classifying — returns `intent=SPAM, reply=""` silently.
4. **Division matcher bug fixed** — keywords ≤4 chars now require word boundaries. "ent" no longer matches "center", "hip" no longer matches "shipping". Was causing DIAGNOSTIC CENTERS to be routed to ENT division.
5. **Retroactive flag sweep** — existing conversations scanned, auto-reply threads marked so bot ignores further messages from those numbers.

## Recent Changes (Feb 2026 — AI Brochure Enrichment + Admin Control Panel)
1. **AI handler now enriches every reply** with real links from `catalog_products.brochure_url` + division catalog URLs. No more bare "Catalog: https://www" truncated replies.
2. **Division-aware**: AI picks division_hint (Trauma/JR/Spine/…); system auto-appends matching catalog + up to 2 brochure PDFs.
3. **whatsapp_funnel.build_brochure_reply** now returns real PDF object-storage URL (`/api/files/agile-ortho/brochures/...`) instead of generic catalog page.
4. **New admin panel** `/admin/ai` — stats, inbound feed, per-row "Correct this reply", sandbox tester, live-editable system prompt (hot-swap, no redeploy).
5. **6 new admin endpoints**: `/api/admin/ai/stats`, `/recent`, `/config` (GET/PUT), `/test`, `/correct/{id}`.
6. **Custom prompt persisted** in `app_config.type=ai_handler_prompt` — AI hot-reloads on every message.
7. Brochure coverage: 214 products × division-specific catalogs (JR: 79, Sports Med: 53, Trauma: 47, Urology: 28, Instruments: 7).

## Recent Changes (Feb 2026 — AI Lead Handler (Angle B))
1. **New `services/ai_lead_handler.py`** — unified intelligence layer for inbound messages.
   Classifies every WhatsApp reply + website chatbot message into:
   `PRICING / BULK_QUOTE / MEETING / PRODUCT_SPEC / CATALOG_REQUEST / SPAM / IRRELEVANT / GENERAL`
   Uses Claude Sonnet (via Emergent LLM Key) with strict JSON output schema.
2. **Auto lead updates**: each reply refreshes `score`, `score_value`, `status`, `product_interest`, `last_ai_intent`, `last_ai_reasoning`, and appends to `intent_history[]`.
3. **Rules (never overridden by Claude)**:
   - No price quotes ever (AI asks for GST + volume + location, promises exact quote within 1 working day)
   - No stock claims beyond "usually in stock in Hyderabad, 24h delivery"
   - Responds in same language as user (English / Hindi / Telugu)
   - 40-80 word replies, no markdown
4. **Hot-lead sales alert**: on `BULK_QUOTE` intent, fires a native WhatsApp ping to `sales_whatsapp` (configurable via `app_config.type=ai_handler_config`).
5. **Spam handling**: `SPAM` / `IRRELEVANT` → silent (no reply sent, lead flagged `status=junk`).
6. **Hooked into**:
   - `routes/whatsapp.py` — after funnel miss, before legacy product chat (priority)
   - `routes/chat.py` — runs in parallel with website chatbot for lead tracking
7. **New collection** `ai_interactions_col` — every classification logged (inbound / intent / confidence / reasoning / reply) for analytics.
8. **Tested end-to-end**: 5 real-world scenarios classified correctly at ≥0.60 confidence, lead record auto-upgraded to Warm/Hot with `intent_history` growing.

## Recent Changes (Feb 2026 — Autopilot Bulk Scrape)
1. **Daily auto-scraper** (`services/apify.py`) — fires 6 AM IST every day, scrapes 6 medical query types × 20 Telangana districts × 10 results (up to 1,200 clinics/day).
2. **Queries expanded**: orthopedic hospital, multi-specialty, trauma center, joint replacement clinic, spine surgery clinic, endoscopy center.
3. **Districts expanded**: 5 → 20 (covers Hyderabad, Rangareddy, Warangal, Karimnagar, Khammam, Nizamabad, Sangareddy, Nalgonda, Adilabad, Mahabubnagar, Siddipet, Suryapet, Jagtial, Peddapalli, Kamareddy, Mancherial, Vikarabad, Hanumakonda, Mahabubabad, Medchal).
4. **Idempotency**: same phone = update in place; `status=new` preserved if human hasn't touched it.
5. **Bulk Scrape button** on `/admin/leads` Sources bar for force-trigger (backup to daily cron).
6. **Territory analytics** now auto-populates from `google_maps` leads → Analytics → Territory tab lights up without manual work.
7. **First live run verified**: 233+ clinics added across 24 districts in 7 minutes, 0 errors.

## Recent Changes (Feb 2026 — MVP-C + MVP-A Outbound Engine)
1. **New Outbound Engine** (`services/outbound_engine.py` + `routes/outbound.py` + `pages/AdminOutbound.jsx`)
   - Rule-based WhatsApp outreach scheduler (5-min tick)
   - **Safety stack (MVP-C)**: 2000/day cap, 7-day per-phone cooldown, business-hours only (9 AM – 7 PM IST), auto-pause at 3+ blocks/day
   - **Opt-in gate**: No outbound to `source:google_maps` leads until they click "Yes, send catalog" on the opt-in template
   - **Closer loop (MVP-A)**: UTM click tracking at `/api/track/click` auto-upgrades clicker to Warm; opt-in promotes to Warm+Qualified
   - Admin UI: engine status banner, 5 KPI cards, 7d rollup, rules table with toggle/edit/delete, recent sends log, config modal, manual pause/resume/tick
   - Hooks in `routes/whatsapp.py` webhook detect opt-in clicks + replies + Meta block events
2. **Interakt templates spec** at `/app/INTERAKT_TEMPLATES.md` — copy-paste ready for user to submit (ao_optin_v1, ao_catalog_carousel_v1, ao_quote_followup_v1)
3. New MongoDB collections: `outbound_rules`, `outbound_sends`, `outbound_quality` (daily snapshot)
4. Admin sidebar + App routing updated: `/admin/outbound`

## Recent Changes (Feb 2026 — GSC Insights → Apify Buyers Flow, live-verified)
1. **GSC panel rendered on Market Intelligence page** (`AdminMarketIntelligence.jsx`)
   - Connect button (when disconnected) / "Connected" badge (when linked)
   - Site selector auto-populated from `/api/admin/gsc/sites` (prefers `agileortho.in`)
   - "Load queries (last 28d)" → pulls top 100 GSC queries as **insights** (NOT leads)
   - Each query row: clicks / impressions / CTR / position + an orange **"Find Buyers"** button
   - "Find Buyers" fires `POST /api/admin/gsc/find-buyers` → Apify Google Maps scraper scrapes Telangana clinics matching that query → inserts them into `leads_col` as `source: google_maps` with phone/address/category/rating
2. **AdminLeads.jsx cleaned up** — GSC pseudo-leads deleted, Sources bar added with CTA pointing to Market Intel for new-lead acquisition
3. **Data-testid anchors** (for testing agent): `gsc-panel`, `gsc-status-connected`, `gsc-connect-btn`, `gsc-site-select`, `gsc-load-queries-btn`, `gsc-queries-table`, `find-buyers-<query-prefix>`
4. Live-verified with real Google Search Console data: 100 queries loaded, UI renders end-to-end

## Original Problem Statement
Build a B2B medical device platform for "Agile Healthcare", a premier Meril Life Sciences master franchise in Telangana. Focus on a visually stunning, high-contrast "Dark Premium B2B" UI, CRM Analytics dashboard tracking search intelligence/leads, geographic territory/zone lead tracking, end-to-end commercial loops (Interakt WhatsApp webhook, AI Chatbot), automated data seeding, and robust technical SEO.

## Tech Stack
- Frontend: React + TailwindCSS + Shadcn/UI
- Backend: FastAPI + Python
- Database: MongoDB
- Integrations: Interakt WhatsApp API, Meta/Google Pixels (pending IDs)

## What's Been Implemented

### Core Platform
- 810+ products across 13 clinical divisions
- 1202 catalog entries with search/filter
- 33 Telangana districts with service area pages
- AI Chatbot for product queries

### Admin Dashboard (All Working)
- Dashboard stats (products, leads, hot/warm/cold counts)
- CRM Pipeline (6-stage Kanban: new, contacted, qualified, negotiation, won, lost)
- Leads management (1287 total leads, search/filter/score/status)
- Analytics (6 tabs: CRM Leads, Territory, Hospitals, Competitive Intel, Search Intelligence, WhatsApp)
- Products management (1202 products, search/filter, bulk operations)
- PDF Import for brochure extraction

### WhatsApp Integration (Interakt)
- Webhook handler for real-time message/delivery/campaign events
- AI Bot auto-reply (single contextual reply per message)
- WhatsApp Inbox (conversations with message thread view)
- Templates (send template form)
- Analytics (conversation stats, delivery stats, campaign stats)
- **Contact Sync (NEW)**: Pull 1261+ contacts from Interakt API into CRM

### SEO & Compliance
- react-helmet-async on all Catalog pages
- JSON-LD schema injection (Products, FAQPage, LocalBusiness)
- Backend prerendering/SSR for non-JS crawlers
- GDPR Cookie Consent banner (hidden on admin pages)
- District pages with FAQ section

### Security
- Admin auth with hardcoded SHA-256 hash fallback
- JWT token validation on all admin routes
- Admin layout auth guard

## Recent Changes (Apr 19, 2026 — GSC OAuth + Unified Leads Dashboard)
1. **Google Search Console OAuth 2.0 integration** — `services/gsc.py` + `routes/intelligence.py`
   - OAuth flow: admin clicks "Connect GSC" → redirected to Google → callback stores refresh token in `app_config`
   - Auto-refresh expired access tokens
   - `/api/admin/gsc/{status, connect, callback, sites, import}` endpoints
2. **Unified Leads dashboard** — no separate prospects page per user request
   - `AdminLeads.jsx` now shows a **Sources bar** at top with GSC connect/import actions
   - New **Source column** on the leads table with colored badges (WhatsApp / WA Funnel / Interakt / Website / GSC Search / Google Maps / IndiaMART)
   - **Source filter dropdown** added to existing filters
   - Lead detail drawer shows GSC-specific metrics (clicks, impressions, CTR, position, country, landing page) when source=gsc_warm
3. **GSC import → leads** — one click fetches top 50 search queries from last 28 days, inserts each as a Hot/Warm/Cold lead with:
   - `source: "gsc_warm"`
   - `score_value = clicks × 8 + (30 - position) + ctr × 200` (clipped 0-100)
   - Dedupe by (source, query) so re-runs update in place
4. **Backend `/api/admin/leads` now supports `source` query param**
5. **One-time setup required from user**: create OAuth client in Google Cloud Console + paste `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` into `backend/.env`

## Recent Changes (Apr 19, 2026 — Market Intelligence Phase 1 + Prospects Foundation)
1. **Google Trends dashboard** at `/admin/market-intelligence` (`AdminMarketIntelligence.jsx`)
   - 7 keyword presets (Default + 6 Meril divisions) + custom keyword input (max 5)
   - 4 timeframes (30d / 90d / 12m / 5y), 6 geo filters (IN + 5 top states)
   - Interest Over Time sparklines (5 colored lines)
   - Top Regions list (Telangana highlighted with star when in top 10)
   - Related Queries (Rising + Top) with rate-limit-aware empty state
   - 24h cache in `market_intelligence` collection → cheap re-queries
2. **New backend services**
   - `services/market_intelligence.py` — `trendspy` library (pytrends replacement, urllib3 2.x compatible)
   - `routes/intelligence.py` — `/api/admin/intelligence/trends`, `/trends/division/{division}`, `/keywords`
3. **Prospects CRM foundation** (started before user pivoted to search-intent)
   - `services/apify.py` + `routes/prospects.py` — Apify Google Maps Scraper integration with cost guardrails
   - `prospects_col` + `apify_runs_col` MongoDB collections
   - Endpoints: `/api/admin/prospects` (list/filter), `/stats`, `/scrape`, `/runs/{id}`, `/export.csv`, `/bulk-update`
   - **NOT YET EXPOSED** in admin UI (pivoted to search-intent approach per user feedback)
4. **WhatsApp webhook fix** — Interakt delivers interactive list/button replies as **JSON string in message body** (`{"type":"list_reply","list_reply":{"id":"div:..."}}`), not a structured `interactive` field. Parser updated to handle both shapes so interactive funnel replies route correctly.
5. **Webhook URL guidance documented** — the production Next.js site (`www.agileortho.in`) has no backend; webhooks must point to the deployed backend (`jointsmart.emergent.host` when deployed) or the current preview URL for dev testing.

## Recent Changes (Apr 19, 2026 — Interactive Funnel Fix, live-verified)
- **BUG FIX**: Interakt API was rejecting the interactive payload because I used `type: "Interactive"`. Correct type names are `"InteractiveList"` and `"InteractiveButton"` (separate types, revealed via Interakt's own error response).
- **Schema fix**: The WhatsApp Cloud API interactive block must be wrapped inside `data.message`, not `data` directly.
- **Live-verified**: `/api/admin/whatsapp/funnel-test-interactive` now passes Interakt validation — only blocker is the 24h session window (recipient must have messaged the business number in last 24h).
- Default mode switched back to `interactive`.
- Admin config endpoint now accurately reports `interactive_supported: true` with the session-window note.

## Recent Changes (Apr 19, 2026 — Interactive Funnel Upgrade, iteration_67)
1. **WhatsApp Funnel now supports native Interactive List + Reply Button UI** via Interakt session messages
   - `send_whatsapp_interactive_list()` and `send_whatsapp_interactive_buttons()` hit the same `/v1/public/message/` endpoint with `type: "Interactive"` (verified correct casing)
   - `try_handle_funnel()` now accepts `mode="text"|"interactive"` and returns structured payload dicts (`type: "text" | "interactive_list" | "interactive_buttons"`)
   - Welcome menu renders as a native list with 10 clinical division rows + "Talk to specialist"; product picker as native list of 3 products; product detail as 3 reply buttons (Bulk quote, Get brochure, Talk to agent)
   - Graceful fallback: if Interakt API returns error (e.g., session window expired), the funnel auto-sends plain text
2. **Inbound webhook parses interactive replies** — `interactive.list_reply.id` and `interactive.button_reply.id` are encoded as message text (`div:Trauma`, `prod:<slug>`, `act:quote`) so the funnel engine routes them identically to typed replies
3. **Runtime mode toggle** persisted in `app_config` collection + loaded on startup
4. **New admin endpoints** — `/api/admin/whatsapp/funnel-config` (GET/POST), `/funnel-test-interactive`
5. **Admin UI upgrades** (`AdminWhatsAppFunnel.jsx`)
   - Text ↔ Interactive mode toggle at top of page
   - Simulator has mode dropdown + rich preview: `SimReplyPreview` component renders interactive_list as bulleted rows with #id tokens + button label; interactive_buttons as 3 disabled pill buttons (visual preview of what recipient will see)
   - "Send Live Interactive Test" panel for real-phone QA
6. Tests: 11/11 backend pytest + 100% frontend coverage (iteration_67)

## Recent Changes (Apr 19, 2026 — WhatsApp Deep-links on Public Site)
1. **Pre-filled WhatsApp CTAs on every product card** — `/app/next-app/components/WhatsAppCTA.jsx` (new reusable client component)
   - `buildWhatsAppLink()` — generates `wa.me/{phone}?text=...` with product name, brand, slug ref
   - `<WhatsAppCTA>` — primary pill button for product detail hero (replaces static "Request Quote")
   - `<WhatsAppIconButton>` — compact pill for listing cards + KG recommendation cards (stopPropagation on click)
2. **Product detail page** (`/app/next-app/app/catalog/products/[slug]/page.jsx`)
   - Hero CTA now reads "Ask about {Product Name}" with pre-filled message
   - Must-buy and Bundle recommendation cards each get a WhatsApp pill
3. **Division listing page** (`/app/next-app/app/catalog/[divisionSlug]/page.jsx`) — every product card has a WhatsApp pill under the name
4. Pre-filled message format: `Hi Agile Ortho, I'd like a quote for *{Product Name}*. Brand: {Brand}. (ref: {slug}) Please share availability & bulk pricing.` — this keyword triggers the funnel engine to jump the user straight into that product/division
5. Next.js build verified: all 810 product pages + 13 division pages regenerated cleanly

## Recent Changes (Apr 19, 2026 — WhatsApp Funnel, iteration_66)
1. **Fully automated WhatsApp Conversational Funnel** — `/app/backend/services/whatsapp_funnel.py`
   - State machine: `root → division_picker → product_picker → product_detail → quote|brochure|agent`
   - On any first inbound message, bot auto-replies with welcome menu listing 13 divisions
   - Numeric replies 1-13 pick a division → bot sends top 3 products (A/B/C)
   - Letter A/B/C picks product → bot sends specs + 3 CTAs (1=quote, 2=brochure, 3=agent)
   - Quote request auto-upgrades lead to `Hot` score 80, `inquiry_type=Bulk Quote`, `source=whatsapp_funnel`
   - Keyword detection — `trauma`, `plate`, `knee`, `acl`, etc. jump straight to matching division
   - Text-based (not Interakt templates) → zero manual setup, works out of the box
   - Graceful fallback to existing AI bot when user strays off-script
2. **3 new admin endpoints** — `/api/admin/whatsapp/funnel-analytics`, `/funnel-simulate`, `/funnel-reset`
3. **New admin page** `/admin/whatsapp-funnel` (`AdminWhatsAppFunnel.jsx`) with:
   - Conversion funnel bars (Started → Division → Product → Quote) with drop-off %
   - Per-division pick counts
   - Live simulator (dry-run a conversation without sending WhatsApp)
   - Recent 25 funnel events stream with from→to transitions
4. Sidebar link "WA Funnel" added; routes registered
5. Tests: 10/10 backend pytest + 100% frontend coverage (iteration_66)

## Recent Changes (Apr 19, 2026 — Admin Enhancements, iteration_65)
1. **Dashboard KPI refresh + Knowledge Graph card** — `/app/frontend/src/pages/AdminDashboard.jsx`
   - New 4-KPI row: Leads Today, Last 7 Days, Last 30 Days, Review Pending
   - Auto-refresh every 60s + manual Refresh button
   - Clickable Knowledge Graph summary card (edges + coverage bar) linking to `/admin/knowledge-graph`
2. **New Knowledge Graph admin page** — `/app/frontend/src/pages/AdminKnowledgeGraph.jsx`
   - Stat cards (Total Edges, REQUIRES, BUNDLE, Products Covered), catalog coverage progress bar
   - Top Cross-Sell Hubs list (top products by incoming recommendation count)
   - "Rebuild Graph" (re-mines all relationships) + "Ping IndexNow" one-click actions
   - Registered at `/admin/knowledge-graph`; sidebar nav updated
3. **Lead Scoring visibility** — `/app/frontend/src/pages/AdminLeads.jsx` + backend
   - New `explain_lead_score(lead)` helper in `helpers.py` returns `[{points, label}]`
   - `/api/admin/leads`, `/api/admin/leads/{id}` (GET & PUT) now include `score_reasoning`
   - Drawer shows "Why this score?" breakdown with point contributions
   - Table now shows numeric score value alongside the Hot/Warm/Cold badge
4. **Enhanced `/api/admin/stats`** — added `leads_today`, `leads_7d`, `leads_30d`, `review_pending`, and inline `knowledge_graph` block
5. Tests: 11/11 backend pytest + 100% frontend coverage (iteration_65)

## Recent Changes (Apr 19, 2026)
1. **Admin split from public website** — `/app/frontend` (React CRA) is now admin-only
   - Deleted 15 public pages/components (Home, Catalog, Products, ProductDetail, Districts, About, Contact, Chat, ChatWidget, CookieConsent, SEO, SiteHeader, SiteFooter, Layout, PageTransition, VisitorContext, lib/districts, lib/constants, AdminBulkUpload)
   - Root `/` now redirects to `/admin/login`; 404 page shows admin-only message + link to agileortho.in
   - Sidebar header links to public site (opens in new tab)
   - `noindex, nofollow, noarchive` robots meta tag on admin HTML
   - Page title: "Agile Ortho — Admin Console"
   - All 8 admin nav items + logout working; 14/14 backend + 11/11 frontend tests passed (iteration_64.json)
2. **ChatWidget ported to Next.js** at `/app/next-app/components/ChatWidget.jsx`
   - Connects to existing backend `/api/chatbot/query`, `/api/chatbot/suggestions`, `/api/chatbot/history/{session_id}`
   - Persistent session_id in localStorage; auto-loads history on reopen
   - Beautiful floating panel (desktop FAB + full-height mobile drawer), auto-scroll, suggestion chips, WhatsApp handoff
   - Mounted in root layout so it appears on every public page
   - Tested end-to-end: real AI responses with deep links into the SSG catalog
3. **Full public site ported to Next.js (`/app/next-app`)** — 857 pre-rendered pages total

## Recent Changes (Apr 17, 2026)
   - Home, Catalog, About, Contact (server-rendered, ISR 1h)
   - **13 division pages** (`/catalog/[divisionSlug]`) with category chips + product grid (SSG)
   - **810 product pages** with Surgical Decision Engine (SSG)
   - **33 district pages** (`/districts/[districtSlug]`) with local SEO (LocalBusiness JSON-LD), hospital lists, medical focus links (SSG)
   - Districts index, catalog search, contact form wired to `/api/leads`
   - Sitemap: 861 URLs indexing every page
   - All pages use site-wide SiteHeader + SiteFooter matching React CRA pixel-for-pixel
   - Build verified locally: `yarn build` → 857 pages in ~20s, all routes 200

## Recent Changes (Apr 17, 2026)
1. **Next.js/Vercel POC shipped** at `/app/next-app` (parallel to existing React CRA)
   - Next.js 16 app router, 810 catalog products pre-rendered as static HTML (`generateStaticParams`)
   - ISR revalidate every 1h, per-product SEO metadata + JSON-LD Product schema
   - Surgical Decision Engine (KG recommendations) embedded on every product page
   - Dynamic `sitemap.xml` (811 URLs) and `robots.txt`
   - Build verified: `yarn build` produces 810 static HTML pages in ~15s
   - Deploy-ready: Vercel project needs `NEXT_PUBLIC_BACKEND_URL` + `BACKEND_URL` env vars
   - Admin dashboard stays on React CRA for now (full migration is session 2)
2. **Product Knowledge Graph Phase 1 shipped** — Mining engine + API + frontend widget
   - `product_relationships` MongoDB collection (5,924 edges: 672 REQUIRES + 5,252 BUNDLE)
   - 443 of 874 live products covered (50.7%)
   - REQUIRES rule: plate↔screw diameter matching with VALID_DIAMETERS whitelist (1.5mm-7.3mm) and BRAND_SCREW_MAP for cross-brand compatibility
   - BUNDLE rule: same product_family (0.90) + same brand_system+implant_class (0.85)
   - REORDER rule explicitly skipped (user has separate deployment for that)
2. **New API endpoints**: `/api/products/{slug}/recommendations`, `/api/admin/knowledge-graph/stats`, `/api/admin/knowledge-graph/rebuild`
3. **Frontend**: "Surgical Decision Engine" section on product detail page — "Required Together" (gold) + "Complete the System" (teal) bucket grids with confidence badges and reason labels
4. All 13 backend tests passed (iteration_63.json)

## Recent Changes (Mar 30, 2026)
1. Interakt Contact Sync: Pull contacts from Interakt Customer API into CRM (1261 contacts synced)
2. Bot reply fix: Reduced from 4 messages to 1 contextual AI reply
3. Cookie consent banner hidden on admin pages
4. All dashboard functionalities verified (100% pass rate)

## Code Quality Fixes Applied (Mar 30, 2026)
### Critical
- **XSS Fix**: Added DOMPurify sanitization to all 3 `dangerouslySetInnerHTML` instances (Chat.jsx, ChatWidget.jsx, AdminWhatsApp.jsx)
- **Circular Import Fix**: Extracted shared `send_whatsapp_message` into `/backend/services/__init__.py` — automation.py no longer imports from whatsapp.py
- **Hardcoded Secrets**: Moved JWT fallback secret to env var pattern in helpers.py; test files use `os.environ.get()` 
- **Mutable Default Arguments**: Fixed 4 instances (`body: dict = {}` → `body: dict = None` + `body = body or {}`) in bulk_upload.py, imports.py, review.py
- **Empty Catch Blocks**: Added error parameters and `console.error()` logging to all 9 catch blocks in AdminWhatsApp.jsx

### Important
- **MD5 → SHA256**: Replaced `hashlib.md5` with `hashlib.sha256` in 4 archived scripts
- **Identity Checks**: Fixed `is True` → `== True` in test files

## Prioritized Backlog

### P0
- Product Knowledge Graph Phase 2 (CRM integration, lead-based recommendations using order history) — blocked on Order Log feature
- Order Log feature (manual order entry in CRM) — unlocks Phase 2+3

### P1
- Meta Pixel ID and Google Ads Conversion ID (BLOCKED - waiting on user)
- Next.js / Vercel frontend migration — **POC complete** (Apr 17 2026): 810 product pages pre-rendered as static HTML in `/app/next-app`. Next step: full migration of remaining 24 pages.
- File 008 processing (BLOCKED - awaiting uncorrupted DOCX)
- Push CRM leads to Interakt timeout fix (background job for 1274+ leads)

### P2
- WhatsApp/Email opt-in consent management
- Consolidate prerender_districts.py with frontend districts.js
- Incremental React hook dependency warnings cleanup
- Split large files (AdminAnalytics.jsx, CatalogProductDetail.jsx)

## Credentials
- Admin Login: `/admin/login` with password `AgileHealth2026admin`
- Interakt API Key: In backend/.env

## Key API Endpoints
- POST /api/admin/login
- GET /api/admin/stats, /api/admin/pipeline, /api/admin/analytics, /api/admin/leads
- GET /api/admin/whatsapp/analytics, /api/admin/whatsapp/conversations
- POST /api/admin/whatsapp/fetch-interakt-contacts (NEW)
- POST /api/admin/whatsapp/sync-interakt-to-crm (NEW)
- POST /api/webhook/whatsapp (Interakt webhook)
- GET /api/geo/territory-penetration, hospital-intelligence, competitive-intelligence
- GET /api/chatbot/telemetry/report
- GET /api/products/{slug}/recommendations (NEW — Knowledge Graph recommendations: must_buy + bundle)
- GET /api/admin/knowledge-graph/stats (NEW — admin)
- POST /api/admin/knowledge-graph/rebuild (NEW — admin re-mine graph)
