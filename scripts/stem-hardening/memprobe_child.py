import resource, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from h_common import render_code
td = tempfile.mkdtemp()
code = "import matplotlib.pyplot as plt\nimport numpy as np\n"
code += "fig, ax = plt.subplots(figsize=(4, 3))\n"
code += "ax.plot(np.random.rand(10000), np.random.rand(10000))\n"
code += "ax.set_title('mem probe')\n"
node, res, elapsed = render_code(code, td, "memprobe")
print("peak_kb:", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
print("artifact:", node.id in res.artifacts)
print("elapsed_ms:", round(elapsed, 1))
