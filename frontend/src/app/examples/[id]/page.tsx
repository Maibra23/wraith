import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ResultsPageContent } from "@/components/results/results-page-content";
import { SOLVED_EXAMPLES } from "@/lib/solved-examples";

interface PageProps {
  params: Promise<{ id: string }>;
}

export const dynamicParams = false;

export function generateStaticParams() {
  return SOLVED_EXAMPLES.map(({ id }) => ({ id }));
}

async function findExample(params: PageProps["params"]) {
  const { id } = await params;
  return SOLVED_EXAMPLES.find((example) => example.id === id) ?? notFound();
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { title, teaser } = await findExample(params);
  return { title: `${title} | Wraith`, description: teaser };
}

export default async function SolvedExamplePage({ params }: PageProps) {
  const example = await findExample(params);
  return <ResultsPageContent sessionId={example.id} example={example} />;
}
