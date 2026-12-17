"""CWC v1.0.0 fuzz and resource-bound suite (contract R-D3/R-D4/R-V3, ADR-0002 closure).

Property: ``validate_text`` is a TOTAL function on str input — it never raises,
never exits 3 (could-not-evaluate) on well-formed UTF-8 text, always returns a
bounded result (<= MAX_RESULT_ERRORS errors, <= ERROR_MESSAGE_MAX_CHARS per
message), and completes within explicit wall-clock bounds on adversarial input.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict

from hypothesis import given, settings
from hypothesis import strategies as st

from uape_layout.content_wrapping import (
    CONTENT_MAX_BYTES,
    ERROR_MESSAGE_MAX_CHARS,
    EXIT_ACCEPT,
    EXIT_INTERNAL,
    EXIT_QUARANTINE,
    EXIT_REJECT,
    JSON_MAX_DEPTH,
    MAX_RESULT_ERRORS,
    validate_text,
)

VALID_ENVELOPE_KEYS = {
    "contract",
    "contract_version",
    "content_id",
    "content_type",
    "provenance",
    "content_sha256",
    "review_flags",
    "content",
}


def make_env(content: str, **overrides: Any) -> str:
    try:
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    except UnicodeEncodeError:
        digest = "0" * 64
    env: Dict[str, Any] = {
        "contract": "cwc",
        "contract_version": "1.0.0",
        "content_id": "fuzz-test",
        "content_type": "section",
        "provenance": {
            "author": "fuzz@vendor.example",
            "model": "fuzz-model",
            "created_at": "2026-12-14T00:00:00Z",
        },
        "content_sha256": digest,
        "review_flags": [],
        "content": content,
    }
    env.update(overrides)
    return json.dumps(env, ensure_ascii=False)


def assert_bounded(result: Dict[str, Any], code: int) -> None:
    assert code in (EXIT_ACCEPT, EXIT_REJECT, EXIT_QUARANTINE), (
        f"validator must evaluate (0/1/2), got {code}: {result}"
    )
    assert result["contract"] == "cwc-result"
    assert result["verdict"] in {"accept", "reject", "quarantine"}
    assert len(result["errors"]) <= MAX_RESULT_ERRORS
    for err in result["errors"]:
        assert len(err["message"]) <= ERROR_MESSAGE_MAX_CHARS
        assert err["stage"] in {"schema", "boundary", "content"}
    if len(result["errors"]) == MAX_RESULT_ERRORS:
        # A full page must be explicitly flagged, never silently cut.
        assert result.get("errors_truncated") is True


# ---------------------------------------------------------------------------
# Property-based tests (hypothesis)
# ---------------------------------------------------------------------------

@settings(deadline=None, max_examples=150)
@given(st.text())
def test_validate_text_is_total_on_arbitrary_text(payload: str) -> None:
    """Any str in -> result out. No exception, no internal-error exit."""
    result, code = validate_text(payload)
    assert_bounded(result, code)


json_values = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(min_value=-(10**9), max_value=10**9)
    | st.text(max_size=40)
    | st.floats(allow_nan=False, allow_infinity=False),
    lambda children: st.lists(children, max_size=4)
    | st.dictionaries(st.text(max_size=12), children, max_size=4),
    max_leaves=40,
)


@settings(deadline=None, max_examples=150)
@given(json_values)
def test_validate_text_is_total_on_random_json_roots(value: Any) -> None:
    """Random JSON roots (nested, wrong-shaped) never crash the validator."""
    payload = json.dumps(value, ensure_ascii=False)
    result, code = validate_text(payload)
    assert_bounded(result, code)


@settings(deadline=None, max_examples=100)
@given(st.text(max_size=200))
def test_random_content_bodies_stay_within_contract_pipeline(body: str) -> None:
    """Random bodies route to CTT/BND/SCH rejects or clean accepts — never 3."""
    result, code = validate_text(make_env(body))
    assert_bounded(result, code)


# ---------------------------------------------------------------------------
# Explicit adversarial bounds (deterministic, not sampled)
# ---------------------------------------------------------------------------

def test_deep_json_is_rejected_by_depth_cap_before_decoder() -> None:
    payload = '{"x":' * (JSON_MAX_DEPTH + 4000) + "1" + "}" * (JSON_MAX_DEPTH + 4000)
    start = time.monotonic()
    result, code = validate_text(payload)
    elapsed = time.monotonic() - start
    assert code == EXIT_REJECT
    assert result["errors"][0]["code"] == "CW-SCH-001"
    assert "depth" in result["errors"][0]["message"]
    assert elapsed < 1.0, f"depth pre-scan must be O(n)-fast, took {elapsed:.2f}s"


def test_size_boundary_is_exact() -> None:
    """131072 bytes accepted, 131073 rejected — no off-by-one."""
    at_limit = "a" * CONTENT_MAX_BYTES
    result, code = validate_text(make_env(at_limit))
    assert code == EXIT_ACCEPT, result

    over_limit = "a" * (CONTENT_MAX_BYTES + 1)
    result, code = validate_text(make_env(over_limit))
    assert code == EXIT_REJECT
    assert any(e["code"] == "CW-BND-004" for e in result["errors"])


def test_pathological_content_id_completes_within_bound() -> None:
    for pathological in ("a" * 1_000_000, "a-" * 500_000 + "!", "A0!" * 300_000):
        start = time.monotonic()
        result, code = validate_text(make_env("Body.\n", content_id=pathological))
        elapsed = time.monotonic() - start
        assert code == EXIT_REJECT
        assert any(e.get("path") == "/content_id" for e in result["errors"])
        assert elapsed < 5.0, f"content_id {pathological[:10]!r} took {elapsed:.2f}s"


def test_pathological_timestamps_complete_within_bound() -> None:
    for stamp in (
        "9" * 100_000,
        "2026-13-45T99:99:99+99:99",
        "not-a-date-at-" + "x" * 100_000,
        "٢٠٢٦-١٢-١٤",  # Arabic-Indic digits: not ISO-8601 for fromisoformat
    ):
        start = time.monotonic()
        result, code = validate_text(
            make_env("Body.\n", provenance={
                "author": "a@b.c", "model": "m", "created_at": stamp,
            })
        )
        elapsed = time.monotonic() - start
        assert code == EXIT_REJECT
        assert any(e.get("path") == "/provenance/created_at" for e in result["errors"])
        assert elapsed < 5.0, f"timestamp {stamp[:12]!r} took {elapsed:.2f}s"


def test_malformed_surrogate_escapes_never_raise() -> None:
    for surrogate in ("\ud800", "\udfff", "\ud800\udc00"):
        payload = make_env("Body with " + surrogate + " inside.\n")
        result, code = validate_text(payload)
        assert_bounded(result, code)
        if surrogate == "\ud800\udc00":  # valid pair -> U+10000, normal content
            assert code in (EXIT_ACCEPT, EXIT_REJECT)
        else:  # lone surrogate -> not UTF-8 encodable
            assert code == EXIT_REJECT
            assert any(e["code"] == "CW-BND-005" for e in result["errors"])


def test_error_list_is_capped_and_flagged() -> None:
    env = json.loads(make_env("Body.\n"))
    for i in range(5000):
        env[f"extra_key_{i}"] = i
    start = time.monotonic()
    result, code = validate_text(json.dumps(env))
    elapsed = time.monotonic() - start
    assert code == EXIT_REJECT
    assert len(result["errors"]) == MAX_RESULT_ERRORS
    assert result.get("errors_truncated") is True
    assert elapsed < 5.0, f"error capping took {elapsed:.2f}s"


def test_review_flag_array_is_bounded_by_schema() -> None:
    env = json.loads(make_env("Body.\n"))
    env["review_flags"] = ["possible_pii"] * 50_000
    start = time.monotonic()
    result, code = validate_text(json.dumps(env))
    elapsed = time.monotonic() - start
    assert code == EXIT_REJECT
    assert any(e.get("path") == "/review_flags" for e in result["errors"])
    assert elapsed < 5.0, f"50k flags took {elapsed:.2f}s"


def test_front_matter_key_listing_is_capped() -> None:
    keys = "\n".join(f"key_{i}: 1" for i in range(5000))
    body = f"---\n{keys}\n---\n\nBody.\n"
    result, code = validate_text(make_env(body))
    assert code == EXIT_REJECT
    err = next(e for e in result["errors"] if e["code"] == "CW-CTT-005")
    assert "+4990 more" in err["message"]
    assert len(err["message"]) <= ERROR_MESSAGE_MAX_CHARS


def test_yaml_alias_bomb_is_rejected_fast() -> None:
    bomb = (
        "---\n"
        "a: &a [" + ",".join(["x"] * 100) + "]\n"
        "b: &b [*a,*a,*a,*a,*a,*a,*a,*a,*a,*a]\n"
        "c: &c [*b,*b,*b,*b,*b,*b,*b,*b,*b,*b]\n"
        "d: [*c,*c,*c,*c,*c,*c,*c,*c,*c,*c]\n"
        "---\n\nBody.\n"
    )
    start = time.monotonic()
    result, code = validate_text(make_env(bomb))
    elapsed = time.monotonic() - start
    assert code == EXIT_REJECT
    assert any(e["code"] == "CW-CTT-003" for e in result["errors"])
    assert elapsed < 2.0, f"alias bomb took {elapsed:.2f}s"


def test_deep_front_matter_yaml_is_rejected_not_crashed() -> None:
    body = "---\na: " + "[" * 5000 + "]" * 5000 + "\n---\n\nBody.\n"
    start = time.monotonic()
    result, code = validate_text(make_env(body))
    elapsed = time.monotonic() - start
    assert code == EXIT_REJECT
    assert any(e["code"] == "CW-CTT-003" for e in result["errors"])
    assert elapsed < 3.0, f"deep yaml took {elapsed:.2f}s"


def test_pathological_markdown_nesting_stays_bounded() -> None:
    for body in (">" * 8000 + " hi\n", "".join("- " * 2000) + "x\n"):
        start = time.monotonic()
        result, code = validate_text(make_env(body))
        elapsed = time.monotonic() - start
        assert_bounded(result, code)
        assert elapsed < 3.0, f"nesting took {elapsed:.2f}s"


def test_adversarial_battery_completes_within_wall_clock() -> None:
    """Composite battery: every hostile input class, one wall-clock bound."""
    hostile = [
        "{" * 5000,
        make_env("a" * (CONTENT_MAX_BYTES + 1)),
        make_env("Body.\n", content_id="a-" * 200_000 + "!"),
        make_env("Body.\n", content_sha256="0" * 64),
        make_env("---\n" + "\n".join(f"k{i}: *ref" for i in range(500)) + "\n---\n\nx\n"),
        "not json at all " * 10_000,
        json.dumps({**json.loads(make_env("Body.\n")), **{f"e{i}": i for i in range(2000)}}),
    ]
    start = time.monotonic()
    for payload in hostile:
        result, code = validate_text(payload)
        assert_bounded(result, code)
    elapsed = time.monotonic() - start
    assert elapsed < 10.0, f"hostile battery took {elapsed:.2f}s"
