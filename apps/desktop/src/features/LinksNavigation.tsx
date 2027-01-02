import { useCallback, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, type CandidateRow, type StudioState } from "@/lib/api";

const ALLOWED_SCHEMES = ["http", "https", "mailto", "tel"];

function ManualLinkForm({ kind, onChanged }: { kind: "marketing" | "community"; onChanged: () => void }) {
  const [href, setHref] = useState("");
  const [label, setLabel] = useState("");
  const stageOptions = kind === "marketing" ? ["capture", "lead", "intent", "carry"] : ["telegram", "whatsapp", "youtube", "other"];
  const [stage, setStage] = useState(stageOptions[0]);
  const [error, setError] = useState<string | null>(null);

  const add = useCallback(async () => {
    setError(null);
    const scheme = href.split(":")[0]?.toLowerCase() ?? "";
    if (!ALLOWED_SCHEMES.includes(scheme)) {
      setError(`URL scheme must be one of: ${ALLOWED_SCHEMES.join(", ")}`);
      return;
    }
    try {
      const rows = await api.getState();
      const current = (kind === "marketing" ? rows.marketing.candidates : rows.community.candidates) as CandidateRow[];
      const id = `${kind === "marketing" ? "m" : "c"}${current.length + 1}`;
      const row: CandidateRow = {
        id,
        source: "manual",
        anchor_text: label || href,
        href,
        state: "candidate", // never auto-accepted (INV-007)
        order: current.length + 1,
        classification: { hint: kind, operator: null },
      };
      if (kind === "marketing") {
        row.funnel_stage = stage;
        row.utm = {};
      } else {
        row.platform = stage;
      }
      await api.setControl(kind, `${kind}.candidates`, `${kind}.candidates`, [...current, row]);
      setHref("");
      setLabel("");
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [href, label, stage, kind, onChanged]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Add link manually (candidate — never auto-accepted)</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3">
        {error && (
          <p role="alert" className="rounded border border-destructive bg-destructive/10 px-3 py-2 text-xs text-destructive">
            {error}
          </p>
        )}
        <div className="grid gap-2 md:grid-cols-3">
          <div className="space-y-1.5">
            <Label htmlFor={`${kind}-href`}>href</Label>
            <Input id={`${kind}-href`} value={href} onChange={(e) => setHref(e.target.value)} placeholder="https://…" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`${kind}-label`}>label</Label>
            <Input id={`${kind}-label`} value={label} onChange={(e) => setLabel(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`${kind}-stage`}>{kind === "marketing" ? "funnel stage" : "platform"}</Label>
            <Select value={stage} onValueChange={setStage}>
              <SelectTrigger id={`${kind}-stage`} className="w-full" aria-label={kind === "marketing" ? "Funnel stage" : "Platform"}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {stageOptions.map((s) => (
                  <SelectItem key={s} value={s}>{s}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <Button className="w-fit" onClick={() => void add()}>Add candidate</Button>
      </CardContent>
    </Card>
  );
}

export function LinksNavigation({ state, onChanged }: { state: StudioState; onChanged: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const toc = state.arrange?.toc ?? { depth: 3, placement: "front", label: "Contents", visible: true };
  const nav = state.arrange?.nav ?? { enabled: true, placement: "sidebar" };

  const setArrange = useCallback(async (path: string, value: unknown) => {
    setError(null);
    try {
      await api.setControl("arrange", path, path, value);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [onChanged]);

  const accept = useCallback(async (kind: "marketing" | "community", index: number) => {
    setError(null);
    try {
      const rows = await api.getState();
      const current = (kind === "marketing" ? rows.marketing.candidates : rows.community.candidates) as CandidateRow[];
      current[index] = { ...current[index], state: "accepted" };
      await api.setControl(kind, `${kind}.candidates`, `${kind}.candidates`, current);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [onChanged]);

  return (
    <div className="space-y-4" aria-label="Links & Navigation">
      {error && (
        <p role="alert" className="rounded border border-destructive bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {error}
        </p>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Table of Contents &amp; Navigation (Arrange)</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-4">
          <div className="space-y-1.5">
            <Label htmlFor="arrange.toc.label">TOC title</Label>
            <Input
              id="arrange.toc.label"
              defaultValue={toc.label}
              onBlur={(e) => {
                if (e.target.value !== toc.label) void setArrange("arrange.toc.label", e.target.value);
              }}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="arrange.toc.depth">TOC depth</Label>
            <Select value={String(toc.depth)} onValueChange={(v) => void setArrange("arrange.toc.depth", Number(v))}>
              <SelectTrigger id="arrange.toc.depth" className="w-full" aria-label="TOC depth">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="1">1 level</SelectItem>
                <SelectItem value="2">2 levels</SelectItem>
                <SelectItem value="3">3 levels</SelectItem>
                <SelectItem value="4">4 levels</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="arrange.toc.placement">TOC placement</Label>
            <Select value={toc.placement} onValueChange={(v) => void setArrange("arrange.toc.placement", v)}>
              <SelectTrigger id="arrange.toc.placement" className="w-full" aria-label="TOC placement">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="front">front</SelectItem>
                <SelectItem value="back">back</SelectItem>
                <SelectItem value="hidden">hidden</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="arrange.nav.placement">Nav placement</Label>
            <Select value={nav.placement} onValueChange={(v) => void setArrange("arrange.nav.placement", v)}>
              <SelectTrigger id="arrange.nav.placement" className="w-full" aria-label="Nav placement">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="sidebar">sidebar</SelectItem>
                <SelectItem value="top">top</SelectItem>
                <SelectItem value="none">none</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>
      {(["marketing", "community"] as const).map((kind) => (
        <div key={kind} className="space-y-3">
          <h3 className="text-lg font-semibold capitalize">{kind} candidates</h3>
          <div className="space-y-2">
            {(kind === "marketing" ? state.marketing.candidates : state.community.candidates).map((c, i) => (
              <div key={`${c.id}-${i}`} className="flex items-center gap-3 rounded-md border p-2 text-sm">
                <Badge variant={c.state === "accepted" ? "secondary" : "outline"}>{c.state}</Badge>
                <span className="flex-1 truncate">{c.anchor_text || c.href}</span>
                <span className="text-xs text-muted-foreground">{c.href}</span>
                {c.state === "candidate" && (
                  <Button size="sm" variant="outline" onClick={() => void accept(kind, i)}>Accept</Button>
                )}
              </div>
            ))}
            {(kind === "marketing" ? state.marketing.candidates : state.community.candidates).length === 0 && (
              <p className="text-sm text-muted-foreground">No candidates yet — import sources or add one manually.</p>
            )}
          </div>
          <ManualLinkForm kind={kind} onChanged={onChanged} />
        </div>
      ))}
    </div>
  );
}
