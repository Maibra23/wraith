"use client";

import * as React from "react";
import Link from "next/link";
import { Header } from "@/components/layout/header";
import { Container } from "@/components/layout/container";
import { ExportCard } from "@/components/export/export-card";
import { PdfPreview } from "@/components/export/pdf-preview";
import { ShareDialog } from "@/components/export/share-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getAnalysis } from "@/lib/api";
import {
  exportToPDF,
  exportToJSON,
  exportToMarkdown,
} from "@/lib/export";
import type { AnalysisResult } from "@/types/analysis";
import { LAYOUT } from "@/lib/constants";
import { ArrowLeft, FileDown, FileJson, FileText, Share2 } from "lucide-react";

interface ExportPageContentProps {
  sessionId: string;
}

export function ExportPageContent({ sessionId }: ExportPageContentProps) {
  const [data, setData] = React.useState<AnalysisResult | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [shareOpen, setShareOpen] = React.useState(false);
  const pdfRef = React.useRef<HTMLDivElement>(null);

  const fetchAnalysis = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getAnalysis(sessionId);
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail ?? err.message ?? "Failed to load analysis");
      }
      const json = await res.json();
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

  const handlePdf = () => {
    if (!data) return;
    exportToPDF(data, pdfRef.current);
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
        <main className="pt-[64px]" style={{ paddingTop: LAYOUT.headerHeight + 16 }}>
          <Container className="py-8 max-w-6xl mx-auto space-y-6">
            <Skeleton className="h-48 w-full rounded-2xl" />
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {[1, 2, 3, 4].map((i) => (
                <Skeleton key={i} className="h-36 rounded-2xl" />
              ))}
            </div>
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
        <main className="pt-[64px]" style={{ paddingTop: LAYOUT.headerHeight + 16 }}>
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
      <Header>
        <div className="h-full flex items-center justify-between px-4 w-full">
          <Button variant="ghost" size="icon" asChild>
            <Link href={`/results/${sessionId}`}>
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
          <span className="font-semibold text-foreground">Export</span>
          <Button variant="ghost" size="icon" asChild>
            <Link href={`/results/${sessionId}`}>
              <FileDown className="h-5 w-5" />
            </Link>
          </Button>
        </div>
      </Header>
      <main className="pt-[64px]" style={{ paddingTop: LAYOUT.headerHeight + 16 }}>
        <Container className="py-8 max-w-6xl mx-auto space-y-8">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-2">
              <h2 className="text-lg font-semibold text-foreground mb-4">
                Preview
              </h2>
              <div ref={pdfRef}>
                <PdfPreview result={data} />
              </div>
            </div>
            <div>
              <h2 className="text-lg font-semibold text-foreground mb-4">
                Export options
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-4">
                <ExportCard
                  icon={FileDown}
                  formatName="PDF"
                  description="Download as a styled PDF document."
                  onDownload={handlePdf}
                  disabled={!data}
                />
                <ExportCard
                  icon={FileJson}
                  formatName="JSON"
                  description="Download raw analysis data as JSON."
                  onDownload={() => exportToJSON(data)}
                  disabled={!data}
                />
                <ExportCard
                  icon={FileText}
                  formatName="Markdown"
                  description="Download as a Markdown (.md) file."
                  onDownload={() => exportToMarkdown(data)}
                  disabled={!data}
                />
                <ExportCard
                  icon={Share2}
                  formatName="Share"
                  description="Copy link to share the results page."
                  onDownload={() => setShareOpen(true)}
                  disabled={!data}
                />
              </div>
            </div>
          </div>
        </Container>
      </main>
      <ShareDialog
        open={shareOpen}
        onOpenChange={setShareOpen}
        shareUrl={shareUrl}
      />
    </div>
  );
}
