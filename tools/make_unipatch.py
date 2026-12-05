"""Make League Builder's shipped uniform patches: python tools/make_unipatch.py <finished folder> <start folder> <out folder>
Each of CAPHELMET/PANTS/UNIFORM.TEX in <finished folder> is diffed against the same file in <start folder> (the
parent's textures the Single-A pack copies) and written as <out folder>/<FILE>.unipatch."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fmlib.logos import Pack  # noqa: E402
from fmlib import unipatch  # noqa: E402

fin, start, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
for f in ("CAPHELMET.TEX", "PANTS.TEX", "UNIFORM.TEX"):
    a = os.path.join(fin, f)
    if not os.path.exists(a):
        continue
    data = unipatch.make(Pack(a), Pack(os.path.join(start, f)))
    with open(os.path.join(out, f.replace(".TEX", ".unipatch")), "wb") as fh:
        fh.write(data)
    print(f, len(data))
