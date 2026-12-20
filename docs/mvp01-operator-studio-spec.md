# MVP 01 — Operator Studio — FINALIZED BUILDER INSTRUCTIONS (pinned spec)

Status: authoritative. Source: user's FINALIZED BUILDER INSTRUCTIONS, 2026-12-19.
Implemented in `src/uape_layout/studio/` + `studio_app.py`; machine checks
INV-017..032 run in `scripts/build_release_manifest.py` (via
`uape_layout.studio.checks.run_all`).

## Global objective

The operator configures page geometry, imports content, arranges document
structure, formats headers/footers, reviews marketing/community link
candidates, sets SEO/social/structured/document metadata, previews the
resolved result, and publishes. Configuration must be explicit, visible,
reversible, persisted, audited, and connected to the rendered output. No
hidden defaults. No UI state bypass. No unreviewed links. No template-only
marketing values.

## Non-negotiables

1. Every UI control maps 1:1 to a named state field. State without UI is a
   defect (explicit `no_ui` annotation exempt). UI without state is a defect.
2. UI changes only through the state layer. Save each change to persistent
   state immediately. Reload must restore exact operator configuration.
3. Header/footer formatting must be controllable to full practical range:
   enabled, height, background, border, visibility, per-segment text, tokens,
   links, images, alignment, typography, color, casing, spacing; segments
   add/remove/reorder.
4. All extracted links start as candidates. Operator accepts/rejects per
   marketing/community area. No auto-accept. No auto-merge. No auto-rename.
   No automatic nav entry. Rejection recorded, never silently deleted.
5. Classification deterministic and fetch-free. Signals: extracted href,
   anchor text, rel, position, source_id only. No fuzzy merging. Operator
   reclassification recorded; override wins.
6. Accepted links may feed header/footer link pickers; pickers show accepted
   links only OR allow manual URL with audited operator entry (INV-025).
7. Marketing tab uses link funneling: stage + platform. Community tab uses
   community destinations + platform. Separate operator decisions.
8. SEO: search title/description/canonical/robots/lang; Open Graph; Twitter
   card; JSON-LD type/author/publisher/dates/mainEntity/language; PDF/HTML
   doc metadata. Validations at authoring time; resolved values in previews.
9. Fallback chain §9 recorded, never silent.
10. Publish state backend-owned. Studio exposes export + target enable +
    retry only. Preview read-only. Audit excludes wall-clock.
11. Determinism mandatory. Same state → same rendered output and metadata.
12. Release gate must machine-check every invariant of this instruction.
13. No UX, PR #17, PR #18, renderer registry, admission gate, stable channel,
    arena fence, license policy, or wheel base architecture changes without
    explicit instruction.

## Ten tabs (order fixed)

1 Page Setup · 2 Import · 3 Arrange · 4 Header · 5 Footer · 6 Marketing ·
7 Community · 8 SEO & Metadata · 9 Preview · 10 Publish.

### 1 Page Setup
paper/orientation; margins top/bottom/left/right (+link); bleed
top/bottom/inside/outside; columns; facing pages; page-number style+start;
template selection; typography font/size/line-height/language. READ-ONLY SVG
page diagram (geometry computed from paper/orientation/margins/bleed —
refreshes on every change). Reset writes audit record with operator reason.

### 2 Import
file picker; content kind = open string (never hard-coded category);
dedupe_policy; collision_policy namespace|hash-suffix|literal-suffix; link
extraction enable + scheme list; run button; read-only validation + collision
reports; accept-all/reject-all controls; progress. Import run bridges to
PR #16 import-integrity + PR #17 extraction.

### 3 Arrange
TOC depth/placement/label/visibility; nav enable/placement; link-candidate
table (accept/reject/reorder); duplicate-resolution table (read-only,
recorded); tab-field editor; per-element finalization; reset.

### 4 Header / 5 Footer (identical surface)
enabled; height; ascent/descent; background color; border style/width/color;
visibility (first-page-only + all/odd/even). Segments (list editor —
add/remove/reorder): text; tokens page/date/title/author/section/brand; link
(accepted-picker + manual URL audited; target); image path + width; align;
font family/size/weight/style; color; uppercase; letter_spacing. Live SVG
strip. Reset with audited reason.

### 6 Marketing Funneling
Candidate table (source, anchor text, href, classification hint, state):
accept/reject/reorder; funnel_stage capture|lead|intent|carry; platform_hint
X/LinkedIn/Facebook/Instagram/TikTok/YouTube/Pinterest/other; UTM builder
(source/medium/campaign/content) + final-URL preview; manual link add;
accepted-links summary; one-clear-action advisory if >1 lead accepted; reset.

### 7 Community Building
Candidate table; accept/reject/reorder; platform
Discord/Telegram/WhatsApp/YouTube/Newsletter/Forum/Events/Other; icon;
label; coverage summary; manual add; accepted summary; reset.

### 8 SEO & Metadata (four panels; per-panel audited reset)
A Search: title (warn >60, block >70); description (warn >160); keywords
(warn >10); canonical URL (syntax + reject `? # & % =`); robots index/follow;
lang; author; publisher; SERP preview. B Social: og title/description/image/
image_alt/url/type article|website|profile; twitter card
summary|summary_large_image, site/creator handles (@), title/description/
image; social card preview. C Structured Data: type
Article|BlogPosting|NewsArticle|WebPage; author name+url; publisher
name+logo; date_published ≤ date_modified (ISO, explicit); main_entity;
in_language; word_count (computed, read-only); JSON-LD preview. D Document
Metadata: title; authors[]; description; keywords[]; date (EXPLICIT — never
auto); rights; identifier; creator "UAPE Studio"; producer (read-only);
pdfa; summary.

### 9 Preview (READ-ONLY)
compile; view_mode thumbnails|single|continuous; zoom 0.5–2.0; page nav;
audit status; diagnostics; degraded banner; SERP + social previews of
RESOLVED values; live compiled PDF of resolved state; header/footer SVG.

### 10 Publish
export_format pdf|pdfa-2u|html; export → ExportRun + evidence panel
(idempotency key, artifact hash, resolved metadata, fallback records);
metadata readiness; target toggles (platform/account/enabled); read-only
target state draft|ready|submitting|published|rejected|uncertain; retry ONLY
when uncertain + re-query confirms non-receipt; missed_run_policy
skip|catch-up-all|coalesce-latest. State backend-owned.

## State schema (§7) — persisted document

`schema_version 1.0.0`; sections: template/page/typography/import/arrange/
header/footer/marketing/community/seo/social/schema/doc_meta/preview/
publish/audit. Implemented as `StudioState` in
`src/uape_layout/studio/state.py` (aliases keep spec names: `import` ↔
`import_`, `schema` section). Defaults exactly as specified: page a4
portrait margins 2.5/2.5/2/2cm bleed 0 columns 1 numbering arabic start 1;
typography Liberation Sans 11pt 1.4 en; header 1.2cm ascent .5 enabled;
footer 1cm descent .5 enabled; arrange.toc depth 3 front "Contents";
arrange.nav enabled sidebar; import kind "current-affairs", dedupe report,
collision namespace, schemes http/https/mailto/tel. Segment {id, text,
tokens, link{href,target}, image{path,width}, align, font{family,size,
weight,style}, color, uppercase, letter_spacing}. Every control binds to
exactly one state path or declares `no_ui` with reason.

Audit: sequence-ordered ControlChange {sequence, tab, control, path, before,
after, actor, reason?}. No wall-clock timestamps in the deterministic state
layer.

## Control registry (§8) — `studio/controls.py`

`Control(control_id, tab, path, kind, default, options, unit, validation,
help)`; `CONTROLS` (174 controls); `NO_UI` exemptions (schema_version,
audit.*, import.classification.rules_version, legacy page.header/footer.*);
`check_control_coverage()` = INV-018 machine check (no orphan controls, no
orphan fields; duplicates raise).

## Link spine (mandatory)

PR #17 extraction (allowlist, sanitize, never fetch, all links candidates) →
deterministic classification (INV-023) → marketing|community|informational
(unclassified → informational; operator reclassify recorded; override wins)
→ Tabs 6/7 operator gate → AcceptedLinkRegistry → header/footer picker
(accepted-only | manual-URL-audited, INV-025) → Typst/HTML emission.

Signals (frozen ruleset v1.0.0): domains (subscribe./newsletter./checkout./
shop./affiliate./ref= | discord.gg/t.me/wa.me/chat.whatsapp.com/youtube.com/@/
forum./events. | wikipedia./.gov/.edu); anchor ("subscribe/buy/offer/discount/
sign up" | "join/community/discord/telegram/whatsapp/channel/forum" |
"source/reference/read more/citation"); rel (sponsored→marketing,
ugc→community, nofollow→informational); position (in-content-cta→marketing,
footer-community→community, inline→informational); params (utm_*/ref=→
marketing, invite=→community).

## Fallback chain (§9) — recorded FallbackRecord {field, source, value}

seo.title→document title; seo.description→excerpt; seo.canonical_url→
current URL; og.title→seo.title→document; og.description→seo.description→
excerpt; og.image→default social image; og.url→canonical; twitter.*→og.*;
schema.headline→seo.title; schema.description→seo.description;
schema.image→og.image; schema.author.name→seo.author; schema.publisher.name→
seo.publisher→template; schema.main_entity→canonical; schema.in_language→
seo.lang→typography.lang; schema.keywords→seo.keywords;
doc_meta.{title,authors,description,keywords}→seo.*→document;
doc_meta.rights→template. Every fallback writes a FallbackRecord (INV-028).
date_published ≤ date_modified enforced; date explicit only (reproducible
PDFs).

## Metadata emission (§10)

Typst `#set document(...)` from resolved values; HTML export emits ALL meta
tags from resolved values (canonical/robots/OG/Twitter/JSON-LD); every
emitted field traces to a state path or recorded fallback (INV-031).

## Invariants — machine-checked in the release gate

INV-017 UI state == persisted state (reload restores every control) ·
INV-018 registry ↔ schema 1:1 (no orphans either way) · INV-019 deterministic
effect (same state → same hash; no wall-clock input) · INV-020 every action
audited {sequence, tab, control, before, after} · INV-021 no hidden defaults
(registry defaults == schema defaults; reset = audited reason) · INV-022
header/footer pin-to-pin (all formatting dimensions bound + deterministic
render) · INV-023 classification deterministic + fetch-free (signals-only;
similarity never classifies) · INV-024 candidates operator-gated (rejection
recorded, never deleted) · INV-025 picker accepted-only | manual-audited ·
INV-026 no hidden content in rendered header/footer (render-trace) ·
INV-027 authoring-time SEO validation (thresholds above) · INV-028 fallback
chain recorded · INV-029 OG 4-tag minimum + Twitter 6-tag pattern +
JSON-LD structural · INV-030 doc_meta↔seo sync (no unexplained divergence) ·
INV-031 no hidden metadata (every tag traces to state path/fallback) ·
INV-032 preview == resolved output. UNCHANGED forever-conditions:
INV-001..010 (compiler imports clean, notice completeness, GLPK absence,
degraded≠clean, arena default-off, no-silent-deletion, candidate-state
mandatory, extraction never fetches, canonical IDs deterministic,
operator finalization persists).

## Fixed build decisions (do not re-litigate)

- Framework: NiceGUI (MIT — verified via PyPI License-Expression, pinned
  4.2.0) for the studio tooling only; it must NOT become a wheel base
  dependency. Runtime fallback: Flet, only if NiceGUI licensing fails.
- PDF preview: live compile via the installed typst binding at runtime;
  SVG via `ui.image` fallback with degraded banner.
- Backend integration: `OperatorStateAdapter {load_state, save_state, derive,
  list_candidates, list_collisions, list_tabs, classify_link}` bridges the
  PR #16/#17/#19 modules. Studio modules import only stdlib + pydantic +
  existing pure state layers.
- May add pure-Python UI/state files. MUST NOT change: wheel license set,
  shapely policy, ortools policy, renderer registry schema, admission
  harness contract, wheel base architecture, existing invariants, or any
  backend module outside the adapter. Blocking need → STOP.

## Phase plan (execute in order; stop at blocker)

S0 toolchain + MIT verify (DONE) · S1 shell + 10 tabs + state + adapter ·
S2–S8 tabs Page→Community · S9–S12 SEO A–D · S13 Preview · S14 Publish ·
S15 invariant verification + full suite + FDE report + merge (NOT deferrable).

## Release evidence (FDE report order)

Release verdict → per-tab status → registry/state changes → evidence →
security → dependencies → blockers → INV-017..032 status → migration plan.
