"""python-stem hardening harness — functional + rendering + determinism.

Every check appends a record to EVID/results-core.jsonl via record().
"""
import json, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from h_common import render_code, glyph_prefixes, png_size, sha256_file, body_hash

EVID = Path(__file__).resolve().parents[2] / "docs/verification/python-stem-hardening-2026-12-25"
EVID.mkdir(parents=True, exist_ok=True)
LOG = open(EVID / "results-core.jsonl", "w")
TMP = Path(tempfile.mkdtemp(prefix="stm-hard-"))

def record(id, name, status, evidence):
    rec = {"id": id, "name": name, "status": status, "evidence": evidence}
    LOG.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[{status:5}] {id} {name}")

def run(id, name, code, mode="auto", palette=None, expect="artifact", timeout_ok=True):
    """One render; verify expectations. expect: artifact|diagnostic."""
    t0 = time.perf_counter()
    try:
        import re as _re
        slug = _re.sub(r"[^a-z0-9]", "_", name.lower())[:40]
        node, res, elapsed = render_code(code, TMP, slug, mode, palette)
    except Exception as e:
        record(id, name, "FAIL", {"error": str(e)[:300]})
        return None
    elapsed_wall = (time.perf_counter() - t0) * 1000.0
    artifact = node.id in res.artifacts
    diag = res.diagnostics[0] if res.diagnostics else None
    if expect == "artifact":
        ok = artifact and not res.diagnostics
        evidence = {"elapsed_ms": round(elapsed_wall,1)}
        if artifact:
            svg = res.artifacts[node.id].svg_abs_path.read_bytes()
            png = res.artifacts[node.id].alpha_png_path.read_bytes()
            evidence.update({
                "svg_bytes": len(svg), "png_bytes": len(png),
                "svg_sha": sha256_file(res.artifacts[node.id].svg_abs_path),
                "png_sha": sha256_file(res.artifacts[node.id].alpha_png_path),
                "png_size": list(png_size(res.artifacts[node.id].alpha_png_path)),
                "glyph_defs": len(glyph_prefixes(svg)),
                "glyph_prefixes": sorted({i.rsplit("-",1)[0] for i in glyph_prefixes(svg)}),
                "elapsed_first": round(res.artifacts[node.id].elapsed_ms, 1),
                "from_cache": res.artifacts[node.id].from_cache,
            })
        record(id, name, "PASS" if ok else "FAIL", evidence)
        return res
    else:  # expect diagnostic
        ok = (not artifact) and diag
        evidence = {"elapsed_ms": round(elapsed_wall,1), "diagnostics": len(res.diagnostics),
                    "stderr_excerpt": (diag.stderr_excerpt[:400] if diag else None),
                    "summary": (diag.summary if diag else None),
                    "reader_message": (diag.reader_message if diag else None)}
        record(id, name, "PASS" if ok else "FAIL", evidence)
        return res

# ---- Functional correctness
LINE = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
        "x = np.linspace(0, 2 * np.pi, 100)\n"
        "y = np.sin(x) + 0.05 * np.random.rand(100)\n"
        "fig, ax = plt.subplots(figsize=(4, 2.5))\n"
        "ax.plot(x, y, label='Noisy Sine')\n"
        "ax.set_title('Deterministic Waveform')\n"
        "ax.legend()\nplt.show()\nplt.close('all')\n")
run("F-01", "default line chart renders with real glyphs", LINE)

BAR = ("import matplotlib.pyplot as plt\n"
       "ax = plt.subplot()\n"
       "ax.bar(['A','B','C'], [3.2, 4.5, 2.9])\n"
       "ax.set_title('Branches')\n")
run("F-02", "bar chart renders", BAR)

SCATTER = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
           "fig, ax = plt.subplots()\n"
           "ax.scatter([1,2,3], [4,5,3])\n"
           "ax.set_xlim(0, 4)\n"
           "ax.set_ylim(0, 6)\n")
run("F-03", "scatter chart renders", SCATTER)

IMSHOW = ("import matplotlib.pyplot as plt\nimport numpy as np\n"
          "fig, ax = plt.subplots()\n"
          "ax.imshow(np.random.rand(5, 5))\n"
          "ax.set_title('imshow')\n")
run("F-04", "imshow renders", IMSHOW)

SUB = ("import matplotlib.pyplot as plt\n"
       "fig, axes = plt.subplots(2, 2, figsize=(6, 4))\n"
       "axes[0,0].plot([0,1],[0,1])\n"
       "axes[0,1].hist([1,2,2,3,4,5], bins=10)\n"
       "axes[1,0].scatter([1,2,3],[1,2,3])\n"
       "axes[1,1].bar(['a','b'],[1,2])\n")
run("F-05", "2x2 subplots render", SUB)

# Determinism: identical run twice in fresh dirs
def identity_check():
    h = []
    for tag in ("a", "b"):
        with tempfile.TemporaryDirectory() as td:
            node, res, _ = render_code(LINE, td, "det")
            if node.id not in res.artifacts:
                h.append(None); continue
            h.append(body_hash(res.artifacts[node.id].svg_abs_path.read_bytes(),
                                res.artifacts[node.id].alpha_png_path.read_bytes()))
    record("F-06", "repeat renders byte-identical", "PASS" if h[0] and h[0] == h[1] else "FAIL",
           {"hash": h[0]})
identity_check()

# Cache reuse: same cache dir, 2nd render from cache
def cache_check():
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        node, res, _ = render_code(LINE, tdp, "cached1")
        first = res.artifacts[node.id]
        # same cache dir, new root/block id
        node2, res2, _ = render_code(LINE, tdp, "cached2")
        second = res2.artifacts[node2.id]
        ok = second.from_cache and (sha256_file(first.svg_abs_path) == sha256_file(second.svg_abs_path))
        record("F-07", "cache reuse returns identical artifacts from_cache=True",
               "PASS" if ok else "FAIL",
               {"from_cache": second.from_cache, "svg_identical": sha256_file(first.svg_abs_path)==sha256_file(second.svg_abs_path)})
cache_check()

# AST violation
run("F-08", "AST violation (import os) refused",
    "import os\nprint(os.getcwd())\n", expect="diagnostic")

run("F-09", "no-figure code refused",
    "import matplotlib.pyplot as plt\n"
    "fig = plt.figure(num=1)\n"
    "plt.close(1)\n", expect="diagnostic")

run("F-10", "empty axes refused",
    "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nplt.xlabel('empty')\n",
    expect="diagnostic")

run("F-11", "palette override renders deterministically",
    "import matplotlib.pyplot as plt\nax = plt.subplot()\nax.bar(['A','B','C'],[3.2, 4.5, 2.9])\n",
    palette="okabe_ito")

run("F-12", "unknown palette refused",
    "import matplotlib.pyplot as plt\nax = plt.subplot()\nax.bar(['A','B'],[1,2])\n",
    palette="not_a_palette", expect="diagnostic")

run("F-13", "no-figure-close-issue: code that never closes renders",
    "import matplotlib.pyplot as plt\nplt.plot([0,1],[0,1])\n", expect="artifact")

run("F-14", "single data point renders",
    "import matplotlib.pyplot as plt\nplt.plot([1], [2])\n", expect="artifact")

run("F-15", "runtime error stays bounded diagnostic",
    "import matplotlib.pyplot as plt\nplt.plot([0,1],[0,1])\n1/0\n", expect="diagnostic")

run("F-16", "empty sibling + one populated still draws",
    "import matplotlib.pyplot as plt\nplt.figure()\n"
    "plt.figure(); plt.plot([0,1],[0,1])\n", expect="artifact")

run("F-17", "multi-figure refused",
    "import matplotlib.pyplot as plt\nplt.figure(); plt.plot([0,1],[0,99])\n"
    "plt.figure(); plt.plot([0,1],[0,1])\n", expect="diagnostic")

print("core recording done")
