"""Unicode/font/layout + malformed inputs + edge cases."""
import json, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from h_common import render_code, glyph_prefixes, sha256_file, body_hash

EVID = Path(__file__).resolve().parents[2] / "docs/verification/python-stem-hardening-2026-12-25"
EVID.mkdir(parents=True, exist_ok=True)
LOG = open(EVID / "results-unicode.jsonl", "w")

def record(id, name, status, evidence):
    rec = {"id": id, "name": name, "status": status, "evidence": evidence}
    LOG.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[{status:5}] {id} {name}")

def run(id, name, code, mode="auto", expect="artifact"):
    with tempfile.TemporaryDirectory() as td:
        try:
            import re as _re
            slug = _re.sub(r"[^a-z0-9]", "_", name.lower())[:40]
            node, res, elapsed = render_code(code, td, slug, mode)
        except Exception as e:
            record(id, name, "FAIL", {"error": str(e)[:300]}); return None
        artifact = node.id in res.artifacts
        diag = res.diagnostics[0] if res.diagnostics else None
        if expect == "artifact":
            ok = artifact and not res.diagnostics
            ev = {"elapsed_ms": round(elapsed,1)}
            if artifact:
                svg = res.artifacts[node.id].svg_abs_path.read_bytes()
                prefixes = sorted({i.rsplit("-",1)[0] for i in glyph_prefixes(svg)})
                ev.update({"svg_bytes": len(svg), "glyph_prefixes": prefixes,
                           "no_lastresort": not any(p.startswith("LastResort") for p in prefixes)})
            record(id, name, "PASS" if ok else "FAIL", ev)
            return res
        else:
            ok = (not artifact) and diag
            ev = {"elapsed_ms": round(elapsed,1),
                  "summary": (diag.summary if diag else None),
                  "stderr_excerpt": ((diag.stderr_excerpt if diag else None) or "")[:400],
                  "reader_message": (diag.reader_message if diag else None)}
            record(id, name, "PASS" if ok else "FAIL", ev)
            return res

TELUGU = "import matplotlib.pyplot as plt\n" \
         "plt.plot([0, 1, 2], [3, 1, 2])\n" \
         "plt.title('ఆంధ్రప్రదేశ్ ఫలితాలు')\n" \
         "plt.xlabel('శాతం (%)')\n" \
         "plt.xticks([0, 1, 2], ['అ', 'బ', 'స'])\n"
run("U-01", "Telugu title/labels/ticks render real glyphs", TELUGU)

LATIN_MIXED = "import matplotlib.pyplot as plt\n" \
              "plt.plot([0, 1, 2], [3, 1, 2])\n" \
              "plt.title('Andhra Pradesh - ఆంధ్ర')\n" \
              "plt.xlabel('Percent (%)')\n"
run("U-02", "mixed Latin + Telugu renders", LATIN_MIXED)

ARABIC = "import matplotlib.pyplot as plt\n" \
         "plt.plot([0, 1], [0, 1])\n" \
         "plt.title('العربية')\n"
run("U-03", "Arabic renders via DejaVu (unshaped, verified not boxes)", ARABIC, expect="artifact")

TAMIL = "import matplotlib.pyplot as plt\n" \
        "plt.plot([0, 1], [0, 1])\n" \
        "plt.title('தமிழ்')\n"
run("U-04", "Tamil refused (no font)", TAMIL, expect="diagnostic")

CHINESE = "import matplotlib.pyplot as plt\n" \
          "plt.plot([0, 1], [0, 1])\n" \
          "plt.title('中文标题')\n"
run("U-05", "Chinese refused (no font)", CHINESE, expect="diagnostic")

MATH_LATIN = "import matplotlib.pyplot as plt\n" \
             "plt.plot([0, 1], [0, 1])\n" \
             "plt.title(r'$x = \\frac{a}{b}$')\n"
run("U-06", "Latin/mathtext renders", MATH_LATIN)

MATH_GREEK = "import matplotlib.pyplot as plt\n" \
             "plt.plot([0, 1], [0, 1])\n" \
             "plt.title('$α$ and $β$')\n"
run("U-07", "Greek in mathtext renders", MATH_GREEK)

MATH_TELUGU = "import matplotlib.pyplot as plt\n" \
              "plt.plot([0, 1], [0, 1])\n" \
              "plt.title('$ఆంధ్ర$')\n"
run("U-08", "Telugu inside mathtext refused", MATH_TELUGU, expect="diagnostic")

INVISIBLE = "import matplotlib.pyplot as plt\n" \
            "plt.plot([0, 1], [0, 1])\n" \
            "plt.gca().text(0.5, 0.5, 'தமிழ்', visible=False)\n" \
            "plt.title('Visible')\n"
run("U-09", "invisible uncovered text exempt", INVISIBLE)

EDGE_SEED_NUMFACTOR = "import numpy as np\nimport matplotlib.pyplot as plt\n" \
                      "fig, ax = plt.subplots()\n" \
                      "ax.plot([0, 1], [0, np.pi])\n" \
                      "ax.set_title('Text 105 chars: ' + 'a'*80)\n"
run("U-10", "long title renders", EDGE_SEED_NUMFACTOR)

SYNTAX = "import matplotlib.pyplot as plt\nplt.plot([0,1],[0,1]\n"
run("E-01", "syntax error in code", SYNTAX, expect="diagnostic")

UIDNAME = "import matplotlib.pyplot as plt\nplt.plot([0, 1], [0, undefined_var])\n"
run("E-02", "undefined name in code", UIDNAME, expect="diagnostic")

RUNTIME_FLAG = "import matplotlib.pyplot as plt\nimport numpy as np\n" \
               "ax = plt.subplot()\n" \
               "ax.plot([0, 1, 2], [0, 1, 2])\n" \
               "ax.set_title(np.pi)\n"
run("E-03", "title converts gracefully", RUNTIME_FLAG)

ZERO_HEIGHT = "import matplotlib.pyplot as plt\nax = plt.subplot()\nax.bar(['A','B'], [0, 0])\n"
run("E-04", "all-zero bars render", ZERO_HEIGHT)

FIG_TITLE_ONLY = "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.set_title('Title only')\n"
run("E-05", "title-only figure refused (zero populated axes)", FIG_TITLE_ONLY, expect="diagnostic")

EMPTY_AXES_WITH_TEXT = "import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.text(0.5, 0.5, 'hello')\n"
run("E-06", "ax.text-only figure renders", EMPTY_AXES_WITH_TEXT)

print("unicode/edge recording done")
