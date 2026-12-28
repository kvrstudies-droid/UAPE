"""Track A hardening controls (audit 2026-12-26, studio MVP 01).

A1 preset atomicity + orientation-aware trim · A2 staged-file cleanup + asset
staging · A3 manual link entry (candidate-only) · A4/A5 UI wiring controls.
Every check is grounded in the CURRENT ``studio_app.py`` (the audit's pinned
commit ``b43cba7`` predates HEAD; line references were re-mapped, not assumed).
"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("nicegui")

import studio_app
from studio_app import StudioUI, _cleanup_staged_source, stage_uploaded_asset, stage_uploaded_source
from uape_layout.studio.adapter import OperatorStateAdapter


def _studio(tmp_path: Path) -> StudioUI:
    return StudioUI(adapter=OperatorStateAdapter(state_path=tmp_path / "state.json"))


# ---- A1: preset atomicity + orientation-aware trim -------------------------

def test_media_preset_follows_orientation(tmp_path) -> None:
    studio = _studio(tmp_path)
    studio.write("page_setup", "page.orientation", "page.orientation", "landscape")
    studio.apply_media_preset("a5")
    assert studio.state.page.trim.width.value == 210.0  # a5 portrait height -> landscape width
    assert studio.state.page.trim.height.value == 148.0
    studio.write("page_setup", "page.orientation", "page.orientation", "portrait")
    studio.apply_media_preset("a5")
    assert studio.state.page.trim.width.value == 148.0
    assert studio.state.page.trim.height.value == 210.0


def test_media_preset_is_one_audited_batch(tmp_path, monkeypatch) -> None:
    studio = _studio(tmp_path)
    saves = {"n": 0}
    real_save = studio.adapter.save_state

    def counting_save(state=None):
        saves["n"] += 1
        return real_save(state)

    monkeypatch.setattr(studio.adapter, "save_state", counting_save)
    refreshes = {"n": 0}
    real_refresh = studio.refresh

    def counting_refresh():
        refreshes["n"] += 1
        return real_refresh()

    monkeypatch.setattr(studio, "refresh", counting_refresh)  # hooks pair with the
    # NiceGUI client (shared across the suite) — count the method call instead.
    studio.apply_media_preset("a4")
    assert saves["n"] == 1      # ONE state save for the whole preset (not one per field)
    assert refreshes["n"] == 1  # ONE UI refresh (no rebuild storm)


def test_write_batch_rolls_back_everything_on_failure(tmp_path) -> None:
    studio = _studio(tmp_path)
    before_width = studio.state.page.trim.width.value
    before_seq = studio.state.audit.sequence
    # page.columns is an int — a non-coercible dict must fail pydantic validation,
    # aborting the WHOLE batch (trim must not land either).
    studio.write_batch("page_setup", [
        ("page.trim.width", "page.trim.width", {"value": 100.0, "unit": "mm"}),
        ("page.columns", "page.columns", {"bad": "shape"}),
    ])
    assert studio.state.page.trim.width.value == before_width  # nothing half-applied
    assert studio.state.page.media == "a4"                      # media untouched
    assert studio.state.audit.sequence == before_seq            # no partial audit trail


# ---- A2: staged-file cleanup + asset staging --------------------------------

def test_cleanup_removes_staged_file_only_when_last_reference(tmp_path) -> None:
    stage_dir = tmp_path / "imports"
    first = stage_uploaded_source("one.md", b"# one", import_dir=stage_dir)
    same_path = dict(first)
    _cleanup_staged_source(first, [same_path], import_root=stage_dir)
    assert Path(first["path"]).exists()  # still referenced -> stays on disk
    _cleanup_staged_source(first, [], import_root=stage_dir)
    assert not Path(first["path"]).exists()  # last reference gone -> file removed


def test_cleanup_never_deletes_outside_the_staging_root(tmp_path) -> None:
    stage_dir = tmp_path / "imports"
    outside = tmp_path / "outside.md"
    outside.write_text("keep me", encoding="utf-8")
    _cleanup_staged_source({"path": str(outside)}, [], import_root=stage_dir)
    assert outside.exists()  # outside the staging root: untouched


def test_cleanup_removes_orig_backup_too(tmp_path) -> None:
    stage_dir = tmp_path / "imports"
    staged = stage_uploaded_source("two.md", b"# two", import_dir=stage_dir)
    orig = Path(staged["path"]).with_name(Path(staged["path"]).name + ".orig")
    orig.write_text("backup", encoding="utf-8")
    _cleanup_staged_source(staged, [], import_root=stage_dir)
    assert not Path(staged["path"]).exists()
    assert not orig.exists()


def test_asset_staging_keeps_basename_in_assets_dir(tmp_path) -> None:
    stage_dir = tmp_path / "imports"
    rel = stage_uploaded_asset("bench_setup.svg", b"<svg/>", import_dir=stage_dir)
    assert rel == "assets/bench_setup.svg"
    assert (stage_dir / "assets" / "bench_setup.svg").read_bytes() == b"<svg/>"


def test_asset_staging_sanitizes_traversal_names(tmp_path) -> None:
    stage_dir = tmp_path / "imports"
    rel = stage_uploaded_asset("../../evil.svg", b"<svg/>", import_dir=stage_dir)
    assert rel == "assets/evil.svg"
    assert (stage_dir / "assets" / "evil.svg").exists()
    assert not (tmp_path / "evil.svg").exists()


def test_asset_staging_rejects_symlinked_assets_dir(tmp_path) -> None:
    stage_dir = tmp_path / "imports"
    real_dir = tmp_path / "elsewhere"
    real_dir.mkdir()
    (stage_dir / "assets").parent.mkdir(parents=True)
    (stage_dir / "assets").symlink_to(real_dir, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        stage_uploaded_asset("x.svg", b"<svg/>", import_dir=stage_dir)


# ---- A3: manual link entry (candidate-only, scheme-bounded) ----------------

def test_manual_link_is_recorded_as_candidate_never_accepted(tmp_path) -> None:
    studio = _studio(tmp_path)
    assert studio.add_manual_candidate("marketing", "https://example.org/promo",
                                       "Promo", "lead") is True
    cand = studio.state.marketing.candidates[-1]
    assert cand.state == "candidate"       # INV-007: operator decision still required
    assert cand.source == "manual"
    assert cand.href == "https://example.org/promo"
    assert cand.anchor_text == "Promo"
    assert cand.funnel_stage == "lead"
    assert cand.id == "m1" and cand.order == 1


def test_manual_link_rejects_disallowed_scheme(tmp_path) -> None:
    studio = _studio(tmp_path)
    assert studio.add_manual_candidate("marketing", "ftp://example.org/file", "x", "lead") is False
    assert studio.state.marketing.candidates == []  # nothing recorded (fail closed)


def test_manual_community_link_records_platform(tmp_path) -> None:
    studio = _studio(tmp_path)
    assert studio.add_manual_candidate("community", "https://t.me/example", "Telegram", "telegram") is True
    cand = studio.state.community.candidates[-1]
    assert cand.state == "candidate"
    assert cand.platform == "telegram"
    assert cand.id == "c1"


def test_manual_link_ids_skip_used_slots(tmp_path) -> None:
    studio = _studio(tmp_path)
    studio.add_manual_candidate("marketing", "https://example.org/a", "A", "lead")
    studio.add_manual_candidate("marketing", "https://example.org/b", "B", "lead")
    ids = [c.id for c in studio.state.marketing.candidates]
    assert ids == ["m1", "m2"]


# ---- A4/A5: UI wiring controls (source-level, same style as wave-3 tests) ----

def test_tab_seo_uses_responsive_grid_and_keyword_removal() -> None:
    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert "grid-cols-1 md:grid-cols-2 xl:grid-cols-4" in src
    assert "Remove keyword" in src
    assert "HTML export" in src and "PDF + HTML" in src


def test_tab_preview_wires_zoom_and_drops_dead_view_selector() -> None:
    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert "#page={page_num}&zoom={pct}" in src  # zoom reaches the iframe
    assert "view mode (preview-only)" not in src   # dead control removed


def test_tab_publish_marks_retry_and_offers_download() -> None:
    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert "Retry unavailable" in src
    assert "Download {target.name}" in src
    assert "/studio-files/" in src


def test_f9_apply_media_preset_atomic_and_rollback(tmp_path) -> None:
    """F9: apply_media_preset commits page.media + trim atomically and rolls back on failure."""
    studio = _studio(tmp_path)
    assert studio.apply_media_preset("a5") is True
    assert studio.state.page.media == "a5"

    # Simulate failure inside set_control: page.media must not mutate before batch commit
    orig_set = studio.adapter.set_control

    def _fail_on_height(*, tab, control, path, value):
        if path == "page.trim.height":
            raise ValueError("simulated trim height failure")
        return orig_set(tab=tab, control=control, path=path, value=value)

    studio.adapter.set_control = _fail_on_height  # type: ignore[method-assign]
    assert studio.apply_media_preset("mobile") is False
    assert studio.state.page.media == "a5"  # rolled back atomically


def test_f9_cleanup_staged_source_uses_resolved_paths(tmp_path) -> None:
    """F9: _cleanup_staged_source compares resolved paths, not raw strings."""
    from studio_app import _cleanup_staged_source

    root = tmp_path / "imports"
    root.mkdir()
    staged = root / "doc.md"
    staged.write_text("# Hi", encoding="utf-8")

    # Different raw string (with ./ segment) resolving to the same file -> must NOT delete
    removed = {"path": str(staged)}
    remaining = [{"path": str(root / "." / "doc.md")}]
    _cleanup_staged_source(removed, remaining, import_root=root)
    assert staged.exists()

    # Empty remaining -> last reference gone -> deleted
    _cleanup_staged_source(removed, [], import_root=root)
    assert not staged.exists()


def test_f9_compile_typst_pdf_accepts_root_and_delete_source_gates_cleanup() -> None:
    """F9: compile_typst_pdf accepts root and delete_source gates cleanup on write() success."""
    import inspect
    from uape_layout.studio.render import compile_typst_pdf

    sig = inspect.signature(compile_typst_pdf)
    assert "root" in sig.parameters
    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert 'if self.write("import", "import.sources", "import.sources", remaining):' in src

