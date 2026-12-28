import { useCallback, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { api } from "@/lib/api";

type Part = "header" | "footer";

interface SegmentRow {
  id: string;
  text: string;
}

export function HeaderFooter({ part, onChanged }: { part: Part; onChanged: () => void }) {
  const [text, setText] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const addSegment = useCallback(async () => {
    setError(null);
    try {
      const state = await api.getState();
      const cfg = (part === "header" ? (state as unknown as Record<string, unknown>)["header"] : (state as unknown as Record<string, unknown>)["footer"]) as
        | { enabled: boolean; segments: SegmentRow[] }
        | undefined;
      const segments = cfg?.segments ?? [];
      const next = [...segments, { id: `s${segments.length + 1}`, text }];
      await api.setControl(part, `${part}.segments`, `${part}.segments`, next);
      setText("");
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [part, text, onChanged]);

  return (
    <div className="space-y-4" aria-label={`${part} configuration`}>
      {error && (
        <p role="alert" className="rounded border border-destructive bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {error}
        </p>
      )}
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle className="capitalize">{part}</CardTitle>
          <div className="flex items-center gap-2">
            <Switch
              checked={enabled}
              aria-label={`${part} enabled`}
              onCheckedChange={(v) => {
                setEnabled(v);
                setError(null);
                void api.setControl(part, `${part}.enabled`, `${part}.enabled`, v)
                  .then(onChanged)
                  .catch((err) => setError(err instanceof Error ? err.message : String(err)));
              }}
            />
            <Badge variant="secondary">{enabled ? "enabled" : "disabled"}</Badge>
          </div>
        </CardHeader>
        <CardContent className="grid gap-3">
          <div className="grid gap-2 md:grid-cols-[1fr_auto]">
            <div className="space-y-1.5">
              <Label htmlFor={`${part}-segment`}>Segment text</Label>
              <Input
                id={`${part}-segment`}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Chapter title · {page} · date"
              />
            </div>
            <Button className="self-end" onClick={() => void addSegment()}>Add segment</Button>
          </div>
          <Separator />
          <p className="text-xs text-muted-foreground">
            Accepted-link picker, tokens and styling live behind the same audited write gate as the
            NiceGUI MVP 01 tabs (INV-025: accepted links only).
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
