import { useMemo } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { markdown } from "@codemirror/lang-markdown";
import { linter, type Diagnostic } from "@codemirror/lint";

import { type ValidationEntry } from "@/lib/api";

interface CodeMirrorEditorProps {
  value: string;
  onChange?: (value: string) => void;
  /** Tier-1/Tier-2 + CWC diagnostics mapped from run_import() */
  diagnostics: ValidationEntry[];
}

function lineColOf(entry: ValidationEntry): { line: number; col: number } {
  // Reason text carries "line N, column M" coordinates from the ingestion
  // contract (ADR-0001) — extract when present, else flag line 1.
  const match = /line (\d+), column (\d+)/.exec(entry.reason);
  if (!match) return { line: 1, col: 1 };
  return { line: Number(match[1]), col: Number(match[2]) };
}

function offsetFor(value: string, line: number, col: number): number {
  const lines = value.split("\n");
  let from = 0;
  for (let l = 1; l < line && l <= lines.length; l++) from += lines[l - 1].length + 1;
  from = Math.min(from + col - 1, Math.max(0, value.length - 1));
  return Math.max(0, from);
}

export function CodeMirrorEditor({ value, onChange, diagnostics }: CodeMirrorEditorProps) {
  const lintSource = useMemo(() => {
    return linter(() => {
      const out: Diagnostic[] = [];
      for (const entry of diagnostics) {
        const { line, col } = lineColOf(entry);
        const from = offsetFor(value, line, col);
        out.push({
          from,
          to: Math.min(from + 1, value.length),
          severity: "error",
          message: `${entry.file}${entry.block ? ` [${entry.block}]` : ""}: ${entry.reason}`,
        });
      }
      return out;
    });
  }, [diagnostics, value]);

  return (
    <div className="overflow-hidden rounded-md border" aria-label="Tier-2 markdown editor">
      <CodeMirror
        value={value}
        height="420px"
        extensions={[markdown(), lintSource]}
        onChange={(v) => onChange?.(v)}
        basicSetup={{ foldGutter: false }}
      />
    </div>
  );
}
