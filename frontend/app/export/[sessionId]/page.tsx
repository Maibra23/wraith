import { ExportPageContent } from "@/components/export/export-page-content";

interface PageProps {
  params: Promise<{ sessionId: string }> | { sessionId: string };
}

export default async function ExportPage({ params }: PageProps) {
  const resolved = await Promise.resolve(params);
  return <ExportPageContent sessionId={resolved.sessionId} />;
}
