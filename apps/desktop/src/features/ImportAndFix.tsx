import { useCallback, useState } from "react";
import { open } from "@tauri-apps/plugin-dialog";
import { FolderUp } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CodeMirrorEditor } from "@/components/CodeMirrorEditor";
import { api, type ImportReport, type StudioState, type ValidationEntry } from "@/lib/api";

export function ImportAndFix({ state, onChanged }: { state: StudioState; onChanged: () => void }) {
  const [report, setReport] = useState<ImportReport | null>(null);
  const [diagnostics, setDiagnostics] = useState<ValidationEntry[]>([]);
  const [draft, setDraft] = useState("# Chapter\n\nEdit content here (Tier 2).\n");
  const [busy, setBusy] = useState(false);

  const pickContentFolder = useCallback(async () => {
    // B3.3: Tauri native directory/multi-file dialog — a .md file and its
    // assets/ subfolder are staged together by the sidecar.
    const selected = await open({ directory: true, multiple: false });
    if (typeof selected === "string") {
      setDraft((d) => `${d}\n<!-- staged folder: ${selected} -->\n`);
    }
  }, []);

  const runTier1 = useCallback(async () => {
    setBusy(true);
    try {
      const res = await api.sanitize("draft.md", draft);
      setDiagnostics(res.entries);
      await onChanged();
    } finally {
      setBusy(false);
    }
  }, [draft, onChanged]);

  const runFullImport = useCallback(async () => {
    setBusy(true);
    try {
      const rep = await api.runImport();
      setReport(rep);
      setDiagnostics([...rep.errors, ...rep.rejections]);
      await onChanged();
    } finally {
      setBusy(false);
    }
  }, [onChanged]);

  return (
    <div className="space-y-4" aria-label="Import & Tier-1/2 Fix">
      <Card>
        <CardHeader>
          <CardTitle>Stage content</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-2">
          <Button onClick={() => void pickContentFolder()}>
            <FolderUp className="size-4" /> Choose content folder (native dialog)
          </Button>
          <Button variant="outline" onClick={() => void runTier1()} disabled={busy}>
            Run Tier-1 sanitize
          </Button>
          <Button variant="outline" onClick={() => void runFullImport()} disabled={busy}>
            Run import (full pipeline)
          </Button>
          <Badge variant="secondary">{state.import_.sources.length} staged source(s)</Badge>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Tier-2 editor (inline diagnostics)</CardTitle>
        </CardHeader>
        <CardContent>
          <CodeMirrorEditor value={draft} onChange={setDraft} diagnostics={diagnostics} />
        </CardContent>
      </Card>

      {report && (
        <Alert variant={report.status === "clean" ? "default" : "destructive"}>
          <AlertTitle>Import status: {report.status}</AlertTitle>
          <AlertDescription>
            {report.files_processed} file(s) · {report.links_extracted} link(s) ·{" "}
            {report.figures_detected} figure(s). Candidates are NEVER auto-accepted (INV-007).
          </AlertDescription>
        </Alert>
      )}
    </div>
  );
}
