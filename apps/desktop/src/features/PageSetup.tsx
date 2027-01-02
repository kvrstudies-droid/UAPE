import { useCallback, useEffect, useState } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, getSidecarConfig, type Length, type PageState, type StudioState } from "@/lib/api";

const MEDIA_OPTIONS = ["a4", "a5", "letter", "legal", "custom"];

function LengthField({ label, value, path, onCommit, readOnly }: {
  label: string;
  value: Length;
  path: string;
  onCommit: (path: string, value: unknown) => void;
  readOnly?: boolean;
}) {
  const [text, setText] = useState(`${value.value}${value.unit}`);
  useEffect(() => setText(`${value.value}${value.unit}`), [value.value, value.unit]);
  return (
    <div className="space-y-1.5">
      <Label htmlFor={path}>{label}</Label>
      <Input
        id={path}
        value={text}
        readOnly={readOnly}
        aria-label={label}
        onBlur={() => {
          const match = /^([0-9.]+)\s*(mm|cm|in|pt)$/.exec(text.trim());
          if (match) onCommit(path, { value: Number(match[1]), unit: match[2] });
        }}
      />
    </div>
  );
}

export function PageSetup({ state, onChanged }: { state: StudioState; onChanged: () => void }) {
  const page = state.page;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const commit = useCallback(
    async (path: string, value: unknown) => {
      setBusy(true);
      setError(null);
      try {
        // INV-017/020: every mutation goes through the single write gate.
        await api.setControl("page_setup", path, path, value);
        onChanged();
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setBusy(false);
      }
    },
    [onChanged]
  );

  const applyPreset = async (media: string) => {
    setBusy(true);
    setError(null);
    try {
      await api.setControl("page_setup", "page.media", "page.media", media);
      const w = { a4: [210, 297], a5: [148, 210], letter: [215.9, 279.4], legal: [215.9, 355.6] }[media];
      if (w) {
        const [tw, th] = w as [number, number];
        const landscape = page.orientation === "landscape";
        await api.setControl("page_setup", "page.trim.width", "page.trim.width",
          { value: landscape ? th : tw, unit: "mm" });
        await api.setControl("page_setup", "page.trim.height", "page.trim.height",
          { value: landscape ? tw : th, unit: "mm" });
      }
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4" aria-label="Page & Typography">
      {error && (
        <Alert variant="destructive">
          <AlertTitle>Page setup error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Alert>
        <AlertTitle>SCOPE</AlertTitle>
        <AlertDescription>
          Typed geometry drives the sidecar render path (live preview + PDF export).
          Full book builds via scripts/build_from_import.py use master.typ defaults.
        </AlertDescription>
      </Alert>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Page</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <div className="space-y-1.5">
              <Label htmlFor="page.media">Media preset</Label>
              <Select value={page.media} onValueChange={(v) => void applyPreset(v)}>
                <SelectTrigger id="page.media" className="w-full" aria-label="Media preset">
                  <SelectValue placeholder="media" />
                </SelectTrigger>
                <SelectContent>
                  {MEDIA_OPTIONS.map((m) => (
                    <SelectItem key={m} value={m}>{m}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <LengthField label="Trim width" value={page.trim.width} path="page.trim.width" onCommit={commit} />
            <LengthField label="Trim height" value={page.trim.height} path="page.trim.height" onCommit={commit} />
            <div className="space-y-1.5">
              <Label htmlFor="page.orientation">Orientation</Label>
              <Select value={page.orientation} onValueChange={(v) => void commit("page.orientation", v)}>
                <SelectTrigger id="page.orientation" className="w-full" aria-label="Orientation">
                  <SelectValue placeholder="orientation" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="portrait">portrait</SelectItem>
                  <SelectItem value="landscape">landscape</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="page.columns">Columns</Label>
              <Select value={String(page.columns)} onValueChange={(v) => void commit("page.columns", Number(v))}>
                <SelectTrigger id="page.columns" className="w-full" aria-label="Columns">
                  <SelectValue placeholder="columns" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="1">1 column</SelectItem>
                  <SelectItem value="2">2 columns</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Typography</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <div className="space-y-1.5">
              <Label htmlFor="typography.font.family">Primary font (FA-1.0.0)</Label>
              <Select
                value={state.typography?.font?.family ?? "Libertinus Serif"}
                onValueChange={(v) => void commit("typography.font.family", v)}
              >
                <SelectTrigger id="typography.font.family" className="w-full" aria-label="Primary font">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Libertinus Serif">Libertinus Serif</SelectItem>
                  <SelectItem value="Noto Sans Telugu">Noto Sans Telugu</SelectItem>
                  <SelectItem value="Noto Serif Telugu">Noto Serif Telugu</SelectItem>
                  <SelectItem value="Tiro Telugu">Tiro Telugu</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <LengthField
              label="Font size"
              value={state.typography?.font?.size ?? { value: 11, unit: "pt" }}
              path="typography.font.size"
              onCommit={commit}
            />
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="typography.line_spacing">Line spacing</Label>
                <Select
                  value={String(state.typography?.line_spacing ?? 1.4)}
                  onValueChange={(v) => void commit("typography.line_spacing", Number(v))}
                >
                  <SelectTrigger id="typography.line_spacing" className="w-full" aria-label="Line spacing">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="1.2">1.2</SelectItem>
                    <SelectItem value="1.4">1.4 (default)</SelectItem>
                    <SelectItem value="1.6">1.6</SelectItem>
                    <SelectItem value="1.75">1.75 (Telugu)</SelectItem>
                    <SelectItem value="1.9">1.9</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="typography.lang">Language</Label>
                <Select
                  value={state.typography?.lang ?? "en"}
                  onValueChange={(v) => void commit("typography.lang", v)}
                >
                  <SelectTrigger id="typography.lang" className="w-full" aria-label="Language">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="en">English (en)</SelectItem>
                    <SelectItem value="te">Telugu (te)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="text-xs text-muted-foreground">
              Font stack, language and script coverage follow the FA-1.0.0 assured set
              ({getSidecarConfig().baseUrl ? "engine-managed" : "engine-managed"}).
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="flex items-center gap-2">
        <Badge variant="secondary">{busy ? "saving…" : "idle"}</Badge>
        <Button
          variant="outline"
          disabled={busy}
          onClick={() => {
            setBusy(true);
            setError(null);
            void api.resetSection("page_setup", "page")
              .then(() => onChanged())
              .catch((err) => setError(err instanceof Error ? err.message : String(err)))
              .finally(() => setBusy(false));
          }}
        >
          Reset page section
        </Button>
      </div>
    </div>
  );
}

export type { PageState };
