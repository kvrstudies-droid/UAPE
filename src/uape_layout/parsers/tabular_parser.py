import hashlib
from pathlib import Path
from typing import List, Optional

import openpyxl
import polars as pl

from uape_layout.schema import TableCell, TableNode, TextSpan


def _compute_fractional_widths(headers: List[str], rows: List[List[str]]) -> List[float]:
    """
    Computes bounded 95th-percentile character lengths per column (clamped to [4, 48])
    and normalizes them so the minimum column weight is 1.0 fr.
    """
    col_count = len(headers)
    raw_weights: List[float] = []
    for c in range(col_count):
        lengths = [len(headers[c])]
        for r in rows:
            if c < len(r):
                lengths.append(len(r[c]))
        lengths.sort()
        p95_idx = min(len(lengths) - 1, int(0.95 * len(lengths)))
        bounded = float(min(48, max(4, lengths[p95_idx])))
        raw_weights.append(bounded)

    min_w = min(raw_weights) if raw_weights else 1.0
    return [round(w / min_w, 3) for w in raw_weights]


def _dataframe_to_table_node(
    df: pl.DataFrame,
    source_name: str,
    default_lang: str = "en",
) -> TableNode:
    str_df = df.select([pl.col(c).cast(pl.String).fill_null("") for c in df.columns])
    headers = list(str_df.columns)
    rows_str: List[List[str]] = [list(row) for row in str_df.iter_rows()]
    col_widths = _compute_fractional_widths(headers, rows_str)

    header_cells = [
        TableCell(spans=[TextSpan(text=h, bold=True)], is_header=True)
        for h in headers
    ]
    body_cells = [
        [TableCell(spans=[TextSpan(text=val)]) for val in row]
        for row in rows_str
    ]
    digest = hashlib.sha256(f"{source_name}:{len(rows_str)}x{len(headers)}".encode()).hexdigest()[:8]
    return TableNode(
        id=f"tbl_0000_{digest}",
        lang=default_lang,
        headers=header_cells,
        rows=body_cells,
        column_widths=col_widths,
    )


def parse_csv_to_ir(csv_path: Path, default_lang: str = "en") -> List[TableNode]:
    df = pl.read_csv(csv_path, infer_schema_length=1000)
    return [_dataframe_to_table_node(df, csv_path.name, default_lang)]


def parse_xlsx_to_ir(
    xlsx_path: Path,
    sheet_name: Optional[str] = None,
    default_lang: str = "en",
) -> List[TableNode]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        target_sheets = [sheet_name] if sheet_name else wb.sheetnames
        tables: List[TableNode] = []
        for idx, sname in enumerate(target_sheets):
            ws = wb[sname]
            raw_rows = list(ws.iter_rows(values_only=True))
            if not raw_rows:
                continue
            headers = [str(cell) if cell is not None else f"Col_{i+1}" for i, cell in enumerate(raw_rows[0])]
            data_rows = [
                [str(cell) if cell is not None else "" for cell in r[: len(headers)]]
                for r in raw_rows[1:]
                if any(cell is not None for cell in r)
            ]
            col_widths = _compute_fractional_widths(headers, data_rows)
            digest = hashlib.sha256(f"{xlsx_path.name}:{sname}".encode()).hexdigest()[:8]
            tables.append(
                TableNode(
                    id=f"tbl_{idx:04d}_{digest}",
                    lang=default_lang,
                    headers=[TableCell(spans=[TextSpan(text=h, bold=True)], is_header=True) for h in headers],
                    rows=[[TableCell(spans=[TextSpan(text=v)]) for v in r] for r in data_rows],
                    column_widths=col_widths,
                )
            )
        return tables
    finally:
        wb.close()
