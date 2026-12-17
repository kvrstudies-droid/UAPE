#!/usr/bin/env python3
"""Regenerate contracts/content-wrapping-1.0.0.traceability.csv.

The mapping below is the source of truth for which tests control which
numbered clause. Run after editing the contract (line numbers shift) or the
test suite (names change):

    PATH="$PWD/.venv/bin:$PATH" .venv/bin/python contracts/generate_traceability.py

`tests/test_content_wrapping.py::test_traceability_matrix_is_enforced` fails
when contract, matrix, tests, and validator codes drift apart.
"""
import csv
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONTRACT = REPO / "contracts" / "content-wrapping-1.0.0.md"
OUT = REPO / "contracts" / "content-wrapping-1.0.0.traceability.csv"

M, D = "machine", "documented"
# clause_id -> (kind, positive tests, negative control "test=CODE" | "-", notes)
ROWS = {
 "R-S1": (M, ["test_valid_minimal_file_accepts"], "test_prose_wrapped_payload_is_boundary_failure=CW-BND-002", "envelope scope"),
 "R-S2": (D, ["test_accepted_content_is_pipeline_compatible"], "-", "out-of-scope surfaces unchanged; full suite"),
 "R-S3": (M, ["test_rejected_fics_clauses_are_not_implemented"], "-", "grep control: no rejected FICS clause in code/schema"),
 "R-S4": (M, ["test_valid_minimal_file_accepts"], "test_fenced_json_payload_is_rejected_not_repaired=CW-BND-002", "validator beats guidance"),
 "R-E1": (M, ["test_valid_minimal_file_accepts"], "test_trailing_second_object_is_boundary_failure=CW-BND-002", ""),
 "R-E2": (M, ["test_valid_minimal_file_accepts"], "test_extra_envelope_key_rejected=CW-SCH-002", "also: missing/enum/id/flags/timestamp controls"),
 "R-E3": (M, ["test_valid_minimal_file_accepts"], "test_digest_mismatch_rejected=CW-BND-001", ""),
 "R-E4": (M, ["test_valid_minimal_file_accepts"], "test_extra_envelope_key_rejected=CW-SCH-002", "debug/commentary key rejected"),
 "R-D1": (M, ["test_adversarial_inner_delimiters_do_not_break_envelope"], "test_fenced_json_payload_is_rejected_not_repaired=CW-BND-002", ""),
 "R-D2": (M, ["test_adversarial_inner_delimiters_do_not_break_envelope"], "test_fenced_json_payload_is_rejected_not_repaired=CW-BND-002", ""),
 "R-D3": (M, ["test_valid_minimal_file_accepts"], "test_duplicate_keys_rejected=CW-SCH-004", "also NaN=CW-SCH-004; malformed=CW-SCH-001"),
 "R-D4": (M, ["test_valid_minimal_file_accepts"], "test_deep_json_is_rejected_by_depth_cap_before_decoder=CW-SCH-001", "also trailing object CW-BND-002"),
 "R-D5": (M, ["test_adversarial_battery_completes_within_wall_clock"], "test_error_list_is_capped_and_flagged=CW-SCH-002", "caps: depth16/errors100/msg400/flags4/FM-keys10"),
 "R-B1": (M, ["test_valid_full_file_accepts_with_figure_and_math"], "test_raw_html_body_rejected_with_coordinates=CW-CTT-001", "delegates to parse_markdown_to_manifest(strict); alias/recursion -> CTT-003"),
 "R-B2": (M, ["test_valid_minimal_file_accepts"], "test_empty_body_zero_blocks_rejected=CW-CTT-004", "also front-matter-only CW-CTT-004"),
 "R-B3": (M, ["test_allowlisted_front_matter_accepted"], "test_front_matter_hidden_instruction_key_rejected=CW-CTT-005", ""),
 "R-B4": (M, ["test_valid_minimal_file_accepts"], "test_cr_in_content_rejected=CW-BND-003", "also BOM-in-content and NUL controls CW-BND-003"),
 "R-B5": (M, ["test_size_boundary_is_exact"], "test_oversize_content_rejected=CW-BND-004", "exact boundary both sides in fuzz suite"),
 "R-B6": (M, ["test_valid_full_file_accepts_with_figure_and_math"], "test_unsupported_figure_language_rejected=CW-CTT-002", "mermaid negative; fletcher positive"),
 "R-B7": (M, ["test_body_math_preserved_and_typst_literals_accepted"], "test_markdown_ir_and_injection_safety=None", "stage1 pins #box literal; no execution path exists to fail"),
 "R-B8": (M, ["test_nfc_content_accepted_and_digest_is_canonical"], "test_non_nfc_content_rejected=CW-BND-006", "corpus NFC verified; digest over exact NFC bytes"),
 "R-X1": (M, ["test_stages_are_reported_separately"], "test_html_close_lookalike_is_content_not_boundary_failure=CW-CTT-001", "boundary vs content stages separated"),
 "R-X2": (M, ["test_valid_minimal_file_accepts"], "test_prose_wrapped_payload_is_boundary_failure=CW-BND-002", "digest re-verification is the round-trip"),
 "R-X3": (M, ["test_adversarial_inner_delimiters_do_not_break_envelope"], "test_html_close_lookalike_is_content_not_boundary_failure=CW-CTT-001", "adversarial fixtures mandatory"),
 "R-G1": (M, ["test_valid_minimal_file_accepts"], "test_fenced_json_payload_is_rejected_not_repaired=CW-BND-002", ""),
 "R-G2": (M, ["test_valid_minimal_file_accepts"], "test_digest_mismatch_rejected=CW-BND-001", ""),
 "R-G3": (D, ["test_valid_full_file_accepts_with_figure_and_math"], "-", "checklist delegates to R-B rules; enforced there"),
 "R-G4": (M, ["test_quarantine_when_flags_set_and_no_errors"], "test_errors_dominate_quarantine_flags=CW-BND-001", "errors dominate flags"),
 "R-G5": (M, ["test_valid_minimal_file_accepts"], "test_malformed_json_is_schema_failure=CW-SCH-001", ""),
 "R-G6": (M, ["test_valid_minimal_file_accepts"], "test_digest_mismatch_rejected=CW-BND-001", ""),
 "R-G7": (M, ["test_valid_full_file_accepts_with_figure_and_math"], "test_raw_html_body_rejected_with_coordinates=CW-CTT-001", ""),
 "R-G8": (M, ["test_quarantine_when_flags_set_and_no_errors"], "test_errors_dominate_quarantine_flags=CW-BND-001", "unverified claim -> flag -> quarantine"),
 "R-G9": (M, ["test_rejected_fics_clauses_are_not_implemented"], "test_front_matter_hidden_instruction_key_rejected=CW-CTT-005", "structural vectors only; prose-level NC-3"),
 "R-G10": (M, ["test_quarantine_when_flags_set_and_no_errors"], "-", "possible_pii flag channel enforced; detection NC-4"),
 "R-G11": (M, ["test_quarantine_when_flags_set_and_no_errors"], "-", "typed abstention; honesty is process-level"),
 "R-G12": (M, ["test_body_math_preserved_and_typst_literals_accepted"], "-", "content inert: literal Typst spans, fence whitelist R-B6"),
 "R-V1": (M, ["test_stages_are_reported_separately"], "test_stages_are_reported_separately=CW-BND-001", "stage3 failure still runs stage4: digest+html both reported"),
 "R-V2": (M, ["test_cli_exit_codes_and_result_envelope"], "test_cli_usage_error_fails_closed=None", "0/1/2 asserted; 3 on usage/internal"),
 "R-V3": (M, ["test_result_is_deterministic"], "test_error_list_is_capped_and_flagged=CW-SCH-002", "errors_truncated flag; quarantine echoes review_flags"),
 "R-V4": (M, ["test_schema_file_matches_generated_schema"], "-", "CI runs conformance + fuzz (ci.yml contract-gate step)"),
 "R-F1": (M, ["test_every_example_file_matches_its_filename_expectation"], "test_every_example_file_matches_its_filename_expectation=CW-BND-001", "filename declares expected code; matrix validates codes exist"),
 "R-F2": (M, ["test_payload_bom_is_deterministic_repair"], "test_fenced_json_payload_is_rejected_not_repaired=CW-BND-002", "also whitespace_trimmed; content never edited"),
 "R-F3": (M, ["test_cli_exit_codes_and_result_envelope"], "test_errors_dominate_quarantine_flags=CW-BND-001", "reject/quarantine semantics, no silent degradation"),
 "R-F4": (M, ["test_result_is_deterministic"], "test_error_list_is_capped_and_flagged=CW-SCH-002", "deterministic ordering + 400-char message cap"),
 "R-X-V1": (M, ["test_unsupported_major_version_rejected"], "test_unimplemented_minor_version_rejected_fail_closed=CW-SCH-003", "fail-closed exact version set"),
 "R-X-V2": (M, ["test_schema_file_matches_generated_schema"], "-", "drift test fails on stale schema file"),
 "R-X-V3": (D, ["test_unsupported_major_version_rejected"], "-", "no deprecation active; fail-closed covers evolution"),
 "R-X-V4": (M, ["test_accepted_content_is_pipeline_compatible"], "-", "strict vs auto manifest equality"),
 "R-P1": (M, ["test_valid_minimal_file_accepts"], "test_naive_timestamp_rejected=CW-SCH-002", "also missing required field CW-SCH-002"),
 "R-P2": (M, ["test_rejected_fics_clauses_are_not_implemented"], "test_front_matter_hidden_instruction_key_rejected=CW-CTT-005", "deny-by-default metadata"),
 "R-P3": (M, ["test_quarantine_when_flags_set_and_no_errors"], "-", "flag channel enforced; no PII detector NC-4"),
 "R-P4": (M, ["test_front_matter_hidden_instruction_key_rejected"], "test_front_matter_hidden_instruction_key_rejected=CW-CTT-005", "structural injection vectors; prose-level NC-3"),
 "R-T1": (M, ["test_traceability_matrix_is_enforced"], "test_traceability_matrix_is_enforced=None", "this matrix is the enforcement artifact"),
 "R-T2": (M, ["test_kit_contains_authoritative_minimal_example"], "test_every_example_file_matches_its_filename_expectation=CW-BND-001", "kit example == executed file"),
 "R-T3": (D, ["test_cli_dump_schema_runs"], "-", "commands executed by CI contract-gate step and locally"),
}


def main() -> int:
    contract_lines = CONTRACT.read_text(encoding="utf-8").splitlines()
    clause_pat = re.compile(r"\*\*(R-[A-Z]+(?:-[A-Z]+)*\d+)(?:\s*\([^)]*\))?\.")
    clause_line: dict[str, int] = {}
    for i, line in enumerate(contract_lines, 1):
        for m in clause_pat.finditer(line):
            clause_line.setdefault(m.group(1), i)

    missing = sorted(set(clause_line) - set(ROWS))
    stale = sorted(set(ROWS) - set(clause_line))
    if missing or stale:
        print(f"UNMAPPED clauses: {missing}", file=sys.stderr)
        print(f"STALE rows: {stale}", file=sys.stderr)
        return 1

    sources = "".join(
        (REPO / "tests" / name).read_text(encoding="utf-8")
        for name in ("test_content_wrapping.py", "test_content_wrapping_fuzz.py",
                     "test_stage1_ir.py")
    )
    names = set(re.findall(r"^def (test_\w+)", sources, re.M))
    validator = (REPO / "src" / "uape_layout" / "content_wrapping.py").read_text(encoding="utf-8")
    for cid, (_, pos, neg, _) in ROWS.items():
        for t in pos:
            if t not in names:
                print(f"{cid}: unknown test {t}", file=sys.stderr)
                return 1
        if neg not in ("-",) and "=" in neg:
            t, code = neg.split("=", 1)
            if t not in names:
                print(f"{cid}: unknown negative control {t}", file=sys.stderr)
                return 1
            if code != "None" and code not in validator:
                print(f"{cid}: code {code} not in validator", file=sys.stderr)
                return 1

    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["clause_id", "contract_line", "kind", "positive_tests",
                    "negative_control", "notes"])
        for cid in sorted(clause_line, key=lambda c: (clause_line[c], c)):
            kind, pos, neg, note = ROWS[cid]
            w.writerow([cid, clause_line[cid], kind, ";".join(pos), neg, note])
    print(f"wrote {OUT.relative_to(REPO)} ({len(ROWS)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
