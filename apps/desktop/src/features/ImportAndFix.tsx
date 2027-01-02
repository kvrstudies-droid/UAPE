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
  const [folderPath, setFolderPath] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pickContentFolder = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const selected = await open({ directory: true, multiple: false });
      if (typeof selected === "string" && selected.trim()) {
        await api.stageFolder(selected);
        await onChanged();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }, [onChanged]);

  const stageFromPath = useCallback(async () => {
    if (!folderPath.trim()) {
      setError("Enter a folder path to stage.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.stageFolder(folderPath.trim());
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }, [folderPath, onChanged]);

  const runTier1 = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.sanitize("draft.md", draft);
      setDiagnostics(res.entries);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }, [draft, onChanged]);

  const runFullImport = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const rep = await api.runImport();
      setReport(rep);
      setDiagnostics([...rep.errors, ...rep.rejections]);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }, [onChanged]);

  return (
    <div className="space-y-4" aria-label="Import & Tier-1/2 Fix">
      {error && (
        <Alert variant="destructive">
          <AlertTitle>Import error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Stage content</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button onClick={() => void pickContentFolder()} disabled={busy}>
              <FolderUp className="size-4" /> Choose content folder (native dialog)
            </Button>
            <Button variant="outline" onClick={() => void runTier1()} disabled={busy}>
              Run Tier-1 sanitize
            </Button>
            <Button variant="outline" onClick={() => void runFullImport()} disabled={busy}>
              Run import (full pipeline)
            </Button>
            <Badge variant="secondary">{state.import.sources.length} staged source(s)</Badge>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              aria-label="Content folder path"
              placeholder="Or enter folder path (e.g. import)"
              value={folderPath}
              onChange={(e) => setFolderPath(e.target.value)}
              className="h-9 min-w-[240px] flex-1 rounded-md border bg-background px-3 text-sm"
            />
            <Button variant="secondary" onClick={() => void stageFromPath()} disabled={busy}>
              Stage folder
            </Button>
          </div>
          {state.import.sources.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {state.import.sources.map((src, idx) => (
                <Badge key={idx} variant="outline" className="text-xs">
                  {String((src as Record<string, unknown>).name ?? `source-${idx + 1}`)}
                </Badge>
              ))}
            </div>
          )}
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
