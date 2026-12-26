import {
  FileUp,
  Link2,
  PanelBottom,
  PanelTop,
  Search,
  FileDown,
  SlidersHorizontal,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export const SECTIONS = [
  { id: "page-setup", label: "Page & Typography", icon: SlidersHorizontal },
  { id: "import-fix", label: "Import & Tier-1/2 Fix", icon: FileUp },
  { id: "links-navigation", label: "Links & Navigation", icon: Link2 },
  { id: "header-footer", label: "Header & Footer", icon: PanelTop },
  { id: "seo-metadata", label: "SEO & Metadata", icon: Search },
  { id: "export-qa", label: "Export & QA", icon: FileDown },
] as const;

export type SectionId = (typeof SECTIONS)[number]["id"];

interface SidebarProps {
  active: SectionId;
  onSectionChange: (id: SectionId) => void;
  auditSequence: number;
  errorCount: number;
}

export function Sidebar({ active, onSectionChange, auditSequence, errorCount }: SidebarProps) {
  return (
    <aside className="flex h-full w-64 flex-col bg-sidebar text-sidebar-foreground">
      <div className="px-4 py-4">
        <div className="text-base font-bold tracking-tight">UAPE Studio</div>
        <div className="text-xs opacity-70">desktop shell (Track B)</div>
      </div>
      <nav className="flex-1 space-y-1 px-2" aria-label="Workspace sections">
        {SECTIONS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            aria-current={active === id ? "page" : undefined}
            onClick={() => onSectionChange(id)}
            className={cn(
              "flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors outline-none",
              "focus-visible:ring-2 focus-visible:ring-sidebar-ring",
              active === id
                ? "bg-sidebar-accent text-sidebar-accent-foreground"
                : "text-sidebar-foreground/80 hover:bg-sidebar-accent/60"
            )}
          >
            <Icon className="size-4 shrink-0" aria-hidden />
            <span className="flex-1 text-left">{label}</span>
          </button>
        ))}
      </nav>
      <div className="border-t border-sidebar-border px-4 py-3 text-xs space-y-1">
        <div className="flex items-center justify-between">
          <span className="opacity-70">Audit trail</span>
          <Badge variant="secondary">{auditSequence} actions</Badge>
        </div>
        <div className="flex items-center justify-between">
          <span className="opacity-70">Validation</span>
          <Badge variant={errorCount > 0 ? "destructive" : "secondary"}>
            {errorCount > 0 ? `${errorCount} errors` : "clean"}
          </Badge>
        </div>
      </div>
    </aside>
  );
}

export function FooterIcon() {
  // keeps the PanelBottom import honest for future footer tooling
  return <PanelBottom className="size-4" aria-hidden />;
}
