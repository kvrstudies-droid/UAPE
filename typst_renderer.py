import json
import shutil
import sysconfig
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import typst

from uape_layout.schema import DocumentManifest
from uape_layout.stage3_processor import Stage3BatchResult

EPOCH_ZERO = datetime.fromtimestamp(0, timezone.utc)


def resolve_master_template(template_path: Optional[Path] = None) -> Path:
    """Resolve an explicit template or the bundled wheel/checkout default."""
    if template_path is not None:
        return Path(template_path).resolve()

    candidates = (
        Path(__file__).resolve().parent / "master.typ",
        Path(sysconfig.get_path("data")) / "share" / "uape_layout" / "master.typ",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Bundled master.typ not found; pass template_path explicitly or reinstall the wheel."
    )


@dataclass(frozen=True)
class TypstCompileOutput:
    pdf_bytes: bytes
    pdf_path: Optional[Path]
    block_probes: List[Dict[str, Any]]
    paragraph_bounds: List[Dict[str, Any]]


class TypstMasterRenderer:
    """
    Wraps typst.Compiler (typst >= 0.15.2) to render Stage3BatchResult via master.typ.
    Stages master.typ inside typst_root_dir, passes serialized JSON via sys_inputs,
    queries <probe> and <p_bound> markers against the memoized compilation state,
    and optionally emits ISO 19005-2 PDF/A-2u output.
    """

    def __init__(
        self,
        template_path: Optional[Path] = None,
        typst_root_dir: Optional[Path] = None,
        font_paths: Optional[List[Path]] = None,
        ignore_system_fonts: bool = False,
        package_path: Optional[Path] = None,
    ) -> None:
        self.template_path = resolve_master_template(template_path)
        self.typst_root = Path(typst_root_dir if typst_root_dir is not None else "output/typst_root").resolve()
        self.typst_root.mkdir(parents=True, exist_ok=True)

        self.staged_template = self.typst_root / "master.typ"
        if self.template_path != self.staged_template:
            shutil.copy2(self.template_path, self.staged_template)

        self.compiler = typst.Compiler(
            root=str(self.typst_root),
            font_paths=[str(p.resolve()) for p in (font_paths or [])],
            ignore_system_fonts=ignore_system_fonts,
            package_path=str(package_path.resolve()) if package_path else None,
            package_cache_path=str(package_path.resolve()) if package_path else None,
        )

    def render(
        self,
        stage3_result: Stage3BatchResult,
        output_pdf_path: Optional[Path] = None,
        layout_state: Optional[Dict[str, Any]] = None,
        archival_pdfa: bool = False,
        collect_probes: bool = True,
    ) -> TypstCompileOutput:
        manifest: DocumentManifest = stage3_result.manifest
        sys_inputs: Dict[str, str] = {
            "ir_json": manifest.model_dump_json(),
            "doc_title": manifest.doc_title,
            "layout_state": json.dumps(layout_state, ensure_ascii=False)
            if layout_state is not None
            else "",
        }

        compile_kwargs: Dict[str, Any] = {
            "input": str(self.staged_template),
            "format": "pdf",
            "sys_inputs": sys_inputs,
            "timestamp": EPOCH_ZERO,
        }
        if archival_pdfa:
            compile_kwargs["pdf_standards"] = ["a-2u"]

        pdf_bytes: bytes = self.compiler.compile(**compile_kwargs)

        written_path: Optional[Path] = None
        if output_pdf_path is not None:
            written_path = output_pdf_path.resolve()
            written_path.parent.mkdir(parents=True, exist_ok=True)
            written_path.write_bytes(pdf_bytes)

        block_probes: List[Dict[str, Any]] = []
        paragraph_bounds: List[Dict[str, Any]] = []
        if collect_probes:
            raw_probes = self.compiler.query(
                selector="<probe>",
                field="value",
            )
            block_probes = json.loads(raw_probes)

            raw_bounds = self.compiler.query(
                selector="<p_bound>",
                field="value",
            )
            paragraph_bounds = json.loads(raw_bounds)

        return TypstCompileOutput(
            pdf_bytes=pdf_bytes,
            pdf_path=written_path,
            block_probes=block_probes,
            paragraph_bounds=paragraph_bounds,
        )
