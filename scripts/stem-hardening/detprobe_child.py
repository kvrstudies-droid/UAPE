import resource, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from h_common import render_code, sha256_file
code = "import matplotlib.pyplot as plt\nimport numpy as np\n"
code += "x = np.linspace(0, 6.28, 200)\n"
code += "fig, ax = plt.subplots(figsize=(5, 3))\n"
code += "ax.plot(x, np.sin(x))\n"
code += "ax.set_title(\"E2E det\")\n"
code += "plt.close(\"all\")\n"
td = tempfile.mkdtemp()
node, res, _ = render_code(code, td, "det" + sys.argv[1])
rec = res.artifacts[node.id]
print("png_sha256:", sha256_file(rec.alpha_png_path))
