"""Minimal, non-production smoke fixtures for P-02/P-03 Cycle 2 probes."""
from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

import schemdraw
import schemdraw.elements as elements
from rdkit import Chem
from rdkit.Chem import Draw


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="stem-c2-smoke-") as directory:
        root = Path(directory)
        hashes: dict[str, str] = {}
        for index in range(2):
            drawing = schemdraw.Drawing(show=False)
            drawing += elements.Resistor()
            drawing += elements.Line().right()
            path = root / f"circuit-{index}.svg"
            drawing.save(path)
            hashes[f"schemdraw-{index}"] = digest(path.read_bytes())

        molecule = Chem.MolFromSmiles("CCO")
        assert molecule is not None
        for index in range(2):
            svg = Draw.MolToSVG(Chem.MolFromSmiles("CCO"))
            path = root / f"ethanol-{index}.svg"
            path.write_text(svg, encoding="utf-8")
            hashes[f"rdkit-{index}"] = digest(path.read_bytes())

        assert Chem.MolFromSmiles("not-smiles") is None
        print(f"schemdraw={schemdraw.__version__}")
        print(f"rdkit={Chem.rdBase.rdkitVersion}")
        for key, value in hashes.items():
            print(f"{key}={value}")
        print(f"schemdraw_repeat_identical={hashes['schemdraw-0'] == hashes['schemdraw-1']}")
        print(f"rdkit_repeat_identical={hashes['rdkit-0'] == hashes['rdkit-1']}")
        print("invalid_smiles_returns_none=True")


if __name__ == "__main__":
    main()
