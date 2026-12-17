"""CWC v1.0.0 conformance suite (contract section 11, ADR-0002).

Every MUST/MUST NOT in contracts/content-wrapping-1.0.0.md has a positive
control (must pass) and a negative control (must fail with the stated code)
in this file. Examples under contracts/examples/ are executed here so the
authoring kit cannot go stale.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict

from uape_layout.content_wrapping import (
    CONTENT_MAX_BYTES,
    EXIT_ACCEPT,
    EXIT_INTERNAL,
    EXIT_QUARANTINE,
    EXIT_REJECT,
    dump_schema,
    main,
    validate_file,
    validate_text,
)
from uape_layout.schema import MathSpan

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "contracts" / "examples"
KIT = REPO / "contracts" / "content-wrapping-authoring-kit.md"
SCHEMA_FILE = REPO / "contracts" / "content-wrapping-1.0.0.schema.json"


def _digest(content: str) -> str:
    try:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()
    except UnicodeEncodeError:
        return "0" * 64


def make_env(content: str, **overrides: Any) -> str:
    """Build a valid envelope JSON text; `content` is digested unless overridden."""
    env: Dict[str, Any] = {
        "contract": "cwc",
        "contract_version": "1.0.0",
        "content_id": "demo-test",
        "content_type": "section",
        "provenance": {
            "author": "external-llm@vendor.example",
            "model": "vendor-model-2026-11",
            "created_at": "2026-12-14T09:30:00Z",
        },
        "content_sha256": _digest(content),
        "review_flags": [],
        "content": content,
    }
    env.update(overrides)
    return json.dumps(env, ensure_ascii=False)


def run(text: str):
    return validate_text(text)


def codes(result: Dict[str, Any]):
    return [e["code"] for e in result["errors"]]


# ---------------------------------------------------------------------------
# Positive controls: known-good payloads MUST be accepted
# ---------------------------------------------------------------------------

def test_valid_minimal_file_accepts() -> None:
    result, code = validate_file(EXAMPLES / "valid-minimal.json")
    assert code == EXIT_ACCEPT, result
    assert result["verdict"] == "accept"
    assert result["errors"] == []
    assert result["body_blocks"] >= 1
    assert len(result["content_sha256"]) == 64


def test_valid_full_file_accepts_with_figure_and_math() -> None:
    result, code = validate_file(EXAMPLES / "valid-full.json")
    assert code == EXIT_ACCEPT, result
    assert result["body_blocks"] >= 4


def test_accepted_content_is_pipeline_compatible() -> None:
    """Contract-accepted body must parse identically under pipeline default policy."""
    from uape_layout.parsers import parse_markdown_to_manifest

    payload = json.loads((EXAMPLES / "valid-full.json").read_text(encoding="utf-8"))
    strict = parse_markdown_to_manifest(payload["content"], figure_policy="strict")
    auto = parse_markdown_to_manifest(payload["content"], figure_policy="auto")
    assert strict.model_dump(mode="json") == auto.model_dump(mode="json")


def test_body_math_preserved_and_typst_literals_accepted() -> None:
    from uape_layout.parsers import parse_markdown_to_manifest

    payload = json.loads((EXAMPLES / "valid-full.json").read_text(encoding="utf-8"))
    manifest = parse_markdown_to_manifest(payload["content"], figure_policy="strict")
    math = [
        s
        for b in manifest.blocks
        for s in getattr(b, "spans", [])
        if isinstance(s, MathSpan)
    ]
    assert any(m.latex == "2x+3=7" for m in math)

    # R-B7 positive control: Typst control sequences stay literal text.
    result, code = run(make_env('Use #eval("1+1") and #set text(fill: red) as prose.\n'))
    assert code == EXIT_ACCEPT, result


def test_quarantine_when_flags_set_and_no_errors() -> None:
    result, code = validate_file(EXAMPLES / "quarantine-flags.json")
    assert code == EXIT_QUARANTINE, result
    assert result["verdict"] == "quarantine"
    assert result["errors"] == []
    assert "uncertain_facts" in json.dumps(result)


def test_errors_dominate_quarantine_flags() -> None:
    """Digest failure + flags => reject (exit 1), never quarantine."""
    text = make_env(
        "Body with a broken digest.\n",
        content_sha256="f" * 64,
        review_flags=["uncertain_facts"],
    )
    result, code = run(text)
    assert code == EXIT_REJECT
    assert result["verdict"] == "reject"
    assert "CW-BND-001" in codes(result)


# ---------------------------------------------------------------------------
# Boundary controls (R-D, R-X): wrapper collisions, framing, encoding
# ---------------------------------------------------------------------------

def test_prose_wrapped_payload_is_boundary_failure() -> None:
    text = "Here is my submission:\n" + make_env("Body.\n")
    result, code = run(text)
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-BND-002"]
    assert result["errors"][0]["stage"] == "boundary"


def test_fenced_json_payload_is_rejected_not_repaired() -> None:
    result, code = validate_file(EXAMPLES / "invalid-cw-bnd-002-fenced.json")
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-BND-002"]


def test_trailing_second_object_is_boundary_failure() -> None:
    result, code = run(make_env("Body.\n") + "{}")
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-BND-002"]


def test_malformed_json_is_schema_failure() -> None:
    result, code = run('{"contract": "cwc",')
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-SCH-001"]
    assert "line" in result["errors"][0] and "column" in result["errors"][0]


def test_empty_payload_rejected() -> None:
    result, code = run("   \n")
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-SCH-001"]


def test_digest_mismatch_rejected() -> None:
    result, code = validate_file(EXAMPLES / "invalid-cw-bnd-001-digest.json")
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-BND-001"]


def test_cr_in_content_rejected() -> None:
    result, code = run(make_env("line one\r\nline two\n"))
    assert code == EXIT_REJECT
    assert "CW-BND-003" in codes(result)


def test_bom_inside_content_rejected() -> None:
    result, code = run(make_env("before﻿after\n"))
    assert code == EXIT_REJECT
    assert "CW-BND-003" in codes(result)


def test_nul_inside_content_rejected() -> None:
    result, code = run(make_env("bad\0char\n"))
    assert code == EXIT_REJECT
    assert "CW-BND-003" in codes(result)


def test_oversize_content_rejected() -> None:
    result, code = run(make_env("a" * (CONTENT_MAX_BYTES + 1)))
    assert code == EXIT_REJECT
    assert "CW-BND-004" in codes(result)


def test_lone_surrogate_rejected_as_encoding_failure() -> None:
    result, code = run(make_env("bad \ud800 surrogate\n"))
    assert code == EXIT_REJECT
    assert "CW-BND-005" in codes(result)


def test_payload_bom_is_deterministic_repair() -> None:
    result, code = run("﻿" + make_env("Body after BOM strip.\n"))
    assert code == EXIT_ACCEPT, result
    assert "bom_stripped" in result["repairs"]


def test_payload_whitespace_is_deterministic_repair() -> None:
    result, code = run("\n\n  " + make_env("Body after trim.\n") + "\n\n")
    assert code == EXIT_ACCEPT, result
    assert "whitespace_trimmed" in result["repairs"]


def test_adversarial_inner_delimiters_do_not_break_envelope() -> None:
    """LatentMD collision vectors live INSIDE content and MUST be inert."""
    tricky = (
        "## Fence collision\n\n"
        "```python\nprint('```')\n```\n\n"
        'Nested-JSON-looking text: {"a": "b"}\n\n'
        'Quote/brace lookalike: "</>" and "}{" and \\u003c-envelope\\u003e\n\n'
        "Telugu: నవంబర్ 2026 — emoji: 🎯 and math $2x+3=7$ and $500.\n"
    )
    result, code = run(make_env(tricky))
    assert code == EXIT_ACCEPT, result
    assert result["errors"] == []


def test_html_close_lookalike_is_content_not_boundary_failure() -> None:
    """R-X1: a </envelope> lookalike cannot break the JSON envelope (no BND
    error); the body lint rejects it as raw HTML (CTT only) — stages separate."""
    result, code = run(make_env("Lookalike: </envelope> in prose.\n"))
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-CTT-001"]
    assert {e["stage"] for e in result["errors"]} == {"content"}


def test_stages_are_reported_separately() -> None:
    """R-X1: boundary and content errors coexist in separate stage records."""
    html = "Before.\n\n<div>x</div>\n\nAfter.\n"
    result, code = run(make_env(html, content_sha256="0" * 64))
    assert code == EXIT_REJECT
    stages = {e["stage"] for e in result["errors"]}
    assert stages == {"boundary", "content"}
    assert "CW-BND-001" in codes(result)
    assert "CW-CTT-001" in codes(result)


# ---------------------------------------------------------------------------
# Schema controls (R-E, R-S)
# ---------------------------------------------------------------------------

def test_extra_envelope_key_rejected() -> None:
    result, code = validate_file(EXAMPLES / "invalid-cw-sch-002-extra-key.json")
    assert code == EXIT_REJECT
    assert "CW-SCH-002" in codes(result)
    assert any(e.get("path") == "/debug" for e in result["errors"])


def test_missing_required_field_rejected() -> None:
    env = json.loads(make_env("Body.\n"))
    del env["content_sha256"]
    result, code = run(json.dumps(env))
    assert code == EXIT_REJECT
    assert "CW-SCH-002" in codes(result)


def test_wrong_contract_const_rejected() -> None:
    result, code = run(make_env("Body.\n", contract="fics"))
    assert code == EXIT_REJECT
    assert "CW-SCH-002" in codes(result)


def test_unsupported_major_version_rejected() -> None:
    result, code = run(make_env("Body.\n", contract_version="2.0.0"))
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-SCH-003"]


def test_unimplemented_minor_version_rejected_fail_closed() -> None:
    result, code = run(make_env("Body.\n", contract_version="1.1.0"))
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-SCH-003"]


def test_duplicate_keys_rejected() -> None:
    text = make_env("Body.\n")
    poisoned = text.replace('{"contract":', '{"contract": "cwc", "contract":', 1)
    result, code = run(poisoned)
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-SCH-004"]


def test_non_finite_constant_rejected() -> None:
    text = make_env("Body.\n").replace('"demo-test"', '"demo-test", "x": NaN', 1)
    result, code = run(text)
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-SCH-004"]


def test_naive_timestamp_rejected() -> None:
    result, code = run(make_env("Body.\n", provenance={
        "author": "a@b.c", "model": "m", "created_at": "2026-12-14T09:30:00",
    }))
    assert code == EXIT_REJECT
    assert any(
        e["code"] == "CW-SCH-002" and e.get("path") == "/provenance/created_at"
        for e in result["errors"]
    )


def test_bad_content_id_pattern_rejected() -> None:
    result, code = run(make_env("Body.\n", content_id="Not A Slug!"))
    assert code == EXIT_REJECT
    assert any(e.get("path") == "/content_id" for e in result["errors"])


def test_bad_content_type_enum_rejected() -> None:
    result, code = run(make_env("Body.\n", content_type="poem"))
    assert code == EXIT_REJECT
    assert "CW-SCH-002" in codes(result)


def test_duplicate_review_flags_rejected() -> None:
    result, code = run(make_env("Body.\n", review_flags=["possible_pii", "possible_pii"]))
    assert code == EXIT_REJECT
    assert any(e.get("path") == "/review_flags" for e in result["errors"])


# ---------------------------------------------------------------------------
# Content controls (R-B): delegation to the ingestion contract
# ---------------------------------------------------------------------------

def test_raw_html_body_rejected_with_coordinates() -> None:
    result, code = validate_file(EXAMPLES / "invalid-cw-ctt-001-html.json")
    assert code == EXIT_REJECT
    err = next(e for e in result["errors"] if e["code"] == "CW-CTT-001")
    assert err["line"] == 3 and err["column"] == 1


def test_container_fence_body_rejected() -> None:
    result, code = run(make_env("Para.\n\n::: callout\nHi.\n:::\n"))
    assert code == EXIT_REJECT
    assert "CW-CTT-001" in codes(result)


def test_unsupported_figure_language_rejected() -> None:
    result, code = run(make_env("Intro.\n\n```mermaid\ngraph TD; A-->B;\n```\n"))
    assert code == EXIT_REJECT
    assert "CW-CTT-002" in codes(result)


def test_invalid_front_matter_yaml_rejected() -> None:
    result, code = run(make_env("---\n: broken: yaml: [\n---\n\nBody.\n"))
    assert code == EXIT_REJECT
    assert codes(result) == ["CW-CTT-003"]


def test_front_matter_hidden_instruction_key_rejected() -> None:
    result, code = validate_file(EXAMPLES / "invalid-cw-ctt-005-frontmatter-key.json")
    assert code == EXIT_REJECT
    assert "CW-CTT-005" in codes(result)
    assert "instructions" in next(
        e["message"] for e in result["errors"] if e["code"] == "CW-CTT-005"
    )


def test_allowlisted_front_matter_accepted() -> None:
    body = '---\ntitle: "OK"\nlanguage_mode: te-IN-strict\n---\n\nReal body.\n'
    result, code = run(make_env(body))
    assert code == EXIT_ACCEPT, result


def test_non_nfc_content_rejected() -> None:
    """R-B8 negative control: decomposed (NFD) text MUST be rejected."""
    import unicodedata

    nfd = unicodedata.normalize("NFD", "café au lait — naïve\n")
    assert unicodedata.normalize("NFC", nfd) != nfd  # fixture really is NFD
    result, code = run(make_env(nfd))
    assert code == EXIT_REJECT
    assert "CW-BND-006" in codes(result)


def test_nfc_content_accepted_and_digest_is_canonical() -> None:
    """R-B8 positive control: NFC input passes; digest is over exact NFC bytes."""
    import unicodedata

    nfc_telugu = "నవంబర్ వార్తలు — café\n"  # NFC by construction
    assert unicodedata.is_normalized("NFC", nfc_telugu)
    result, code = run(make_env(nfc_telugu))
    assert code == EXIT_ACCEPT, result

    # Same visible text in NFD is a different byte string and MUST fail:
    nfd = unicodedata.normalize("NFD", nfc_telugu)
    assert nfd != nfc_telugu
    result, code = run(make_env(nfd))
    assert code == EXIT_REJECT
    assert "CW-BND-006" in codes(result)


def test_rejected_fics_clauses_are_not_implemented() -> None:
    """R-S3 machine control: ADR-0001-rejected clauses must not appear in code/schema."""
    code_and_schema = (
        (REPO / "src" / "uape_layout" / "content_wrapping.py").read_text(encoding="utf-8")
        + SCHEMA_FILE.read_text(encoding="utf-8")
    )
    for forbidden in ("showybox", "in-dexter", "schemdraw", "cetz", "rdkit", "toml"):
        assert forbidden.lower() not in code_and_schema.lower(), forbidden


def test_empty_body_zero_blocks_rejected() -> None:
    result, code = run(make_env(""))
    assert code == EXIT_REJECT
    assert "CW-CTT-004" in codes(result)


def test_front_matter_only_body_zero_blocks_rejected() -> None:
    result, code = run(make_env("---\ntitle: only\n---\n"))
    assert code == EXIT_REJECT
    assert "CW-CTT-004" in codes(result)


# ---------------------------------------------------------------------------
# Schema file, kit drift, determinism, CLI
# ---------------------------------------------------------------------------

def test_traceability_matrix_is_enforced() -> None:
    """R-T1: matrix <-> contract <-> tests <-> validator codes in lockstep.

    Fails if (a) a numbered clause exists in the contract but not the matrix,
    (b) the matrix carries a stale clause, (c) a matrix line reference no
    longer points at its clause, (d) a referenced test does not exist, or
    (e) a negative-control code does not exist in the validator.
    """
    import csv as csv_mod
    import re as re_mod

    matrix_path = REPO / "contracts" / "content-wrapping-1.0.0.traceability.csv"
    with matrix_path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv_mod.DictReader(fh))
    assert rows, "traceability matrix is empty"

    contract_lines = (
        REPO / "contracts" / "content-wrapping-1.0.0.md"
    ).read_text(encoding="utf-8").splitlines()
    clause_pat = re_mod.compile(r"\*\*(R-[A-Z]+(?:-[A-Z]+)*\d+)(?:\s*\([^)]*\))?\.")
    contract_map: Dict[str, int] = {}
    for i, line in enumerate(contract_lines, 1):
        for m in clause_pat.finditer(line):
            contract_map.setdefault(m.group(1), i)

    matrix_map = {r["clause_id"]: int(r["contract_line"]) for r in rows}
    assert set(matrix_map) == set(contract_map), (
        f"matrix/contract mismatch — only-in-contract: "
        f"{sorted(set(contract_map) - set(matrix_map))}; only-in-matrix: "
        f"{sorted(set(matrix_map) - set(contract_map))}"
    )
    for cid, line_no in matrix_map.items():
        assert 1 <= line_no <= len(contract_lines), (cid, line_no)
        assert cid in contract_lines[line_no - 1], (
            f"{cid}: matrix says line {line_no} but clause is at "
            f"line {[i for i, l in enumerate(contract_lines, 1) if cid in l][:3]}"
        )

    test_sources = "".join(
        (REPO / "tests" / name).read_text(encoding="utf-8")
        for name in (
            "test_content_wrapping.py",
            "test_content_wrapping_fuzz.py",
            "test_stage1_ir.py",
        )
    )
    names = set(re_mod.findall(r"^def (test_\w+)", test_sources, re_mod.M))
    validator_src = (REPO / "src" / "uape_layout" / "content_wrapping.py").read_text(
        encoding="utf-8"
    )
    for row in rows:
        assert row["kind"] in {"machine", "documented"}, row
        positives = [t for t in row["positive_tests"].split(";") if t]
        if row["kind"] == "machine":
            assert positives, f"{row['clause_id']}: machine clause without a positive control"
        for test_name in positives:
            assert test_name in names, (row["clause_id"], "unknown test", test_name)
        neg = row["negative_control"]
        if neg and neg != "-" and "=" in neg:
            test_name, code = neg.split("=", 1)
            assert test_name in names, (row["clause_id"], "unknown negative control", test_name)
            if code != "None":
                assert code in validator_src, (
                    row["clause_id"], "code not in validator", code
                )


def test_schema_file_matches_generated_schema() -> None:
    on_disk = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    assert on_disk == dump_schema(), (
        "schema drift: run "
        "`PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping dump-schema "
        "> contracts/content-wrapping-1.0.0.schema.json`"
    )


def test_kit_contains_authoritative_minimal_example() -> None:
    """The kit's inline minimal example MUST be the executed file (no stale copies)."""
    kit = KIT.read_text(encoding="utf-8")
    minimal = (EXAMPLES / "valid-minimal.json").read_text(encoding="utf-8").strip()
    assert minimal in kit


def test_result_is_deterministic() -> None:
    text = make_env("Before.\n\n<div>x</div>\n", content_sha256="0" * 64)
    first, code1 = run(text)
    second, code2 = run(text)
    assert (code1, first) == (code2, second)


def test_cli_exit_codes_and_result_envelope() -> None:
    assert main(["validate", str(EXAMPLES / "valid-minimal.json")]) == EXIT_ACCEPT
    assert main(["validate", str(EXAMPLES / "invalid-cw-bnd-001-digest.json")]) == EXIT_REJECT
    assert main(["validate", str(EXAMPLES / "quarantine-flags.json")]) == EXIT_QUARANTINE


def test_cli_usage_error_fails_closed() -> None:
    assert main([]) == EXIT_INTERNAL
    assert main(["validate"]) == EXIT_INTERNAL
    assert main(["nonsense"]) == EXIT_INTERNAL


def test_cli_dump_schema_runs() -> None:
    assert main(["dump-schema"]) == EXIT_ACCEPT


def test_every_example_file_matches_its_filename_expectation() -> None:
    files = sorted(EXAMPLES.glob("*.json"))
    assert len(files) >= 8
    for path in files:
        result, code = validate_file(path)
        if path.name.startswith("valid-"):
            assert code == EXIT_ACCEPT, path.name
        elif path.name.startswith("quarantine"):
            assert code == EXIT_QUARANTINE, path.name
        elif path.name.startswith("invalid-"):
            assert code == EXIT_REJECT, path.name
            # filename declares the expected code: invalid-cw-bnd-001-*.json
            parts = path.name.split("-")
            expected_code = f"CW-{parts[2].upper()}-{parts[3]}"
            assert expected_code in codes(result), (path.name, codes(result))
        else:  # pragma: no cover
            raise AssertionError(f"unclassified example: {path.name}")
