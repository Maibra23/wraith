import type { Metadata } from "next";
import Link from "next/link";
import { Container } from "@/components/layout/container";
import { Header } from "@/components/layout/header";
import { SOLVED_EXAMPLES } from "@/lib/solved-examples";

export const metadata: Metadata = {
  title: "Solved examples | Wraith",
  description: "Six everyday situations with their game theory solution",
};

export default function ExamplesPage() {
  return (
    <div className="min-h-screen bg-background board-grid">
      <Header>
        <Link
          href="/"
          className="focus-ring rounded-sm text-sm text-foreground-muted no-underline transition-colors hover:text-foreground"
        >
          New situation
        </Link>
      </Header>
      <main>
        <Container className="pt-10 pb-16 sm:pt-16">
          <h1 className="text-center text-3xl font-bold tracking-tight text-foreground sm:text-5xl">Solved examples</h1>
          <p className="mx-auto mt-4 max-w-xl text-center text-base text-foreground-muted sm:text-lg">
            Six everyday situations, each a different kind of game, calculated with the solvers of this app.
          </p>
          <ul className="mx-auto mt-10 grid max-w-5xl grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {SOLVED_EXAMPLES.map((example) => (
              <li key={example.id}>
                <Link
                  href={`/examples/${example.id}`}
                  className="focus-ring flex h-full flex-col gap-2 rounded-2xl border border-line bg-background-card p-5 no-underline transition-colors hover:border-line-strong hover:bg-background-elevated"
                >
                  <span className="font-mono text-xs uppercase tracking-[1.2px] text-foreground-muted">{example.topic}</span>
                  <span className="text-lg font-semibold text-foreground">{example.title}</span>
                  <span className="text-sm leading-relaxed text-foreground-muted">{example.teaser}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Container>
      </main>
    </div>
  );
}
