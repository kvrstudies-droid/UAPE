from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional
import typst

try:
    from uape_layout.schema import DocumentManifest
    from uape_layout.stage3_processor import Stage3BatchResult
except ImportError:
    from schema import DocumentManifest
    from stage3_processor import Stage3BatchResult

EPOCH_ZERO = datetime.fromtimestamp(0, timezone.utc)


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
        template_path: Path,
        typst_root_dir: Path,
        font_paths: Optional[List[Path]] = None,
        ignore_system_fonts: bool = False,
        package_path: Optional[Path] = None,
    ) -> None:
        self.template_path = template_path.resolve()
        self.typst_root = typst_root_dir.resolve()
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
                input=str(self.staged_template),
                selector="<probe>",
                field="value",
                sys_inputs=sys_inputs,
            )
            block_probes = json.loads(raw_probes)

            raw_bounds = self.compiler.query(
                input=str(self.staged_template),
                selector="<p_bound>",
                field="value",
                sys_inputs=sys_inputs,
            )
            paragraph_bounds = json.loads(raw_bounds)

        return TypstCompileOutput(
            pdf_bytes=pdf_bytes,
            pdf_path=written_path,
            block_probes=block_probes,
            paragraph_bounds=paragraph_bounds,
        )
