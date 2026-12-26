import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import * as pdfjsLib from "pdfjs-dist";
// Vite serves the worker as an asset URL (Tauri-safe, same-origin).
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { base64ToBytes } from "@/lib/api";
import { cn } from "@/lib/utils";

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl as unknown as string;

const ZOOM_LEVELS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0];

interface PreviewPaneProps {
  /** base64 PDF from POST /render/preview; null -> COMPILING placeholder */
  pdfBase64: string | null;
  compiling: boolean;
  error?: string | null;
  onRefresh?: () => void;
}

interface ThumbnailProps {
  pdf: pdfjsLib.PDFDocumentProxy;
  pageNumber: number;
  active: boolean;
  onClick: () => void;
}

function Thumbnail({ pdf, pageNumber, active, onClick }: ThumbnailProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const page = await pdf.getPage(pageNumber);
      const base = page.getViewport({ scale: 1 });
      const scale = 96 / base.width;
      const viewport = page.getViewport({ scale });
      const canvas = canvasRef.current;
      if (!canvas || cancelled) return;
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      await page.render({ canvasContext: canvas.getContext("2d")!, viewport }).promise;
    })().catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [pdf, pageNumber]);

  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={`Go to page ${pageNumber}`}
      aria-current={active ? "true" : undefined}
      className={cn(
        "shrink-0 rounded border p-0.5 outline-none focus-visible:ring-2 focus-visible:ring-ring",
        active ? "border-primary ring-1 ring-primary" : "border-border hover:border-muted-foreground"
      )}
    >
      <canvas ref={canvasRef} className="block" />
      <span className="block text-center text-[10px] text-muted-foreground">{pageNumber}</span>
    </button>
  );
}

export function PreviewPane({ pdfBase64, compiling, error, onRefresh }: PreviewPaneProps) {
  const [pdf, setPdf] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [numPages, setNumPages] = useState(0);
  const [page, setPage] = useState(1);
  const [zoomIndex, setZoomIndex] = useState(2); // 1.0
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    setPdf(null);
    setNumPages(0);
    setPage(1);
    if (!pdfBase64) return;
    (async () => {
      const bytes = base64ToBytes(pdfBase64);
      const doc = await pdfjsLib.getDocument({ data: bytes }).promise;
      if (cancelled) return;
      setPdf(doc);
      setNumPages(doc.numPages);
    })().catch(() => setPdf(null));
    return () => {
      cancelled = true;
    };
  }, [pdfBase64]);

  const renderPage = useCallback(async () => {
    if (!pdf || !canvasRef.current) return;
    const pg = await pdf.getPage(Math.min(page, numPages));
    const scale = ZOOM_LEVELS[zoomIndex] ?? 1;
    const viewport = pg.getViewport({ scale });
    const canvas = canvasRef.current;
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    await pg.render({ canvasContext: canvas.getContext("2d")!, viewport }).promise;
  }, [pdf, page, numPages, zoomIndex]);

  useEffect(() => {
    renderPage().catch(() => undefined);
  }, [renderPage]);

  const zoomPct = Math.round((ZOOM_LEVELS[zoomIndex] ?? 1) * 100);

  return (
    <section aria-label="PDF preview" className="flex h-full flex-col border-l bg-muted/40">
      <div className="flex items-center gap-2 border-b px-3 py-2">
        <span className="text-sm font-semibold">Preview</span>
        {compiling ? (
          <Badge variant="secondary">COMPILING</Badge>
        ) : error ? (
          <Badge variant="destructive">DEGRADED</Badge>
        ) : (
          <Badge variant="secondary" className="bg-emerald-100 text-emerald-800">READY</Badge>
        )}
        <div className="ml-auto flex items-center gap-1">
          <Button variant="ghost" size="icon" aria-label="Zoom out" onClick={() => setZoomIndex((z) => Math.max(0, z - 1))} disabled={zoomIndex === 0}>
            −
          </Button>
          <span className="w-12 text-center text-xs" aria-live="polite">{zoomPct}%</span>
          <Button variant="ghost" size="icon" aria-label="Zoom in" onClick={() => setZoomIndex((z) => Math.min(ZOOM_LEVELS.length - 1, z + 1))} disabled={zoomIndex === ZOOM_LEVELS.length - 1}>
            +
          </Button>
          <Button variant="ghost" size="icon" aria-label="Refresh preview" onClick={onRefresh}>
            <RefreshCw className="size-4" />
          </Button>
        </div>
      </div>

      {numPages > 0 && (
        <div className="flex items-center gap-2 border-b px-3 py-1.5 text-xs">
          <Button variant="ghost" size="icon" aria-label="Previous page" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
            <ChevronLeft className="size-4" />
          </Button>
          <span aria-live="polite">Page {page} of {numPages}</span>
          <Button variant="ghost" size="icon" aria-label="Next page" disabled={page >= numPages} onClick={() => setPage((p) => Math.min(numPages, p + 1))}>
            <ChevronRight className="size-4" />
          </Button>
        </div>
      )}

      {pdf && numPages > 1 && (
        <div className="flex gap-2 overflow-x-auto border-b px-3 py-2" aria-label="Page thumbnails">
          {Array.from({ length: numPages }, (_, i) => (
            <Thumbnail key={i + 1} pdf={pdf} pageNumber={i + 1} active={page === i + 1} onClick={() => setPage(i + 1)} />
          ))}
        </div>
      )}

      <div className="flex-1 overflow-auto p-3">
        {compiling && <p className="text-sm text-muted-foreground">Compiling live PDF…</p>}
        {!compiling && error && <p className="text-sm text-destructive">{error}</p>}
        {!compiling && !error && !pdfBase64 && (
          <p className="text-sm text-muted-foreground">No preview yet — refresh to compile.</p>
        )}
        <canvas ref={canvasRef} className="mx-auto block max-w-full shadow-md" aria-label="PDF page canvas" />
      </div>
    </section>
  );
}
