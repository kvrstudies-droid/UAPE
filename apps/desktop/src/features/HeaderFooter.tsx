import { useCallback, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { api, type HeaderFooterBandState, type StudioState } from "@/lib/api";

type Part = "header" | "footer";
type SlotPos = "left" | "middle" | "right";
type ChannelPreset =
  | "none"
  | "youtube"
  | "whatsapp"
  | "telegram"
  | "website"
  | "title"
  | "page"
  | "custom";

const MAX_SLOT_LABEL_CHARS = 28;

const PRESET_DEFAULTS: Record<ChannelPreset, { label: string; placeholder: string; needsUrl: boolean }> = {
  none: { label: "", placeholder: "Optional (empty)", needsUrl: false },
  youtube: { label: "YouTube", placeholder: "YT: @KVRStudies", needsUrl: true },
  whatsapp: { label: "WhatsApp", placeholder: "WhatsApp: Join", needsUrl: true },
  telegram: { label: "Telegram", placeholder: "Telegram: @KVRStudies", needsUrl: true },
  website: { label: "Website", placeholder: "kvrstudies.com", needsUrl: true },
  title: { label: "{{title}}", placeholder: "{{title}}", needsUrl: false },
  page: { label: "p. {{page}}/{{total_pages}}", placeholder: "p. {{page}}/{{total_pages}}", needsUrl: false },
  custom: { label: "", placeholder: "Custom text (<= 28 chars)", needsUrl: false },
};

interface SlotState {
  preset: ChannelPreset;
  label: string;
  url: string;
}

const EMPTY_SLOT: SlotState = { preset: "none", label: "", url: "" };

const ALIGN_FOR_POS: Record<SlotPos, "left" | "center" | "right"> = {
  left: "left",
  middle: "center",
  right: "right",
};

function inferPreset(text: string, url: string): ChannelPreset {
  const lower = `${text} ${url}`.toLowerCase();
  if (text.includes("{{page}}")) return "page";
  if (text.includes("{{title}}")) return "title";
  if (lower.includes("youtube") || lower.includes("youtu.be")) return "youtube";
  if (lower.includes("whatsapp") || lower.includes("wa.me")) return "whatsapp";
  if (lower.includes("telegram") || lower.includes("t.me")) return "telegram";
  if (url) return "website";
  return text ? "custom" : "none";
}

function hydrateSlots(part: Part, band?: HeaderFooterBandState): Record<SlotPos, SlotState> {
  if (band && band.segments && band.segments.length > 0) {
    const out: Record<SlotPos, SlotState> = {
      left: { ...EMPTY_SLOT },
      middle: { ...EMPTY_SLOT },
      right: { ...EMPTY_SLOT },
    };
    for (const seg of band.segments) {
      const pos: SlotPos = seg.align === "center" ? "middle" : seg.align === "right" ? "right" : "left";
      const url = seg.link?.href ?? "";
      out[pos] = {
        preset: inferPreset(seg.text, url),
        label: seg.text.slice(0, MAX_SLOT_LABEL_CHARS),
        url,
      };
    }
    return out;
  }
  return part === "header"
    ? {
        left: { preset: "title", label: "{{title}}", url: "" },
        middle: { ...EMPTY_SLOT },
        right: { preset: "page", label: "p. {{page}}/{{total_pages}}", url: "" },
      }
    : {
        left: { preset: "youtube", label: "YouTube", url: "" },
        middle: { preset: "whatsapp", label: "WhatsApp", url: "" },
        right: { preset: "telegram", label: "Telegram", url: "" },
      };
}

export function HeaderFooter({ part, state, onChanged }: { part: Part; state?: StudioState; onChanged: () => void }) {
  const band = part === "header" ? state?.header : state?.footer;
  const [enabled, setEnabled] = useState(band?.enabled ?? true);
  const [slots, setSlots] = useState<Record<SlotPos, SlotState>>(() => hydrateSlots(part, band));
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const updateSlot = useCallback((pos: SlotPos, patch: Partial<SlotState>) => {
    setSavedMsg(null);
    setSlots((prev) => ({
      ...prev,
      [pos]: { ...prev[pos], ...patch },
    }));
  }, []);

  const handlePresetChange = useCallback(
    (pos: SlotPos, preset: ChannelPreset) => {
      const def = PRESET_DEFAULTS[preset];
      updateSlot(pos, {
        preset,
        label: def.label.slice(0, MAX_SLOT_LABEL_CHARS),
        url: preset === "none" || preset === "title" || preset === "page" ? "" : slots[pos].url,
      });
    },
    [slots, updateSlot],
  );

  const applySlots = useCallback(async () => {
    setError(null);
    setSavedMsg(null);
    for (const pos of ["left", "middle", "right"] as const) {
      const s = slots[pos];
      if (s.label.length > MAX_SLOT_LABEL_CHARS) {
        setError(`${pos} label exceeds ${MAX_SLOT_LABEL_CHARS} characters`);
        return;
      }
      if (s.url.trim() && !/^https?:\/\/[^\s]+$/i.test(s.url.trim())) {
        setError(`${pos} URL must start with http:// or https://`);
        return;
      }
    }
    try {
      const nextSegments = (["left", "middle", "right"] as const)
        .filter((pos) => slots[pos].preset !== "none" && slots[pos].label.trim().length > 0)
        .map((pos, idx) => ({
          id: `${part}-${pos}-${idx + 1}`,
          text: slots[pos].label.trim(),
          align: ALIGN_FOR_POS[pos],
          link: slots[pos].url.trim() ? { href: slots[pos].url.trim() } : { href: "" },
        }));
      await api.setControl(part, `${part}.segments`, `${part}.segments`, nextSegments);
      setSavedMsg(`Saved ${nextSegments.length} active ${part} slot(s).`);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [part, slots, onChanged]);

  return (
    <div className="space-y-4" aria-label={`${part} configuration`}>
      {error && (
        <p role="alert" className="rounded border border-destructive bg-destructive/10 px-3 py-2 text-xs text-destructive">
          {error}
        </p>
      )}
      {savedMsg && (
        <p role="status" className="rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
          {savedMsg}
        </p>
      )}
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <div>
            <CardTitle className="capitalize">{part} Channels &amp; Furniture</CardTitle>
            <p className="text-xs text-muted-foreground">
              All fields optional. Max {MAX_SLOT_LABEL_CHARS} chars per slot (Middle auto-hides on narrow mobile/A6 pages).
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Switch
              checked={enabled}
              aria-label={`${part} enabled`}
              onCheckedChange={(v) => {
                setEnabled(v);
                setError(null);
                void api
                  .setControl(part, `${part}.enabled`, `${part}.enabled`, v)
                  .then(onChanged)
                  .catch((err) => setError(err instanceof Error ? err.message : String(err)));
              }}
            />
            <Badge variant="secondary">{enabled ? "enabled" : "disabled"}</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 md:grid-cols-3">
            {(["left", "middle", "right"] as const).map((pos) => {
              const slot = slots[pos];
              const def = PRESET_DEFAULTS[slot.preset];
              return (
                <div key={pos} className="space-y-2 rounded-md border p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      {pos}
                    </span>
                    <Badge variant="outline" className="text-[10px]">
                      {slot.label.length}/{MAX_SLOT_LABEL_CHARS}
                    </Badge>
                  </div>

                  <div className="space-y-1">
                    <Label htmlFor={`${part}-${pos}-preset`} className="text-xs">
                      Channel / Preset
                    </Label>
                    <Select
                      value={slot.preset}
                      onValueChange={(val) => handlePresetChange(pos, val as ChannelPreset)}
                    >
                      <SelectTrigger id={`${part}-${pos}-preset`} className="h-8 text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="none">None (Empty)</SelectItem>
                        <SelectItem value="youtube">YouTube</SelectItem>
                        <SelectItem value="whatsapp">WhatsApp</SelectItem>
                        <SelectItem value="telegram">Telegram</SelectItem>
                        <SelectItem value="website">Website</SelectItem>
                        <SelectItem value="title">Document Title</SelectItem>
                        <SelectItem value="page">Page X of Y</SelectItem>
                        <SelectItem value="custom">Custom Text</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-1">
                    <Label htmlFor={`${part}-${pos}-label`} className="text-xs">
                      Label (optional)
                    </Label>
                    <Input
                      id={`${part}-${pos}-label`}
                      value={slot.label}
                      maxLength={MAX_SLOT_LABEL_CHARS}
                      placeholder={def.placeholder}
                      className="h-8 text-xs"
                      onChange={(e) =>
                        updateSlot(pos, {
                          preset: slot.preset === "none" && e.target.value ? "custom" : slot.preset,
                          label: e.target.value.slice(0, MAX_SLOT_LABEL_CHARS),
                        })
                      }
                    />
                  </div>

                  <div className="space-y-1">
                    <Label htmlFor={`${part}-${pos}-url`} className="text-xs">
                      Link URL (optional)
                    </Label>
                    <Input
                      id={`${part}-${pos}-url`}
                      value={slot.url}
                      placeholder="https://..."
                      className="h-8 text-xs"
                      onChange={(e) => updateSlot(pos, { url: e.target.value })}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <Separator />

          <div className="space-y-1.5">
            <span className="text-[11px] font-medium text-muted-foreground">Live {part} strip preview</span>
            <div className="grid grid-cols-3 items-center rounded border bg-muted/30 px-3 py-2 text-xs">
              <span className="truncate text-left">
                {slots.left.url ? (
                  <span className="text-primary underline">{slots.left.label || "—"}</span>
                ) : (
                  slots.left.label || <span className="text-muted-foreground/50">—</span>
                )}
              </span>
              <span className="truncate text-center">
                {slots.middle.url ? (
                  <span className="text-primary underline">{slots.middle.label || "—"}</span>
                ) : (
                  slots.middle.label || <span className="text-muted-foreground/50">—</span>
                )}
              </span>
              <span className="truncate text-right">
                {slots.right.url ? (
                  <span className="text-primary underline">{slots.right.label || "—"}</span>
                ) : (
                  slots.right.label || <span className="text-muted-foreground/50">—</span>
                )}
              </span>
            </div>
          </div>

          <div className="flex justify-end">
            <Button size="sm" onClick={() => void applySlots()}>
              Apply {part} slots
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
