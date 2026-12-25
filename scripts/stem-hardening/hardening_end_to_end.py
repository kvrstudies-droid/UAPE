"""End-to-end: fence -> manifest -> stem render -> geometry enrich -> TypstMasterRenderer -> PDF.
Cross-process determinism, environment independence, telemetry extraction, JSON round-trip."""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from h_common import render_code, sha256_file

EVID = Path(__file__).resolve().parents[2] / "docs/verification/python-stem-hardening-2026-12-25"
LOG = open(EVID / "results-end-to-end.jsonl", "w")
REPO = Path(__file__).resolve().parents[2]

def record(id, name, status, evidence):
    LOG.write(json.dumps({"id": id, "name": name, "status": status, "evidence": evidence}, ensure_ascii=False) + "\n")
    print(f"[{status:5}] {id} {name}")

CORE_CODE = (
    "import matplotlib.pyplot as plt\nimport numpy as np\n"
    "x = np.linspace(0, 6.28, 200)\n"
    "fig, ax = plt.subplots(figsize=(5, 3))\n"
    "ax.plot(x, np.sin(x))\n"
    "ax.set_title('E2E probe')\n"
    "plt.close('all')\n"
)

# E2E-01: full pipeline to a real PDF with probes
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    from uape_layout.stem_runner import render_stem_blocks, SandboxPolicy
    from uape_layout.stage3_processor import enrich_manifest_geometry
    from uape_layout.schema import DocumentManifest, ParagraphNode, TextSpan, StemPlotNode
    from typst_renderer import TypstMasterRenderer

    root = td / "root"; cache = td / "cache"; root.mkdir(parents=True); cache.mkdir()
    manifest = DocumentManifest(
        doc_title="E2E probe",
        blocks=[
            ParagraphNode(id="p0", lang="en", spans=[TextSpan(text="Intro paragraph.")]),
            StemPlotNode(id="stm_e2e", lang="en", code=CORE_CODE),
        ],
    )
    s2 = render_stem_blocks(manifest, root, cache, policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, root, cache)
    package = REPO / "vendored_packages"
    renderer = TypstMasterRenderer(
        typst_root_dir=root,
        package_path=package if package.is_dir() else None,
        figure_policy="strict",
    )
    out = renderer.render(s3, output_pdf_path=td / "probe.pdf", collect_probes=True)
    probes = out.block_probes
    stem_probe = next((p for p in probes if p.get("id") == "stm_e2e"), None)
    pdf_ok = Path(out.pdf_path).stat().st_size > 5000 if out.pdf_path else False
    record("E2E-01", "full pipeline: stem render -> geometry enrich -> typst PDF",
           "PASS" if (pdf_ok and stem_probe and not out.diagnostics) else "FAIL",
           {"pdf_bytes": Path(out.pdf_path).stat().st_size if out.pdf_path else 0,
            "probes": len(probes), "stem_probe_id": stem_probe.get("id") if stem_probe else None,
            "diagnostics": len(out.diagnostics)})

# E2E-02: document with 10 STEM blocks renders and produces artifacts for all
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    nodes = []
    for i in range(10):
        nodes.append(StemPlotNode(id=f"stm_{i}", code=f"import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([1, 2, {i+1}], [1, 2, {i+2}])\nax.set_title('Chart {i}')\n"))
    t0 = time.perf_counter()
    s2 = render_stem_blocks(DocumentManifest(blocks=nodes), td / "root", td / "cache", policy=SandboxPolicy(mode="auto"))
    elapsed = (time.perf_counter() - t0) * 1000
    ok = len(s2.artifacts) == 10 and not s2.diagnostics
    record("E2E-02", "10-STEM document renders all (complex/large)",
           "PASS" if ok else "FAIL",
           {"artifacts": len(s2.artifacts), "diagnostics": len(s2.diagnostics),
            "elapsed_ms": round(elapsed, 1), "per_block_ms": round(elapsed / 10, 1)})

# E2E-03: cross-process determinism of the PNG bytes for the same figure
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    hashes = []
    for i in range(2):
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "detprobe_child.py"), str(i)],
                           capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.startswith("png_sha256:"):
                hashes.append(line.split(":", 1)[1].strip())
        if not hashes:
            raise RuntimeError(f"child failed: {r.stderr[-300:]}")
    record("E2E-03", "cross-process determinism (PNG bytes identical)",
           "PASS" if len(set(hashes)) == 1 else "FAIL",
           {"hashes": hashes})

# E2E-04: environment independence — different HOME/XDG_CACHE_HOME/TMPDIR/MPLBACKEND -> same PNG bytes
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    for d in ("homeA", "cacheA", "tmpA", "homeB", "cacheB", "tmpB"):
        (td / d).mkdir()
    out_hashes = []
    for i, env_extra in enumerate([
        {"HOME": str(td / "homeA"), "XDG_CACHE_HOME": str(td / "cacheA"), "TMPDIR": str(td / "tmpA"), "MPLBACKEND": "Agg"},
        {"HOME": str(td / "homeB"), "XDG_CACHE_HOME": str(td / "cacheB"), "TMPDIR": str(td / "tmpB"), "MPLBACKEND": "Agg"},
    ]):
        env = dict(os.environ)
        env.update(env_extra)
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "envprobe_child.py"), str(i)],
                           capture_output=True, text=True, env=env)
        for line in r.stdout.splitlines():
            if line.startswith("png_sha256:"):
                out_hashes.append(line.split(":", 1)[1].strip())
        if not out_hashes:
            raise RuntimeError(f"child env failed: {r.stderr[-300:]}")
    record("E2E-04", "environment independence (different HOME/XDG_CACHE_HOME/TMPDIR -> identical PNG)",
           "PASS" if len(set(out_hashes)) == 1 else "FAIL",
           {"hashes": out_hashes})

# E2E-05: telemetry extraction shape + cache reuse
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    node, res, _ = render_code(CORE_CODE, td, "telem")
    rec = res.artifacts[node.id]
    from uape_layout.figure_telemetry import extract_and_cache_telemetry
    t1 = extract_and_cache_telemetry(rec.alpha_png_path, td / "telem_cache")
    t2 = extract_and_cache_telemetry(rec.alpha_png_path, td / "telem_cache")
    shape_ok = (
        t1.asset_sha256 is not None and len(t1.asset_sha256) == 64
        and t1.intrinsic_width_px > 0 and t1.intrinsic_height_px > 0
        and isinstance(t1.has_alpha, bool)
        and isinstance(t1.dominant_lab_centers, list)
        and t1.from_cache is False and t2.from_cache is True
        and t1.asset_sha256 == t2.asset_sha256
    )
    record("E2E-05", "figure telemetry: shape + content-addressed cache reuse",
           "PASS" if shape_ok else "FAIL",
           {"w": t1.intrinsic_width_px, "h": t1.intrinsic_height_px, "has_alpha": t1.has_alpha,
            "lab_centers": len(t1.dominant_lab_centers), "from_cache_second": t2.from_cache})

# E2E-06: stage-3 manifest JSON round-trip (IO contract with serialize/deserialize)
with tempfile.TemporaryDirectory() as td:
    from uape_layout.schema import DocumentManifest
    from uape_layout.stem_runner import render_stem_blocks, SandboxPolicy
    from uape_layout.stage3_processor import enrich_manifest_geometry
    td = Path(td)
    block = StemPlotNode(id="stm_rt", code=CORE_CODE)
    s2 = render_stem_blocks(DocumentManifest(blocks=[block]), td / "root", td / "cache", policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, td / "root", td / "cache")
    payload = s3.manifest.model_dump_json()
    reparsed = DocumentManifest.model_validate_json(payload)
    record("E2E-06", "manifest JSON round-trip preserves block content",
           "PASS" if reparsed.blocks[0].model_dump_json() == s3.manifest.blocks[0].model_dump_json() else "FAIL",
           {"json_len": len(payload), "blocks": len(reparsed.blocks)})

# E2E-07: strict_bwrap memory bound — 50k-point 6x4 plot refused (bounded)
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    code = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
            "fig, ax = plt.subplots(figsize=(6, 4))\n"
            "ax.plot(np.random.rand(50000), np.random.rand(50000))\n"
            "ax.set_title('mem2')\n")
    node, res, _ = render_code(code, td, "mem2", "strict_bwrap")
    rec_ok = len(res.artifacts) == 0 and len(res.diagnostics) > 0
    record("E2E-07", "strict_bwrap + 50k-point 6x4 plot -> refused (bounded)",
           "PASS" if rec_ok else "FAIL",
           {"artifacts": len(res.artifacts), "diagnostics": len(res.diagnostics)})

print("end-to-end recording done")
