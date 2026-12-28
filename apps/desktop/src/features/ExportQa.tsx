import { useCallback, useState } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type ExportReceipt } from "@/lib/api";

export function ExportQa({ onChanged }: { onChanged: () => void }) {
  const [filename, setFilename] = useState("export.pdf");
  const [pdfa, setPdfa] = useState(true);
  const [receipt, setReceipt] = useState<ExportReceipt | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const exportPdf = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const out = await api.exportPdf(filename, pdfa);
      setReceipt(out);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }, [filename, pdfa, onChanged]);

  return (
    <div className="space-y-4" aria-label="Export & QA">
      {error && (
        <Alert variant="destructive">
          <AlertTitle>Export failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Export</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3">
          <div className="grid gap-2 md:grid-cols-[1fr_auto]">
            <div className="space-y-1.5">
              <Label htmlFor="export-name">File name</Label>
              <Input id="export-name" value={filename} onChange={(e) => setFilename(e.target.value)} />
            </div>
            <Button className="self-end" onClick={() => void exportPdf()} disabled={busy}>
              {busy ? "Exporting…" : "Export PDF"}
            </Button>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={pdfa}
              onChange={(e) => setPdfa(e.target.checked)}
              aria-label="PDF/A-2u archival format"
            />
            PDF/A-2u (archival; verified with veraPDF evidence in CI)
          </label>
        </CardContent>
      </Card>

      {receipt && (
        <Alert>
          <AlertTitle>Export complete — state remains backend-owned ({receipt.state})</AlertTitle>
          <AlertDescription>
            <div>artifact: {receipt.artifact}</div>
            <div>sha256: {receipt.artifact_sha256}</div>
            <div>
              boxes (mm): media {receipt.boxes.mediabox_mm.join(" × ")} · trim{" "}
              {receipt.boxes.trimbox_mm.join(" × ")} · bleed {receipt.boxes.bleedbox_mm.join(" × ")}
            </div>
            <Badge variant="secondary">evidence: evidence-{receipt.idempotency_key}.json</Badge>
          </AlertDescription>
        </Alert>
      )}
    </div>
  );
}
