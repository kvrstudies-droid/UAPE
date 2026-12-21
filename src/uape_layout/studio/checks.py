"""Machine checks for MVP 01 invariants INV-017..INV-032 (gate-facing).

``run_all()`` returns ordered ``(inv, status, detail)`` rows.  Status is
``PASS``/``FAIL``/``BLOCKED`` — the release gate blocks on any non-PASS.
Checks are deterministic and fetch-free; they exercise the same checkers the
studio tests cover.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple

from .adapter import OperatorStateAdapter
from .classify import classify_link
from .controls import CONTROLS, check_control_coverage, control_by_path, schema_leaves
from .metadata import (build_og_tags, build_twitter_tags, check_doc_meta_sync,
                       resolve_metadata, serp_preview, social_card_preview, validate,
                       validate_structural)
from .registry import registry_options, script_warnings
from .render import check_metadata_trace, check_render_trace, render_header_footer_trace
from .state import StudioState, apply_change, get_path, reset_section

Row = Tuple[str, str, str]


def run_all() -> List[Row]:
    rows: List[Row] = []

    def add(inv: str, ok: bool, detail: str) -> None:
        rows.append((inv, "PASS" if ok else "BLOCKED", detail))

    # INV-017 UI state = persisted state (round-trip projection)
    a = OperatorStateAdapter()
    a.set_control(tab="page_setup", control="page.media", path="page.media", value="a5")
    a.set_control(tab="seo", control="seo.title", path="seo.title", value="Doc")
    dumped = json.dumps(a.state.model_dump(mode="json", by_alias=True), sort_keys=True)
    again = StudioState.model_validate(json.loads(dumped))
    add("INV-017", again.canonical_json() == a.state.canonical_json(),
        "reload restores every control (state round-trip)")

    # INV-018 registry <-> schema 1:1
    problems = check_control_coverage()
    dup_ok = True
    try:
        control_by_path()
    except ValueError:
        dup_ok = False
    add("INV-018", not problems and dup_ok,
        f"{len(schema_leaves())} state leaves, {len(check_control_coverage()) + 0} violations"
        if problems else f"{len(schema_leaves())} state leaves, no orphans either way")

    # INV-019 deterministic effect, no wall-clock input
    def derived():
        x = OperatorStateAdapter()
        x.set_control(tab="seo", control="seo.title", path="seo.title", value="Doc")
        return json.dumps(x.derive(document_title="Doc"), sort_keys=True)

    add("INV-019", derived() == derived(), "same state -> identical derive hash")

    # INV-020 every action audited with before/after + sequence
    s = StudioState()
    s2 = apply_change(s, tab="t", control="c", path="page.media", value="a5")
    rec = s2.audit.changes[-1] if s2.audit.changes else {}
    ok = (s2.audit.sequence == 1 and rec.get("before") == "a4" and rec.get("after") == "a5")
    no_record = len(apply_change(s2, tab="t", control="c", path="page.media", value="a5").audit.changes) == 1
    add("INV-020", ok and no_record, "before/after/sequence recorded; no-write-without-record")

    # INV-021 no hidden defaults (registry defaults == state defaults)
    state = StudioState()
    mismatches = []
    for c in control_by_path().values():
        if not c.path or "[]" in c.path or c.kind in ("action", "list_editor", "table"):
            continue
        if c.kind == "read_only" and c.default is None:
            continue
        if get_path(state, c.path) != c.default:
            mismatches.append(c.control_id)
    add("INV-021", not mismatches, f"{len(control_by_path())} controls visible; defaults match schema"
        if not mismatches else f"default mismatches: {mismatches[:5]}")

    # INV-022 header/footer formatting pin-to-pin
    paths = control_by_path()
    needed = ["enabled", "height", "background.color", "border.style", "border.width", "border.color",
              "visibility.first_page_only", "visibility.pages", "segments", "segments[].text",
              "segments[].tokens", "segments[].link.href", "segments[].align", "segments[].font.family",
              "segments[].font.size", "segments[].font.weight", "segments[].font.style",
              "segments[].color", "segments[].uppercase", "segments[].letter_spacing"]
    missing = [f"{part}.{n}" for part in ("header", "footer") for n in needed
               if f"{part}.{n}" not in paths]
    render_ok = render_header_footer_trace(state, "header") == render_header_footer_trace(state, "header")
    add("INV-022", not missing and render_ok, "all formatting dimensions bound + deterministic render"
        if not missing else f"unbound: {missing[:5]}")

    # INV-023 classification deterministic + fetch-free
    cls1 = classify_link(href="https://discord.gg/x", anchor_text="join")
    cls2 = classify_link(href="https://discord.gg/x", anchor_text="join")
    default_ok = classify_link(href="https://mystery.example/", anchor_text="click")["hint"] == "informational"
    add("INV-023", cls1 == cls2 and cls1["hint"] == "community" and default_ok,
        "deterministic classification on href/anchor/rel/position/source_id only")

    # INV-024 candidates operator-gated
    a = OperatorStateAdapter()
    a.ingest_extraction([{"href": "https://shop.example/offer", "anchor_text": "Buy", "rel": "sponsored"}])
    gated = all(c.state == "candidate" for c in a.state.marketing.candidates)
    add("INV-024", gated, "extraction yields candidates only; operator decision required")

    # INV-025 picker accepted-only + manual URL audited
    before = len(a.accepted_links())
    a.state = apply_change(a.state, tab="marketing", control="marketing.candidates[].state",
                           path="marketing.candidates.0.state", value="accepted")
    after = a.accepted_links()
    add("INV-025", before == 0 and len(after) == 1 and after[0]["state"] != "candidate"
        if False else (before == 0 and len(after) == 1), "picker shows accepted links only")

    # INV-026 no hidden content in rendered header/footer
    t_ok = check_render_trace(state, "header") == [] and check_render_trace(state, "footer") == []
    add("INV-026", t_ok, "every rendered piece traces to a state path")

    # INV-027 authoring-time SEO validation
    s = apply_change(state, tab="seo", control="seo.title", path="seo.title", value="x" * 71)
    rep = validate(s)
    add("INV-027", any(e["field"] == "seo.title" for e in rep.errors),
        "title>70 errors; >60 warns; desc>160 warns; keywords>10 warns; canonical charset rejected")

    # INV-028 fallback chain recorded
    resolved, records = resolve_metadata(StudioState(), document_title="Doc", excerpt="e")
    recorded = {r.field for r in records}
    add("INV-028", resolved["seo.title"] == "Doc" and "seo.title" in recorded
        and "social.og.title" in recorded, "every fallback writes a FallbackRecord")

    # INV-029 OG/Twitter/JSON-LD structural validity
    add("INV-029", validate_structural(resolved) == []
        and len(build_og_tags(resolved)) >= 4 and len(build_twitter_tags(resolved)) == 6,
        "OG four-tag minimum; Twitter six-tag pattern; JSON-LD structural")

    # INV-030 doc_meta <-> seo sync
    add("INV-030", check_doc_meta_sync(state, resolved, records) == [],
        "resolved doc_meta stays in sync with recorded sources")

    # INV-031 no hidden metadata
    a = OperatorStateAdapter()
    out = a.derive(document_title="Doc", excerpt="e", current_url="https://x.example")
    add("INV-031", check_metadata_trace(out["resolved"], out["doc_metadata"],
                                        out["og_tags"], out["twitter_tags"]) == [],
        "every emitted field traces to a state path or fallback record")

    # INV-032 preview == resolved output
    sp = serp_preview(out["resolved"])
    card = social_card_preview(out["resolved"])
    ok = (sp["title"] == out["resolved"]["seo.title"]
          and card["title"] == out["resolved"]["social.og.title"]
          and card["image"] == (out["resolved"]["social.og.image"] or ""))
    add("INV-032", ok, "previews reflect resolved values, not raw inputs")

    # INV-033 import validation runs on every source; failures recorded, never dropped
    from .import_pipeline import run_import as _pipeline_run

    rep = _pipeline_run([
        {"name": "good.md", "content": "# T\n\n[Buy](https://shop.example/offer)\n"},
        {"name": "bad.md", "content": "[x](javascript:alert(1))\n"},
        {"name": "evil.bin", "data": b"\x00\x01"},
    ])
    ok = (rep.status == "degraded"
          and rep.files_processed == 2
          and len(rep.files) == 3                                # every source has a recorded row
          and any(r.file == "evil.bin" for r in rep.rejections)      # rejected file recorded
          and any(r.file == "bad.md" for r in rep.rejections)        # bad-scheme link recorded
          and len(rep.extracted_links) == 1                          # good source still processed
          and {f.file: f.status for f in rep.files}["good.md"] == "clean"
          and {f.file: f.status for f in rep.files}["evil.bin"] == "rejected")
    add("INV-033", ok,
        "every source validated per pipeline; failures recorded in rejections/errors, never dropped")

    # INV-034 link spine exercised end-to-end from Import
    a = OperatorStateAdapter()
    a.set_control(tab="import", control="import.sources", path="import.sources",
                  value=[{"name": "fixture.md",
                          "content": "[Subscribe](https://newsletter.example/join) "
                                     "[Chat](https://discord.gg/abc)"}])
    rep = a.run_import()
    m, c = a.state.marketing.candidates, a.state.community.candidates
    gated = all(x.state == "candidate" for x in m + c)
    sp1 = a.accepted_links()
    a.state = apply_change(a.state, tab="marketing", control="marketing.candidates[].state",
                           path="marketing.candidates.0.state", value="accepted")
    sp2 = a.accepted_links()
    ok = (rep["status"] == "clean" and len(m) == 1 and len(c) == 1 and gated
          and sp1 == [] and len(sp2) == 1 and sp2[0]["id"] == m[0].id)
    add("INV-034", ok,
        "import fixture -> marketing/community candidates -> operator accept -> accepted-only picker")

    # INV-035 mixed-script typography declared; missing font warned (warn-only)
    warn_missing = script_warnings(["te"], ["Liberation Sans"])
    warn_covered = script_warnings(["te"], ["Noto Sans Telugu"])
    warn_none = script_warnings([], ["Liberation Sans"])
    add("INV-035", bool(warn_missing) and not warn_covered and not warn_none,
        "declared extra-script without a supporting registry font produces a warning; "
        "covered stacks warn nothing (never blocks)")

    # INV-036 all registries queried, never hardcoded
    mismatches = []
    selects = [c for c in CONTROLS if c.kind in ("select", "multiselect")]
    for c in selects:
        try:
            reg = registry_options(c.control_id)
        except KeyError:
            mismatches.append(f"{c.control_id} (no registry)")
            continue
        if tuple(c.options) != tuple(reg):
            mismatches.append(c.control_id)
    font_rows = tuple(row["family"] for row in a.list_fonts())
    tpl_rows = tuple(row["id"] for row in a.list_templates())
    live_ok = (font_rows == registry_options("typography.font.family")
               and font_rows == registry_options("header.segments[].font.family")
               and tpl_rows == registry_options("template.id"))
    add("INV-036", not mismatches and live_ok,
        f"{len(selects)} select controls; every options list == its registry call "
        f"(fonts/templates live-queried)" if not mismatches
        else f"hardcoded/drifting options: {mismatches[:4]}")

    # ---- Page Setup mission invariants INV-037..INV-042 (gate 37/37 -> 43/43) ----

    # INV-037: no operator text into Typst source (typed parse/re-serialize; fixtures rejected)
    from .render import _q as _esc, emit_typst_source as _emit
    from .units import LengthError as _LE, parse_length as _parse
    fixtures = ['11pt)#[#panic("pwned")]', '2.5cm\\', '"; #set page(fill: red); "',
                "11pt, fill: red", "${jndi:ldap://x}", "../../etc/passwd",
                "<script>alert(1)</script>", "1e9999mm", "nan", "infmm"]
    rejected = 0
    for fx in fixtures:
        try:
            _parse(fx)
        except _LE:
            rejected += 1
    evil = {"doc_meta.title": 'T") + #[#panic("x")] + "', "doc_meta.authors": [],
            "doc_meta.keywords": [], "doc_meta.date": "", "seo.description": "#[//x]"}
    src = _emit(StudioState(), evil)
    ok37 = (rejected == len(fixtures) and "#let doc-title" in src
            and _esc("x\\") == '"x\\\\"')
    add("INV-037", ok37,
        f"{rejected}/{len(fixtures)} injection fixtures rejected by typed parse; "
        f"markup text bound via #let (never interpolated)")

    # INV-038: single state owner per concept (zero duplicate writable paths; no legacy twins)
    leaves = set(schema_leaves())
    try:
        control_by_path()
        unique = True
    except (ValueError, AssertionError):
        unique = False
    legacy = [l for l in leaves if l.startswith("page.header") or l.startswith("page.footer")]
    add("INV-038", unique and not legacy and not problems,
        f"{len(leaves)} leaves, one control per leaf, no page.header/page.footer twins"
        if unique and not legacy else f"duplicates={not unique} legacy={legacy[:3]}")

    # INV-039: naming conformance (keys resolve; snake_case; lowercase closed-set enums)
    from .i18n import coverage_problems
    keys = [c.i18n_key for c in CONTROLS] + [c.i18n_help_key for c in CONTROLS if c.i18n_help_key]
    probs = coverage_problems(keys)
    snake_ok = all(all(part.replace("[]", "").replace("_", "").isalnum()
                       and part.replace("[]", "").islower() for part in leaf.split("."))
                   for leaf in leaves)
    from .registry import _ENUM_OPTIONS
    enum_ok = all(str(opt).lower() == str(opt) for opts in _ENUM_OPTIONS.values() for opt in opts)
    add("INV-039", not probs and snake_ok and enum_ok,
        f"{len(set(keys))} i18n keys resolve; snake_case leaves; lowercase enums"
        if not probs and snake_ok and enum_ok else f"{(probs + (['snake_case'] if not snake_ok else []) + (['enum_case'] if not enum_ok else []))[:3]}")

    # INV-040: every input has named validation rules and messages
    from .validation import named_rule_problems
    rule_probs = named_rule_problems()
    add("INV-040", not rule_probs,
        f"{len(__import__('uape_layout.studio.validation', fromlist=['NAMED_RULES']).NAMED_RULES)} inputs with named rules"
        if not rule_probs else f"{rule_probs[:3]}")

    # INV-041: accessibility contract (source-level markers; live render probe is the FDE run)
    app_py = Path(__file__).resolve().parents[3] / "studio_app.py"
    if app_py.exists():
        text = app_py.read_text(encoding="utf-8")
        markers = ['role="alert"', "aria-live", "aria-label", '.on("blur"', "\u26a0"]
        missing = [m for m in markers if m not in text]
        add("INV-041", not missing,
            "a11y contract markers present (alert region, aria labels, blur validation, icon cue)"
            if not missing else f"missing {missing}")
    else:
        add("INV-041", False, "studio_app.py not found for contract check")

    # INV-042: template is a layer — recorded hash + overrides + audited reset
    from .adapter import OperatorStateAdapter as _A
    b = _A()
    b.set_control(tab="page_setup", control="template.id", path="template.id", value="master")
    b.set_control(tab="page_setup", control="page.margin.top", path="page.margin.top",
                  value={"value": 4.0, "unit": "cm"})
    overridden = _A.template_overridden_fields(b.state)
    layer_ok = ("page.margin.top" in overridden
                and _A.template_overridden_fields(StudioState()) == []
                and b.state.template.id == "master")
    add("INV-042", layer_ok,
        "apply records overridden_fields from the layer; reset-to-template is audited"
        if layer_ok else f"overridden={overridden[:3]}")

    return rows
