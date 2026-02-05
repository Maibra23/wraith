"use client";

import * as React from "react";
import Link from "next/link";
import { Header } from "@/components/layout/header";
import { Container } from "@/components/layout/container";
import { GlassCard } from "@/components/ui/glass-card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/hooks/use-toast";
import { getAnalysis } from "@/lib/api";
import {
  exportAsJSON,
  exportAsMarkdown,
  exportAsPDF,
  generateShareURL,
  downloadFile,
  copyToClipboard,
} from "@/lib/export";
import type { AnalysisResult } from "@/types/analysis";
import { LAYOUT } from "@/lib/constants";
import {
  ArrowLeft,
  FileJson,
  FileText,
  FileDown,
  Share2,
  Download,
  Copy,
  Check,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface ExportPageContentProps {
  sessionId: string;
}

interface ExportCardProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  onExport: () => void;
  onCopy?: () => void;
  disabled?: boolean;
  loading?: boolean;
}

function ExportCard({
  icon,
  title,
  description,
  onExport,
  onCopy,
  disabled,
  loading,
}: ExportCardProps) {
  return (
    <GlassCard className="p-6">
      <div className="flex items-start gap-4">
        <div className="p-3 rounded-lg bg-primary/10 text-primary shrink-0">
          {icon}
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-lg font-semibold text-foreground mb-1">
            {title}
          </h3>
          <p className="text-sm text-foreground-muted mb-4">{description}</p>
          <div className="flex gap-2">
            <Button
              onClick={onExport}
              disabled={disabled || loading}
              size="sm"
              className="gap-2"
            >
              <Download className="h-4 w-4" />
              {loading ? "Exporting..." : "Export"}
            </Button>
            {onCopy && (
              <Button
                onClick={onCopy}
                disabled={disabled || loading}
                size="sm"
                variant="outline"
                className="gap-2"
              >
                <Copy className="h-4 w-4" />
                Copy
              </Button>
            )}
          </div>
        </div>
      </div>
    </GlassCard>
  );
}

function PreviewCard({
  title,
  content,
  maxHeight = "400px",
}: {
  title: string;
  content: string;
  maxHeight?: string;
}) {
  const [copied, setCopied] = React.useState(false);

  const handleCopy = async () => {
    const success = await copyToClipboard(content);
    if (success) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <GlassCard className="p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-foreground">{title}</h3>
        <Button
          onClick={handleCopy}
          size="sm"
          variant="ghost"
          className="gap-2"
        >
          {copied ? (
            <>
              <Check className="h-4 w-4 text-success" />
              Copied
            </>
          ) : (
            <>
              <Copy className="h-4 w-4" />
              Copy
            </>
          )}
        </Button>
      </div>
      <div
        className={cn(
          "rounded-lg bg-background-elevated p-4 overflow-auto font-mono text-xs text-foreground-muted",
          "border border-zinc-800/50"
        )}
        style={{ maxHeight }}
      >
        <pre className="whitespace-pre-wrap break-words">{content}</pre>
      </div>
    </GlassCard>
  );
}

export function ExportPageContent({ sessionId }: ExportPageContentProps) {
  const { toast } = useToast();
  const [data, setData] = React.useState<AnalysisResult | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [exporting, setExporting] = React.useState<string | null>(null);

  React.useEffect(() => {
    const fetchData = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await getAnalysis(sessionId);
        if (!res.ok) {
          const err = await res.json().catch(() => ({ detail: res.statusText }));
          throw new Error(err.detail ?? "Failed to load analysis");
        }
        const json = await res.json();
        setData(json);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Something went wrong");
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [sessionId]);

  const handleExportJSON = () => {
    if (!data) return;
    setExporting("json");
    try {
      const json = exportAsJSON(data);
      downloadFile(json, `analysis-${sessionId}.json`, "application/json");
      toast({
        title: "Success",
        description: "Analysis exported as JSON",
      });
    } catch (e) {
      toast({
        title: "Error",
        description: "Failed to export JSON",
        variant: "destructive",
      });
    } finally {
      setExporting(null);
    }
  };

  const handleCopyJSON = async () => {
    if (!data) return;
    const json = exportAsJSON(data);
    const success = await copyToClipboard(json);
    toast({
      title: success ? "Copied" : "Error",
      description: success ? "JSON copied to clipboard" : "Failed to copy JSON",
      variant: success ? "default" : "destructive",
    });
  };

  const handleExportMarkdown = () => {
    if (!data) return;
    setExporting("markdown");
    try {
      const markdown = exportAsMarkdown(data);
      downloadFile(markdown, `analysis-${sessionId}.md`, "text/markdown");
      toast({
        title: "Success",
        description: "Analysis exported as Markdown",
      });
    } catch (e) {
      toast({
        title: "Error",
        description: "Failed to export Markdown",
        variant: "destructive",
      });
    } finally {
      setExporting(null);
    }
  };

  const handleCopyMarkdown = async () => {
    if (!data) return;
    const markdown = exportAsMarkdown(data);
    const success = await copyToClipboard(markdown);
    toast({
      title: success ? "Copied" : "Error",
      description: success
        ? "Markdown copied to clipboard"
        : "Failed to copy Markdown",
      variant: success ? "default" : "destructive",
    });
  };

  const handleExportPDF = async () => {
    if (!data) return;
    setExporting("pdf");
    try {
      await exportAsPDF("export-preview", `analysis-${sessionId}.pdf`);
      toast({
        title: "Success",
        description: "Analysis exported as PDF",
      });
    } catch (e) {
      toast({
        title: "Error",
        description: "Failed to export PDF",
        variant: "destructive",
      });
    } finally {
      setExporting(null);
    }
  };

  const handleShare = async () => {
    const shareURL = generateShareURL(sessionId);
    const success = await copyToClipboard(shareURL);
    toast({
      title: success ? "Link Copied" : "Error",
      description: success
        ? "Share link copied to clipboard"
        : "Failed to copy link",
      variant: success ? "default" : "destructive",
    });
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
            <span className="font-semibold text-foreground">Wraith</span>
            <div className="w-10" />
          </div>
        </Header>
        <main className="pt-[64px]">
          <Container className="py-8 max-w-4xl mx-auto space-y-6">
            <Skeleton className="h-12 w-48" />
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Skeleton className="h-48" />
              <Skeleton className="h-48" />
              <Skeleton className="h-48" />
              <Skeleton className="h-48" />
            </div>
          </Container>
        </main>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="min-h-screen bg-background">
        <Header>
          <div className="h-full flex items-center justify-between px-4 w-full">
            <Button variant="ghost" size="icon" asChild>
              <Link href={`/results/${sessionId}`}>
                <ArrowLeft className="h-5 w-5" />
              </Link>
            </Button>
            <span className="font-semibold text-foreground">Wraith</span>
            <div className="w-10" />
          </div>
        </Header>
        <main className="pt-[64px]">
          <Container className="py-12 max-w-md mx-auto text-center space-y-4">
            <p className="text-foreground-muted">{error || "Analysis not found"}</p>
            <Button asChild>
              <Link href={`/results/${sessionId}`}>Back to Results</Link>
            </Button>
          </Container>
        </main>
      </div>
    );
  }

  const markdownPreview = exportAsMarkdown(data);

  return (
    <div className="min-h-screen bg-background">
      <Header>
        <div className="h-full flex items-center justify-between px-4 w-full">
          <Button variant="ghost" size="icon" asChild>
            <Link href={`/results/${sessionId}`}>
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
          <span className="font-semibold text-foreground">Wraith</span>
          <div className="w-10" />
        </div>
      </Header>
      <main className="pt-[64px]" style={{ paddingTop: LAYOUT.headerHeight + 16 }}>
        <Container className="py-8 max-w-4xl mx-auto space-y-8">
          <div>
            <h1 className="text-3xl font-bold text-foreground mb-2">
              Export Analysis
            </h1>
            <p className="text-foreground-muted">
              Download your analysis in various formats or share it with others.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <ExportCard
              icon={<FileJson className="h-6 w-6" />}
              title="JSON"
              description="Export as structured JSON data for programmatic use"
              onExport={handleExportJSON}
              onCopy={handleCopyJSON}
              disabled={!data}
              loading={exporting === "json"}
            />

            <ExportCard
              icon={<FileText className="h-6 w-6" />}
              title="Markdown"
              description="Export as formatted Markdown document"
              onExport={handleExportMarkdown}
              onCopy={handleCopyMarkdown}
              disabled={!data}
              loading={exporting === "markdown"}
            />

            <ExportCard
              icon={<FileDown className="h-6 w-6" />}
              title="PDF"
              description="Export as PDF document for printing or sharing"
              onExport={handleExportPDF}
              disabled={!data}
              loading={exporting === "pdf"}
            />

            <ExportCard
              icon={<Share2 className="h-6 w-6" />}
              title="Share Link"
              description="Copy a shareable link to this analysis"
              onExport={handleShare}
              disabled={false}
            />
          </div>

          <div id="export-preview">
            <PreviewCard
              title="Markdown Preview"
              content={markdownPreview}
              maxHeight="600px"
            />
          </div>
        </Container>
      </main>
    </div>
  );
}
