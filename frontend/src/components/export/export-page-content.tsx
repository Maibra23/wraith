"use client";

import * as React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { Header } from "@/components/layout/header";
import { Container } from "@/components/layout/container";
import { ExportDocumentPreview } from "@/components/export/export-document-preview";
import { ShareDialog } from "@/components/export/share-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { GlassCard } from "@/components/ui/glass-card";
import { getAnalysis } from "@/lib/api";
import { toast } from "@/hooks/use-toast";
import {
  exportToPDF,
  exportToJSON,
  exportToMarkdown,
  type PdfQualityPreset,
} from "@/lib/export";
import type { AnalysisResult } from "@/types/analysis";
import type { ExportSections } from "@/types/export";
import { sectionReveal, fadeIn } from "@/lib/animations";
import { cn } from "@/lib/utils";
import { ArrowLeft, FileDown, FileJson, FileText, Share2, Eye, Printer } from "lucide-react";

interface ExportPageContentProps {
  sessionId: string;
}

const DEFAULT_SECTIONS: ExportSections = {
  classification: true,
  recommendation: true,
  visualizations: true,
  explanation: true,
  metadata: false,
};

const SECTION_TOGGLES: Array<{
  key: keyof ExportSections;
  label: string;
  description: string;
  estimate: string;
}> = [
  { key: "classification", label: "Classification", description: "Game type and confidence", estimate: "+~20KB" },
  { key: "recommendation", label: "Recommendation", description: "Strategy and expected outcome", estimate: "+~30KB" },
  { key: "visualizations", label: "Visualizations", description: "Charts and diagrams", estimate: "+~400KB" },
  { key: "explanation", label: "Explanation", description: "Detailed analysis", estimate: "+~50KB" },
  { key: "metadata", label: "Metadata & Verification", description: "Verification and timing", estimate: "+~10KB" },
];

const QUALITY_OPTIONS: Array<{ value: PdfQualityPreset; label: string; description: string; estimate: string }> = [
  { value: "draft", label: "Draft", description: "Quick preview, smaller file", estimate: "~200KB" },
  { value: "standard", label: "Standard", description: "Recommended for sharing", estimate: "~500KB" },
  { value: "print", label: "Print", description: "Best for home/office printing", estimate: "~1MB" },
  { value: "press", label: "Press", description: "Maximum quality for professional use", estimate: "~1.5MB" },
];

function SectionToggles({
  sections,
  onChange,
}: {
  sections: ExportSections;
  onChange: (sections: ExportSections) => void;
}) {
  return (
    <GlassCard className="p-5">
      <h2 className="text-sm font-semibold text-foreground mb-4">What to include</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {SECTION_TOGGLES.map(({ key, label, description, estimate }) => (
          <label
            key={key}
            className={cn(
              "flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
              sections[key]
                ? "border-primary/50 bg-primary/5"
                : "border-zinc-800/50 hover:border-zinc-700/50"
            )}
          >
            <input
              type="checkbox"
              checked={sections[key]}
              onChange={(e) => onChange({ ...sections, [key]: e.target.checked })}
              className="mt-0.5 rounded border-zinc-700"
            />
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium text-foreground">{label}</span>
                <span className="text-[10px] text-foreground-muted/80 shrink-0">{estimate}</span>
              </div>
              <p className="text-xs text-foreground-muted">{description}</p>
            </div>
          </label>
        ))}
      </div>
    </GlassCard>
  );
}

export function ExportPageContent({ sessionId }: ExportPageContentProps) {
  const [data, setData] = React.useState<AnalysisResult | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [shareOpen, setShareOpen] = React.useState(false);
  const [sections, setSections] = React.useState<ExportSections>(DEFAULT_SECTIONS);
  const [exportProgress, setExportProgress] = React.useState<{
    step: string;
    percent: number;
  } | null>(null);
  const [quality, setQuality] = React.useState<PdfQualityPreset>("standard");
  const [previewMode, setPreviewMode] = React.useState<"print" | "screen">("print");
  const [previewScrollHint, setPreviewScrollHint] = React.useState(false);
  const previewRef = React.useRef<HTMLDivElement | null>(null);
  const previewContainerRef = React.useRef<HTMLDivElement | null>(null);

  const updatePreviewScrollHint = React.useCallback(() => {
    const el = previewContainerRef.current;
    if (!el) return;
    const canScroll = el.scrollHeight > el.clientHeight;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 8;
    setPreviewScrollHint(canScroll && !atBottom);
  }, []);

  React.useEffect(() => {
    updatePreviewScrollHint();
    const el = previewContainerRef.current;
    if (!el) return;
    const ro = new ResizeObserver(updatePreviewScrollHint);
    ro.observe(el);
    el.addEventListener("scroll", updatePreviewScrollHint);
    return () => {
      ro.disconnect();
      el.removeEventListener("scroll", updatePreviewScrollHint);
    };
  }, [updatePreviewScrollHint, data, sections, previewMode]);

  const fetchAnalysis = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const json = await getAnalysis(sessionId);
      if (json.visualization && !Array.isArray(json.visualization)) {
        json.visualization = [json.visualization];
      }
      setData(json);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  React.useEffect(() => {
    fetchAnalysis();
  }, [fetchAnalysis]);

  const [shareUrl, setShareUrl] = React.useState("");
  React.useEffect(() => {
    if (typeof window !== "undefined") {
      setShareUrl(`${window.location.origin}/results/${sessionId}`);
    }
  }, [sessionId]);

  const handlePdfExport = async () => {
    if (!data) return;
    
    // Temporarily switch to print mode for export if not already
    const wasPrintMode = previewMode === "print";
    if (!wasPrintMode) {
      setPreviewMode("print");
      // Wait for React to re-render
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    
    setExportProgress({ step: "Starting...", percent: 0 });
    try {
      await exportToPDF(data, previewRef.current, {
        sections,
        quality,
        onProgress: (step, percent) => setExportProgress({ step, percent }),
      });
      toast({
        title: "PDF exported",
        description: "Your analysis has been downloaded.",
      });
    } catch (err) {
      toast({
        variant: "destructive",
        title: "Export failed",
        description: err instanceof Error ? err.message : "Something went wrong",
        action: (
          <Button variant="outline" size="sm" onClick={() => handlePdfExport()}>
            Retry
          </Button>
        ),
      });
    } finally {
      setExportProgress(null);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <Header>
          <div className="h-full flex items-center justify-between px-4 w-full">
            <Button variant="ghost" size="icon" asChild>
              <Link href={`/results/${sessionId}`}>
                <ArrowLeft className="h-5 w-5" />
              </Link>
            </Button>
            <span className="font-semibold text-foreground">Export</span>
            <div className="w-10" />
          </div>
        </Header>
        <main className="pt-14 sm:pt-20">
          <Container className="py-8 max-w-4xl mx-auto space-y-8">
            <Skeleton className="h-32 w-full rounded-2xl" />
            <Skeleton className="h-80 w-full rounded-2xl" />
            <Skeleton className="h-20 w-full rounded-2xl" />
          </Container>
        </main>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-background">
        <Header>
          <div className="h-full flex items-center justify-between px-4 w-full">
            <Button variant="ghost" size="icon" asChild>
              <Link href="/">
                <ArrowLeft className="h-5 w-5" />
              </Link>
            </Button>
            <span className="font-semibold text-foreground">Export</span>
            <div className="w-10" />
          </div>
        </Header>
        <main className="pt-14 sm:pt-20">
          <Container className="py-12 max-w-md mx-auto text-center space-y-4">
            <p className="text-foreground-muted">{error}</p>
            <Button onClick={fetchAnalysis}>Retry</Button>
          </Container>
        </main>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="min-h-screen bg-background">
      {exportProgress !== null && (
        <div className="fixed inset-0 bg-background/80 backdrop-blur-sm z-50 flex items-center justify-center">
          <GlassCard className="p-6 w-80 space-y-4">
            <h3 className="font-semibold text-foreground">Generating PDF</h3>
            <p className="text-sm text-foreground-muted">{exportProgress.step}</p>
            <div className="h-2 bg-zinc-800 rounded-full overflow-hidden">
              <motion.div
                className="h-full bg-primary rounded-full"
                initial={{ width: 0 }}
                animate={{ width: `${exportProgress.percent}%` }}
                transition={{ duration: 0.3 }}
              />
            </div>
          </GlassCard>
        </div>
      )}
      <Header>
        <div className="h-full flex items-center justify-between px-4 w-full">
          <Button variant="ghost" size="icon" asChild>
            <Link href={`/results/${sessionId}`}>
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
          <span className="font-semibold text-foreground">Export</span>
          <div className="w-10" />
        </div>
      </Header>
      <main className="pt-14 sm:pt-20">
        <motion.div
          initial="hidden"
          animate="visible"
          variants={fadeIn}
        >
          <Container className="py-8 max-w-4xl mx-auto space-y-8">
            <motion.div variants={sectionReveal}>
              <div className="mb-6">
                <h1 className="text-xl font-bold text-foreground">Export Your Analysis</h1>
                <p className="text-sm text-foreground-muted mt-1">
                  Create a shareable PDF, JSON, or Markdown file
                </p>
              </div>
              <SectionToggles sections={sections} onChange={setSections} />
              <GlassCard className="p-5 mt-4">
                <h2 className="text-sm font-semibold text-foreground mb-3">PDF quality</h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {QUALITY_OPTIONS.map((opt) => (
                    <label
                      key={opt.value}
                      className={cn(
                        "flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors",
                        quality === opt.value
                          ? "border-primary/50 bg-primary/5"
                          : "border-zinc-800/50 hover:border-zinc-700/50"
                      )}
                    >
                      <input
                        type="radio"
                        name="pdf-quality"
                        value={opt.value}
                        checked={quality === opt.value}
                        onChange={() => setQuality(opt.value)}
                        className="mt-0.5"
                      />
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-medium text-foreground">{opt.label}</span>
                          <span className="text-xs text-foreground-muted/70">{opt.estimate}</span>
                        </div>
                        <p className="text-xs text-foreground-muted">{opt.description}</p>
                      </div>
                    </label>
                  ))}
                </div>
              </GlassCard>
            </motion.div>

            <motion.div variants={sectionReveal}>
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-foreground">Preview</h2>
                <div className="flex items-center gap-2 text-sm">
                  <button
                    type="button"
                    onClick={() => setPreviewMode("print")}
                    className={cn(
                      "flex items-center gap-1.5 px-3 py-1.5 rounded-lg border transition-colors",
                      previewMode === "print"
                        ? "border-primary/50 bg-primary/10 text-primary"
                        : "border-zinc-700/50 text-foreground-muted hover:border-zinc-600/50"
                    )}
                  >
                    <Printer className="h-3.5 w-3.5" />
                    Print
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewMode("screen")}
                    className={cn(
                      "flex items-center gap-1.5 px-3 py-1.5 rounded-lg border transition-colors",
                      previewMode === "screen"
                        ? "border-primary/50 bg-primary/10 text-primary"
                        : "border-zinc-700/50 text-foreground-muted hover:border-zinc-600/50"
                    )}
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Screen
                  </button>
                </div>
              </div>
              <p className="text-xs text-foreground-muted mb-3">
                {previewMode === "print"
                  ? "Showing print preview (white background) - this is what the PDF will look like"
                  : "Showing screen preview (dark theme) - PDF will use print theme"}
              </p>
              <div
                ref={previewContainerRef}
                className="max-h-[70vh] overflow-auto rounded-xl border border-zinc-800/50 relative"
              >
                <ExportDocumentPreview
                  ref={previewRef}
                  data={data}
                  sections={sections}
                  printMode={previewMode === "print"}
                />
                {previewScrollHint && (
                  <div
                    className="sticky bottom-0 left-0 right-0 h-10 pointer-events-none flex items-end justify-center pb-1 bg-gradient-to-t from-background/90 to-transparent rounded-b-xl"
                    aria-hidden
                  >
                    <span className="text-[10px] text-foreground-muted">Scroll for more</span>
                  </div>
                )}
              </div>
            </motion.div>

            <motion.div variants={sectionReveal}>
              <div className="flex flex-wrap gap-3">
                <Button
                  onClick={handlePdfExport}
                  disabled={!data || exportProgress !== null}
                  className="flex-1 min-w-[140px] h-auto py-4 flex flex-col gap-2"
                  size="lg"
                >
                  <FileDown className="h-6 w-6" />
                  <span className="font-semibold">Download PDF</span>
                  <span className="text-xs opacity-70">Includes charts & diagrams</span>
                </Button>
                <div className="flex gap-3 flex-wrap">
                  <Button
                    variant="outline"
                    onClick={() => data && exportToJSON(data)}
                    disabled={!data}
                    className="flex items-center gap-2"
                  >
                    <FileJson className="h-4 w-4" />
                    JSON
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => data && exportToMarkdown(data)}
                    disabled={!data}
                    className="flex items-center gap-2"
                  >
                    <FileText className="h-4 w-4" />
                    Markdown
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => setShareOpen(true)}
                    disabled={!data}
                    className="flex items-center gap-2"
                  >
                    <Share2 className="h-4 w-4" />
                    Share
                  </Button>
                </div>
              </div>
            </motion.div>
          </Container>
        </motion.div>
      </main>
      <ShareDialog
        open={shareOpen}
        onOpenChange={setShareOpen}
        shareUrl={shareUrl}
      />
    </div>
  );
}
