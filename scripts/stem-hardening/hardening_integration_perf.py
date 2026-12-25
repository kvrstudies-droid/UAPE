"""Integration boundaries + performance + resource probes."""
import json, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from h_common import render_code, body_hash

EVID = Path(__file__).resolve().parents[2] / "docs/verification/python-stem-hardening-2026-12-25"
LOG = open(EVID / "results-integration.jsonl", "w")

def record(id, name, status, evidence):
    rec = {"id": id, "name": name, "status": status, "evidence": evidence}
    LOG.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[{status:5}] {id} {name}")

# I-01: full fence -> manifest -> render -> geometry enrich -> artifacts
with tempfile.TemporaryDirectory() as td:
    import time as _t
    from uape_layout.parsers import parse_markdown_to_ir
    from uape_layout.stem_runner import render_stem_blocks, SandboxPolicy
    from uape_layout.stage3_processor import enrich_manifest_geometry
    from uape_layout.schema import DocumentManifest

    FENCE = "```python-stem\n"
    md = ("# Results\n\n"
          "Some intro text about the report.\n\n"
          f"{FENCE}\n"
          "import matplotlib.pyplot as plt\n"
          "import numpy as np\n"
          "x = np.linspace(0, 6.28, 100)\n"
          "y = np.sin(x)\n"
          "fig, ax = plt.subplots(figsize=(4, 2.5))\n"
          "ax.plot(x, y)\n"
          "ax.set_title('Signal')\n"
          "plt.show()\n"
          "plt.close('all')\n"
          "```\n\n"
          "Tail content.\n")
    manifest_blocks = parse_markdown_to_ir(md)
    stem_blocks = [b for b in manifest_blocks if b.type == "stem-plot"]
    from uape_layout.schema import StemPlotNode
    stem_nodes = [b for b in manifest_blocks if isinstance(b, StemPlotNode)]
    manifest = DocumentManifest(doc_title="Test", blocks=manifest_blocks)
    t0 = _t.perf_counter()
    s2 = render_stem_blocks(manifest, Path(td)/"root", Path(td)/"cache", policy=SandboxPolicy(mode="auto"))
    elapsed = (_t.perf_counter() - t0) * 1000.0
    s3 = enrich_manifest_geometry(s2, Path(td)/"root", Path(td)/"cache")
    stem_ids = [b.id for b in stem_nodes]
    artifacts_ok = bool(s2.artifacts) and len(s2.artifacts) == len(stem_nodes)
    no_diag = not s2.diagnostics
    enrich_ok = (
        all(sid in s3.figure_telemetry for sid in stem_ids)
        and len(s3.diagnostics) == 0
        and len(s3.manifest.blocks) == len(manifest_blocks)
    )
    elapsed_r = round(elapsed, 1)
    record("I-01", "fence -> manifest -> render -> enrich (artifact + no diagnostics)",
           "PASS" if (artifacts_ok and no_diag and enrich_ok) else "FAIL",
           {"stem_blocks": len(stem_nodes), "artifacts": len(s2.artifacts),
            "diagnostics": len(s2.diagnostics),
            "enrich_ok": enrich_ok,
            "figure_telemetry_blocks": list(s3.figure_telemetry.keys()),
            "elapsed_ms": elapsed_r})

# I-02: 3 fence-bearing document, all render
with tempfile.TemporaryDirectory() as td:
    from uape_layout.parsers import parse_markdown_to_ir
    from uape_layout.schema import DocumentManifest, StemPlotNode
    md = "# Report\n\n"
    for i in range(3):
        md += f"Para {i}\n\n```python-stem\nimport matplotlib.pyplot as plt\nplt.plot([0,1],[0,1])\nplt.title('Figure {i}')\n```\n\n"
    manifest = DocumentManifest(doc_title="Report", blocks=parse_markdown_to_ir(md))
    from uape_layout.stem_runner import render_stem_blocks, SandboxPolicy
    s2 = render_stem_blocks(manifest, Path(td)/"root", Path(td)/"cache", policy=SandboxPolicy(mode="auto"))
    stems = [b for b in manifest.blocks if isinstance(b, StemPlotNode)]
    n_artifacts = sum(1 for b in stems if b.id in s2.artifacts)
    record("I-02", "document with 3 STEM fences renders all",
           "PASS" if n_artifacts == 3 else "FAIL",
           {"stem_blocks": len(stems), "artifacts": n_artifacts, "diagnostics": len(s2.diagnostics)})

# I-03: defective fence inside a doc — only that figure is replaced by a diagnostic
with tempfile.TemporaryDirectory() as td:
    from uape_layout.parsers import parse_markdown_to_ir
    from uape_layout.schema import DocumentManifest, StemPlotNode
    md = "# Doc\n\n```python-stem\nimport matplotlib.pyplot as plt\nplt.plot([0,1],[0,1])\n```\n\n" \
         "```python-stem\nimport os\n```\n\nDone.\n"
    manifest = DocumentManifest(doc_title="Doc", blocks=parse_markdown_to_ir(md))
    from uape_layout.stem_runner import render_stem_blocks, SandboxPolicy
    s2 = render_stem_blocks(manifest, Path(td)/"root", Path(td)/"cache", policy=SandboxPolicy(mode="auto"))
    stems = [b for b in manifest.blocks if isinstance(b, StemPlotNode)]
    good = sum(1 for b in stems if b.id in s2.artifacts)
    diags = len(s2.diagnostics)
    # one block renders, the other is refused by AST guard (as diagnostic)
    ok = good == 1 and diags == 1
    record("I-03", "failing fence in document degrades to a diagnostic; rest retained",
           "PASS" if ok else "FAIL",
           {"artifacts": good, "diagnostics": diags,
            "reader_message": s2.diagnostics[0].reader_message if s2.diagnostics else None})

# X-01: strict_bwrap with no bwrap on host -> SandboxEnvironmentError -> diagnostic
import uape_layout.stem_runner as sr
from shutil import which as real_which
def fake_which(name):
    if name in ("bwrap", "prlimit"): return None
    return real_which(name)
old = sr.shutil.which
sr.shutil.which = fake_which
try:
    with tempfile.TemporaryDirectory() as td:
        code = "import matplotlib.pyplot as plt\nplt.plot([0,1],[0,1])\n"
        node, res, _ = render_code(code, td, "strict_no_bwrap", "strict_bwrap")
        ok = (not res.artifacts) and res.diagnostics and "sandbox" in res.diagnostics[0].summary.lower()
        record("X-01", "strict_bwrap with no sandbox binaries -> diagnostic", "PASS" if ok else "FAIL",
               {"summary": res.diagnostics[0].summary if res.diagnostics else None})
finally:
    sr.shutil.which = old

# X-02: worker timeout — force a small wall timeout on a heavy plot
with tempfile.TemporaryDirectory() as td:
    code = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
            "fig, ax = plt.subplots(figsize=(16, 12))\n"
            "ax.plot(np.random.rand(20000000), np.random.rand(20000000))\n"
            "ax.set_title('heavy')\n")
    # monkey-patch policy by wrapping with a small timeout using SandboxPolicy
    from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks as r_sb
    from uape_layout.schema import DocumentManifest, StemPlotNode
    pol = SandboxPolicy(mode="auto", wall_timeout_seconds=5)
    node = StemPlotNode(id="stm_heavy", code=code)
    res = r_sb(DocumentManifest(blocks=[node]), Path(td)/"root", Path(td)/"cache", policy=pol)
    ok = (not res.artifacts) and res.diagnostics
    record("X-02", "wall-timeout kills worker deterministically", "PASS" if ok else "FAIL",
           {"artifact": node.id in res.artifacts,
            "stderr": (res.diagnostics[0].stderr_excerpt if res.diagnostics else "")[:200]})

# X-03: memory limit — huge array against tiny cap
pol = SandboxPolicy(mode="auto", memory_limit_bytes=64 * 1024 * 1024)  # 64MB
with tempfile.TemporaryDirectory() as td:
    code = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
            "x = np.zeros(200_000_000, dtype=np.float64)  # 1.6 GB")
    from uape_layout.schema import DocumentManifest, StemPlotNode
    from uape_layout.stem_runner import render_stem_blocks as r_sb
    node = StemPlotNode(id="stm_mem", code=code)
    res = r_sb(DocumentManifest(blocks=[node]), Path(td)/"root", Path(td)/"cache", policy=pol)
    ok = (not res.artifacts) and res.diagnostics
    record("X-03", "memory limit refuses oversized allocation", "PASS" if ok else "FAIL",
           {"artifact": node.id in res.artifacts,
            "stderr": (res.diagnostics[0].stderr_excerpt if res.diagnostics else "")[:200]})

# X-04: corrupt cache -> cache revalidated, fresh render
import tempfile
from uape_layout.stem_runner import compute_stem_cache_key
with tempfile.TemporaryDirectory() as td:
    tdp = Path(td)
    code = "import matplotlib.pyplot as plt\nplt.plot([0,1],[0,1])\n"
    node = StemPlotNode(id="stm_corrupt", code=code)
    res1 = render_code(code, tdp, "corrupt_test")[1]
    key = compute_stem_cache_key(code)
    cache_dir = tdp / "cache"
    (cache_dir / f"{key}.svg").write_text("broken", encoding="utf-8")
    node2 = StemPlotNode(id="stm_corrupt2", code=code)
    res2 = __import__("uape_layout.stem_runner", fromlist=["render_stem_blocks"]).render_stem_blocks(
        __import__("uape_layout.schema", fromlist=["DocumentManifest"]).DocumentManifest(blocks=[node2]),
        tdp/"root2", tdp/"cache", policy=SandboxPolicy(mode="auto"))
    ok = (node2.id in res2.artifacts) and not res2.artifacts[node2.id].from_cache
    record("X-04", "corrupt cache revalidated and re-rendered", "PASS" if ok else "FAIL",
           {"from_cache": res2.artifacts[node2.id].from_cache if node2.id in res2.artifacts else None})

# X-05: >100k data points refused fast and clean (guard, not MemoryError crash)
with tempfile.TemporaryDirectory() as td:
    code = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
            "fig, ax = plt.subplots(figsize=(2, 2))\n"
            "ax.plot(np.random.rand(150000), np.random.rand(150000))\n"
            "ax.set_title('huge')\n")
    t0_x5 = time.perf_counter()
    node, res, elapsed_x5 = render_code(code, td, "huge")
    diag_x5 = res.diagnostics[0] if res.diagnostics else None
    ok_x5 = (not res.artifacts) and "data points" in ((diag_x5.stderr_excerpt if diag_x5 else "") or "")
    record("X-05", ">100k data points refused cleanly (guard, not MemoryError)",
           "PASS" if ok_x5 else "FAIL",
           {"elapsed_ms": round(elapsed_x5, 1),
            "excerpt_tail": ((diag_x5.stderr_excerpt if diag_x5 else "") or "")[-160:],
            "diagnostics": len(res.diagnostics)})

# P-01: timing across corpus (repeat of the "short" corpus shapes)
def perf_timing():
    import random
    r = random.Random(11)
    durations = []
    n_ok = 0
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for i in range(10):
            code = (f"import matplotlib.pyplot as plt\n"
                    f"ax = plt.subplot()\n"
                    f"ax.bar(['A','B','C'], [{r.randint(1,100)}, {r.randint(1,100)}, {r.randint(1,100)}])\n"
                    f"ax.set_title('Chart {i}')\n")
            node, res, elapsed = render_code(code, tdp, f"timing{i}")
            if node.id in res.artifacts and not res.diagnostics:
                durations.append(elapsed)
                n_ok += 1
    ok = n_ok == 10
    record("P-01", "render timing distribution (10 charts)", "PASS" if ok else "FAIL",
           {"p50_ms": sorted(durations)[len(durations)//2] if durations else None,
            "min_ms": min(durations) if durations else None,
            "max_ms": max(durations) if durations else None,
            "n": len(durations), "n_ok": n_ok})
perf_timing()

# P-02: peak RSS during a render, measured inside a fresh child process
def peak_memory():
    import subprocess
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "memprobe_child.py")],
                       capture_output=True, text=True)
    peak_kb = None
    for line in r.stdout.splitlines():
        if line.startswith("peak_kb:"):
            peak_kb = int(line.split(":", 1)[1].strip())
    record("P-02", "peak RSS during render (10k-point plot, auto mode)",
           "PASS" if peak_kb and peak_kb > 0 else "FAIL",
           {"peak_kb": peak_kb, "stderr": (r.stderr if r.returncode else "")[-200:]})
peak_memory()

print("integration/perf recording done")
