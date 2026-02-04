import { ResultsPageContent } from "@/components/results/results-page-content";

interface PageProps {
  params: Promise<{ sessionId: string }> | { sessionId: string };
}

export default async function ResultsPage({ params }: PageProps) {
  const resolved = await Promise.resolve(params);
  return <ResultsPageContent sessionId={resolved.sessionId} />;
}
