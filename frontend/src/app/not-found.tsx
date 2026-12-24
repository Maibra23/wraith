import Link from "next/link";
import { Header } from "@/components/layout/header";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-background board-grid flex flex-col">
      <Header />
      <main className="flex-1 flex flex-col items-center justify-center gap-4 p-6 text-center">
        <h1 className="text-4xl font-bold tracking-tight text-foreground">Page not found</h1>
        <p className="text-foreground-muted">
          The page you are looking for does not exist or has been moved.
        </p>
        <Button asChild variant="default">
          <Link href="/">Go home</Link>
        </Button>
      </main>
    </div>
  );
}
