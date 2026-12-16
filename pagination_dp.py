import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from line_split_auditor import SplitDefect
from uape_layout.schema import DocumentBlock, HeadingNode, MathSpan, ParagraphNode, TextSpan


@dataclass(frozen=True)
class PageGeometrySpec:
    # Defaults match master.typ (A4: 595.28 x 841.89 pt, margins 2.5cm V / 2.8cm H)
    page_width_pt: float = 595.28
    page_height_pt: float = 841.89
    margin_top_pt: float = 70.87
    margin_bottom_pt: float = 70.87
    margin_left_pt: float = 79.37
    margin_right_pt: float = 79.37

    @property
    def body_width_pt(self) -> float:
        return self.page_width_pt - self.margin_left_pt - self.margin_right_pt

    @property
    def body_height_pt(self) -> float:
        return self.page_height_pt - self.margin_top_pt - self.margin_bottom_pt

    @property
    def bottom_limit_y_pt(self) -> float:
        return self.page_height_pt - self.margin_bottom_pt


@dataclass(frozen=True)
class BlockMetric:
    id: str
    kind: str
    height_pt: float
    is_prose: bool
    keep_with_next: bool = False


@dataclass(frozen=True)
class PagePlan:
    start_idx: int
    end_idx: int
    calibrated_gap_pt: float
    leading_multiplier: float


def _paragraph_text(block: DocumentBlock) -> str:
    if not isinstance(block, ParagraphNode):
        return ""
    return "".join(span.text if isinstance(span, TextSpan) else " " if isinstance(span, MathSpan) else "" for span in block.spans).strip()


def _question_prompt(block: DocumentBlock) -> bool:
    return bool(re.match(r"^\[Q\d+[.\]]", _paragraph_text(block), re.IGNORECASE))


def _reader_metadata(block: DocumentBlock) -> bool:
    return bool(re.match(
        r"^(?:Ministry/body|Value|Source|Date|Target exam|Sections|Exam|Paper|Unit|Prior topics|Edition|Author|Subject|Exam targets)\s*:",
        _paragraph_text(block),
        re.IGNORECASE,
    ))


def _reader_groups(manifest_blocks: Sequence[DocumentBlock]) -> List[Tuple[int, int]]:
    groups: List[Tuple[int, int]] = []
    n = len(manifest_blocks)
    for idx, block in enumerate(manifest_blocks):
        if _question_prompt(block):
            end = idx + 1
            while end < n and not isinstance(manifest_blocks[end], HeadingNode) and not _question_prompt(manifest_blocks[end]):
                end += 1
            if end > idx + 1:
                groups.append((idx, end))
        elif isinstance(block, HeadingNode):
            end = idx + 1
            current_level = block.level
            while end < n and isinstance(manifest_blocks[end], HeadingNode) and manifest_blocks[end].level > current_level:
                current_level = manifest_blocks[end].level
                end += 1
            while end < n and _reader_metadata(manifest_blocks[end]):
                end += 1
            if end < n and not isinstance(manifest_blocks[end], HeadingNode):
                end += 1
            if end > idx + 1:
                groups.append((idx, end))
    return groups


def find_reader_group_breaks(
    manifest_blocks: Sequence[DocumentBlock],
    block_probes: List[Dict[str, Any]],
    geometry: PageGeometrySpec,
    nominal_gap_pt: float = 10.0,
) -> List[str]:
    """Move a split, page-sized reader group intact to the following page.

    Question prompts stay with their statements, options and answer. Headings
    stay with nested headings, short source/metadata lines and the first body
    block. Only groups that actually straddle pages and fit on one page are
    moved; ordinary DP boundaries remain advisory.
    """
    probes = {str(pr["id"]): pr for pr in block_probes}
    breaks: List[str] = []
    covered_until = -1
    for start, end in sorted(_reader_groups(manifest_blocks)):
        if start < covered_until:
            continue
        group = manifest_blocks[start:end]
        if any(block.id not in probes for block in group):
            continue
        group_probes = [probes[block.id] for block in group]
        pages = {int(pr.get("page", 1)) for pr in group_probes}
        if len(pages) < 2:
            continue
        if float(group_probes[0].get("y", geometry.margin_top_pt)) <= geometry.margin_top_pt + 2.0:
            continue
        height = sum(max(1.0, float(pr.get("height_pt", 12.0))) for pr in group_probes)
        height += max(0, len(group_probes) - 1) * nominal_gap_pt
        if height > geometry.body_height_pt - 10.0:
            continue
        breaks.append(group[0].id)
        covered_until = end
    return breaks


def find_redundant_reader_breaks(
    manifest_blocks: Sequence[DocumentBlock],
    block_probes: List[Dict[str, Any]],
    geometry: PageGeometrySpec,
    active_breaks: Sequence[str],
    nominal_gap_pt: float = 10.0,
) -> List[str]:
    """Release a reader break when the whole group now fits on the prior page."""
    probes = {str(pr["id"]): pr for pr in block_probes}
    group_by_id = {manifest_blocks[start].id: (start, end) for start, end in _reader_groups(manifest_blocks)}
    redundant: List[str] = []
    for block_id in active_breaks:
        if block_id not in group_by_id or block_id not in probes:
            continue
        start, end = group_by_id[block_id]
        group = manifest_blocks[start:end]
        if any(block.id not in probes for block in group):
            continue
        group_probes = [probes[block.id] for block in group]
        page = int(group_probes[0].get("page", 1))
        if page <= 1 or any(int(pr.get("page", 1)) != page for pr in group_probes):
            continue
        if float(group_probes[0].get("y", geometry.margin_top_pt)) > geometry.margin_top_pt + 5.0:
            continue
        previous = [
            probes[block.id] for block in manifest_blocks[:start]
            if block.id in probes and int(probes[block.id].get("page", 1)) == page - 1
        ]
        if not previous:
            continue
        bottom = max(float(pr.get("y", 0.0)) + float(pr.get("height_pt", 0.0)) for pr in previous)
        remaining = geometry.bottom_limit_y_pt - bottom
        height = sum(max(1.0, float(pr.get("height_pt", 12.0))) for pr in group_probes)
        height += max(0, len(group_probes) - 1) * nominal_gap_pt
        if remaining >= height + nominal_gap_pt + 15.0:
            redundant.append(block_id)
    return redundant


def probes_to_block_metrics(
    block_probes: List[Dict[str, Any]], manifest_blocks: Optional[Sequence[DocumentBlock]] = None
) -> List[BlockMetric]:
    by_id = {block.id: block for block in (manifest_blocks or [])}
    ordered = list(manifest_blocks or [])
    next_kind = {
        block.id: ordered[idx + 1].type if idx + 1 < len(ordered) else ""
        for idx, block in enumerate(ordered)
    }
    metrics: List[BlockMetric] = []
    for pr in block_probes:
        kind = str(pr.get("kind", "paragraph"))
        block_id = str(pr["id"])
        block = by_id.get(block_id)
        text = _paragraph_text(block) if block is not None else ""
        question_prompt = _question_prompt(block) if block is not None else False
        short_label = bool(text.endswith(":") and len(text) <= 160)
        before_list_or_table = bool(
            next_kind.get(block_id) in {"list", "table"} and len(text) <= 160 and text
        )
        metrics.append(
            BlockMetric(
                id=block_id,
                kind=kind,
                height_pt=max(1.0, float(pr.get("height_pt", 12.0))),
                is_prose=(kind in ("paragraph", "list")),
                keep_with_next=bool(question_prompt or short_label or before_list_or_table),
            )
        )
    return metrics


def solve_global_pagination(
    blocks: List[BlockMetric],
    page_height_pt: float,
    nominal_gap_pt: float = 10.0,
    min_gap_pt: float = 7.5,
    max_gap_pt: float = 14.0,
) -> Tuple[List[PagePlan], float]:
    """
    Shortest-path Dynamic Programming paginator over ordered top-level layout atoms.
    Enforces keep-with-next on headings, calibrates inter-block vertical spacing
    and prose leading within bounded typographic limits, and avoids underfull
    trailing chapter pages. Returns (page_plans, total_badness).
    """
    n = len(blocks)
    if n == 0:
        return [], 0.0

    inf = 1e18
    dp = [inf] * (n + 1)
    parent = [-1] * (n + 1)
    plan_for_edge: Dict[Tuple[int, int], PagePlan] = {}
    dp[0] = 0.0

    for j in range(1, n + 1):
        # Keep headings, question prompts and short list/table labels with
        # their following content instead of creating a nearly empty page.
        if j < n and (blocks[j - 1].kind == "heading" or blocks[j - 1].keep_with_next):
            continue

        for i in range(j - 1, -1, -1):
            count = j - i
            gaps = max(0, count - 1)
            raw_h = sum(blocks[k].height_pt for k in range(i, j))
            prose_h = sum(blocks[k].height_pt for k in range(i, j) if blocks[k].is_prose)

            min_h = raw_h - 0.06 * prose_h + gaps * min_gap_pt
            max_h = raw_h + 0.08 * prose_h + gaps * max_gap_pt
            nom_h = raw_h + gaps * nominal_gap_pt

            if min_h > page_height_pt and count > 1:
                break

            is_last_page = (j == n)
            if is_last_page:
                fill_ratio = nom_h / max(1.0, page_height_pt)
                underfull_pen = 0.0 if fill_ratio >= 0.30 else 8000.0 * ((0.30 - fill_ratio) ** 2)
                cost = underfull_pen + 0.1 * count
                gap_out = nominal_gap_pt
                lead_mult = 1.0
            else:
                deficit = page_height_pt - nom_h
                if deficit >= 0.0:
                    capacity = max(1.0, max_h - nom_h)
                    ratio = min(1.0, deficit / capacity)
                    unfilled = max(0.0, page_height_pt - max_h)
                    # Normalize residual whitespace in nominal line units so a small
                    # unavoidable gap (e.g. keep-with-next) is not a 1000+ penalty.
                    cost = 120.0 * (ratio ** 2) + 25.0 * ((unfilled / 12.0) ** 2)
                    gap_out = nominal_gap_pt + ratio * (max_gap_pt - nominal_gap_pt)
                    lead_mult = 1.0 + 0.08 * ratio
                else:
                    capacity = max(1.0, nom_h - min_h)
                    ratio = min(1.0, (-deficit) / capacity)
                    cost = 150.0 * (ratio ** 2)
                    gap_out = nominal_gap_pt - ratio * (nominal_gap_pt - min_gap_pt)
                    lead_mult = 1.0 - 0.06 * ratio

            if dp[i] + cost < dp[j]:
                dp[j] = dp[i] + cost
                parent[j] = i
                plan_for_edge[(i, j)] = PagePlan(
                    start_idx=i,
                    end_idx=j,
                    calibrated_gap_pt=round(gap_out, 3),
                    leading_multiplier=round(lead_mult, 4),
                )

    pages: List[PagePlan] = []
    curr = n
    while curr > 0:
        prev = parent[curr]
        if prev == -1:
            prev = curr - 1
            pages.append(PagePlan(prev, curr, nominal_gap_pt, 1.0))
        else:
            pages.append(plan_for_edge[(prev, curr)])
        curr = prev

    pages.reverse()
    total_badness = float(dp[n]) if dp[n] < inf else 10000.0
    return pages, round(total_badness, 3)


def schedule_contour_backfill(
    manifest_blocks: List[Dict[str, Any]],
    current_order: Optional[List[str]],
    probes_by_id: Dict[str, Dict[str, Any]],
    geom: PageGeometrySpec,
) -> Optional[List[str]]:
    """
    Detects contour-wrapped StemPlotNode blocks whose padded height exceeds the
    remaining vertical space on their landing page, and promotes fitting trailing
    prose blocks ahead of the figure so the current page fills cleanly before the
    contoured figure starts at the top of the next page.
    """
    by_id: Dict[str, Dict[str, Any]] = {str(b["id"]): b for b in manifest_blocks}
    order: List[str] = (
        [bid for bid in current_order if bid in by_id]
        if current_order
        else [str(b["id"]) for b in manifest_blocks]
    )

    changed = False
    idx = 0
    while idx < len(order):
        bid = order[idx]
        blk = by_id[bid]
        probe = probes_by_id.get(bid)
        if (
            blk.get("type") == "stem_plot"
            and blk.get("wrap_mode") == "contour"
            and probe is not None
        ):
            y_pos = float(probe.get("y", geom.margin_top_pt))
            remaining_h = geom.bottom_limit_y_pt - y_pos
            fig_h = float(blk.get("padded_height_pt") or blk.get("width_pt") or 200.0)

            if fig_h > remaining_h and remaining_h > 36.0:
                # Find trailing prose blocks that can backfill remaining_h
                promoted: List[str] = []
                used_h = 0.0
                scan = idx + 1
                while scan < len(order) and len(promoted) < 3:
                    cand_id = order[scan]
                    cand_blk = by_id[cand_id]
                    if cand_blk.get("type") not in ("paragraph", "list"):
                        break
                    # Estimate prose block height (~55 pt default if absorbed in prior pass)
                    cand_probe = probes_by_id.get(cand_id)
                    est_h = float(cand_probe["height_pt"]) if cand_probe else 55.0
                    if used_h + est_h + 10.0 <= remaining_h:
                        promoted.append(cand_id)
                        used_h += est_h + 10.0
                        scan += 1
                    else:
                        break

                if promoted:
                    remaining_order = [x for x in order if x not in promoted]
                    insert_at = remaining_order.index(bid)
                    order = (
                        remaining_order[:insert_at]
                        + promoted
                        + remaining_order[insert_at:]
                    )
                    changed = True
                    idx = insert_at + len(promoted) + 1
                    continue
        idx += 1

    return order if changed else None


def merge_pagination_and_split_overrides(
    existing_overrides: Dict[str, Dict[str, Any]],
    blocks: List[BlockMetric],
    page_plans: List[PagePlan],
    split_defects: List[SplitDefect],
) -> Dict[str, Dict[str, Any]]:
    """
    Produces monotonic, bounded `layout_state.overrides` entries from DP page plans
    and sub-paragraph split defect repairs.
    """
    updated: Dict[str, Dict[str, Any]] = {
        k: dict(v) for k, v in existing_overrides.items()
    }

    for plan in page_plans:
        # DP boundaries are advisory for ordinary flow. Typst already breaks
        # paragraphs/lists at their natural positions; forcing every planned
        # non-heading boundary can leave an almost empty page when measured
        # block heights differ from actual in-flow heights. Explicit split
        # defects below still force a break when a real orphan is detected.
        for k in range(plan.start_idx, plan.end_idx):
            blk = blocks[k]
            entry = updated.setdefault(blk.id, {})
            gap = round(plan.calibrated_gap_pt, 1)
            old_gap = entry.get("gap_after_pt")
            if old_gap is None or abs(gap - float(old_gap)) > 0.5:
                entry["gap_after_pt"] = gap
            if blk.is_prose:
                leading = round(plan.leading_multiplier, 2)
                old_leading = entry.get("leading_mult")
                if old_leading is None or abs(leading - float(old_leading)) > 0.02:
                    entry["leading_mult"] = leading

    # Repair multi-line orphan/widow and short runt defects via bounded leading nudges
    for defect in split_defects:
        entry = updated.setdefault(defect.block_id, {})
        curr_lead = float(entry.get("leading_mult", 1.0))
        if defect.defect_type == "orphan_lines":
            # Push paragraph cleanly to next page if only 1 line fit at bottom
            entry["page_break_before"] = True
        elif defect.defect_type in ("widow_lines", "short_runt"):
            # Tighten leading slightly (clamped >= 0.92) to pull trailing line back
            entry["leading_mult"] = round(max(0.92, curr_lead - 0.03), 4)

    return updated
