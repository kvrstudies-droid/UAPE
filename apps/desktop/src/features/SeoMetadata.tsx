import { useCallback, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type StudioState } from "@/lib/api";

export function SeoMetadata({ state, onChanged }: { state: StudioState; onChanged: () => void }) {
  const [title, setTitle] = useState("");
  const [keyword, setKeyword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const saveTitle = useCallback(async () => {
    if (!title.trim()) return;
    setError(null);
    try {
      await api.setControl("seo", "seo.title", "seo.title", title.trim());
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [title, onChanged]);

  const addKeyword = useCallback(async () => {
    if (!keyword.trim()) return;
    setError(null);
    try {
      const fresh = await api.getState();
      const keywords = [...fresh.seo.keywords, keyword.trim()];
      await api.setControl("seo", "seo.keywords", "seo.keywords", keywords);
      setKeyword("");
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [keyword, onChanged]);

  const removeKeyword = useCallback(async (index: number) => {
    setError(null);
    try {
      const fresh = await api.getState();
      const keywords = fresh.seo.keywords.filter((_, i) => i !== index);
      await api.setControl("seo", "seo.keywords", "seo.keywords", keywords);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [onChanged]);

  return (
    <div className="grid gap-4 xl:grid-cols-2" aria-label="SEO & Metadata">
      {error && (
        <p role="alert" className="xl:col-span-2 rounded border border-destructive bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {error}
        </p>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Search (HTML export)</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3">
          <div className="grid gap-2 md:grid-cols-[1fr_auto]">
            <div className="space-y-1.5">
              <Label htmlFor="seo-title">Title</Label>
              <Input id="seo-title" value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <Button className="self-end" onClick={() => void saveTitle()}>Save</Button>
          </div>
          <div className="grid gap-2 md:grid-cols-[1fr_auto]">
            <div className="space-y-1.5">
              <Label htmlFor="seo-keyword">Keyword</Label>
              <Input id="seo-keyword" value={keyword} onChange={(e) => setKeyword(e.target.value)} />
            </div>
            <Button className="self-end" variant="outline" onClick={() => void addKeyword()}>Add</Button>
          </div>
          <div className="space-y-1.5">
            <Label>Keywords</Label>
            <div className="flex flex-wrap gap-2">
              {state.seo.keywords.map((k, i) => (
                <Badge key={`${k}-${i}`} variant="outline" className="gap-1">
                  {k}
                  <button
                    type="button"
                    aria-label={`Remove keyword ${k}`}
                    className="rounded p-0.5 hover:bg-muted"
                    onClick={() => void removeKeyword(i)}
                  >
                    ×
                  </button>
                </Badge>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Document metadata (PDF + HTML)</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Title</span>
            <span>{state.doc_meta.title || "—"}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Schema</span>
            <Badge variant="secondary">{state.schema_version}</Badge>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
