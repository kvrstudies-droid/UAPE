import { useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { PanelRight } from "lucide-react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";

import { PreviewPane } from "@/components/PreviewPane";
import { Sidebar, type SectionId } from "@/components/Sidebar";
import { Button } from "@/components/ui/button";
import { api, clearSidecarConfig, setSidecarConfig, type StudioState } from "@/lib/api";
import { ExportQa } from "@/features/ExportQa";
import { HeaderFooter } from "@/features/HeaderFooter";
import { ImportAndFix } from "@/features/ImportAndFix";
import { LinksNavigation } from "@/features/LinksNavigation";
import { PageSetup } from "@/features/PageSetup";
import { SeoMetadata } from "@/features/SeoMetadata";

interface SidecarReadyPayload {
  port: number;
  token: string;
}

function SectionView({ section, state, onChanged }: {
  section: SectionId;
  state: StudioState | null;
  onChanged: () => void;
}) {
  if (!state) return <p className="text-sm text-muted-foreground">Loading state…</p>;
  switch (section) {
    case "page-setup":
      return <PageSetup state={state} onChanged={onChanged} />;
    case "import-fix":
      return <ImportAndFix state={state} onChanged={onChanged} />;
    case "links-navigation":
      return <LinksNavigation state={state} onChanged={onChanged} />;
    case "header-footer":
      return (
        <div className="space-y-4">
          <HeaderFooter part="header" state={state} onChanged={onChanged} />
          <HeaderFooter part="footer" state={state} onChanged={onChanged} />
        </div>
      );
    case "seo-metadata":
      return <SeoMetadata state={state} onChanged={onChanged} />;
    case "export-qa":
      return <ExportQa onChanged={onChanged} />;
  }
}

export function App() {
  const [section, setSection] = useState<SectionId>("page-setup");
  const [state, setState] = useState<StudioState | null>(null);
  const [pdfBase64, setPdfBase64] = useState<string | null>(null);
  const [compiling, setCompiling] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const initializedRef = useRef(false);

  const refreshState = useCallback(async () => {
    try {
      setState(await api.getState());
    } catch (err) {
      console.error("state load failed", err);
    }
  }, []);

  const refreshPreview = useCallback(async () => {
    setCompiling(true);
    setPreviewError(null);
    try {
      const out = await api.renderPreview(false);
      setPdfBase64(out.pdf_base64);
    } catch (err) {
      setPdfBase64(null);
      setPreviewError(err instanceof Error ? err.message : String(err));
    } finally {
      setCompiling(false);
    }
  }, []);

  // Tauri core injects the per-launch sidecar config over IPC (never in JS or localStorage).
  useEffect(() => {
    const applyReady = (payload: SidecarReadyPayload) => {
      if (initializedRef.current) return;
      initializedRef.current = true;
      setSidecarConfig({
        baseUrl: `http://127.0.0.1:${payload.port}`,
        token: payload.token,
      });
      void refreshState().then(refreshPreview);
    };

    if (window.__UAPE_SIDECAR__ && !initializedRef.current) {
      initializedRef.current = true;
      void refreshState().then(refreshPreview);
    }

    const hasTauri = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
    if (!hasTauri) {
      return undefined;
    }

    let unlistenReady: (() => void) | undefined;
    let unlistenTerm: (() => void) | undefined;
    void listen<SidecarReadyPayload>("sidecar-ready", (event) => {
      applyReady(event.payload);
    })
      .then((fn) => {
        unlistenReady = fn;
        // Late-listener catch-up: query Rust-managed SidecarReadyState after listener is registered.
        return invoke<SidecarReadyPayload | null>("get_sidecar_ready")
          .then((ready) => {
            if (ready) applyReady(ready);
          })
          .catch(() => {
            if (window.__UAPE_SIDECAR__ && !initializedRef.current) {
              initializedRef.current = true;
              void refreshState().then(refreshPreview);
            }
          });
      })
      .catch(() => undefined);
    void listen("sidecar-terminated", () => {
      initializedRef.current = false;
      clearSidecarConfig();
      setPreviewError("Sidecar process terminated unexpectedly.");
    })
      .then((fn) => {
        unlistenTerm = fn;
      })
      .catch(() => undefined);
    return () => {
      unlistenReady?.();
      unlistenTerm?.();
    };
  }, [refreshState, refreshPreview]);

  return (
    <div className="flex h-screen w-screen overflow-hidden">
      <Sidebar
        active={section}
        onSectionChange={setSection}
        auditSequence={state?.audit.sequence ?? 0}
        errorCount={state?.import.validation.errors.length ?? 0}
      />
      <div className="min-w-0 flex-1">
        <PanelGroup direction="horizontal">
          <Panel defaultSize={62} minSize={30}>
            <main className="h-full overflow-auto p-6" aria-live="polite">
              <div className="mb-4 flex items-center justify-between">
                <h1 className="text-xl font-bold">UAPE Studio</h1>
                <Button variant="outline" size="sm" onClick={() => void refreshState().then(refreshPreview)}>
                  <PanelRight className="size-4" /> Sync state + preview
                </Button>
              </div>
              <SectionView section={section} state={state} onChanged={() => void refreshState().then(refreshPreview)} />
            </main>
          </Panel>
          <PanelResizeHandle className="w-1.5 bg-border transition-colors hover:bg-ring" />
          <Panel defaultSize={38} minSize={24}>
            <PreviewPane
              pdfBase64={pdfBase64}
              compiling={compiling}
              error={previewError}
              onRefresh={() => void refreshPreview()}
            />
          </Panel>
        </PanelGroup>
      </div>
    </div>
  );
}
