import { fireEvent, render, screen } from "@testing-library/react";
import { ResultsPageContent } from "@/components/results/results-page-content";
import ExamplesPage from "@/app/examples/page";
import { SOLVED_EXAMPLES } from "@/lib/solved-examples";

describe("solved examples", () => {
  const originalFetch = global.fetch;
  const fetchMock = jest.fn(() => Promise.reject(new Error("backend is off")));

  beforeEach(() => {
    fetchMock.mockClear();
    global.fetch = fetchMock as unknown as typeof fetch;
  });
  afterEach(() => {
    global.fetch = originalFetch;
  });

  it("lists all six with a link to each", () => {
    render(<ExamplesPage />);
    expect(SOLVED_EXAMPLES).toHaveLength(6);
    for (const { id, title } of SOLVED_EXAMPLES) {
      expect(screen.getByText(title).closest("a")).toHaveAttribute("href", `/examples/${id}`);
    }
  });

  it.each(SOLVED_EXAMPLES.map((e) => [e.id, e] as const))("shows %s without asking the backend", (id, example) => {
    render(<ResultsPageContent sessionId={id} example={example} />);
    expect(screen.getByText(example.scenario)).toBeInTheDocument();
    expect(screen.getByText("Recommended move")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Expand all/ }));
    expect(screen.getByText(example.result.explanation.outcome)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("offers nothing that needs the backend", () => {
    const example = SOLVED_EXAMPLES[0];
    render(<ResultsPageContent sessionId={example.id} example={example} />);
    fireEvent.click(screen.getByRole("button", { name: /Check our reading/ }));
    for (const box of screen.getAllByRole("textbox")) expect(box).toHaveAttribute("readonly");
    expect(screen.queryByRole("button", { name: /re-solve|re-analyze|export/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/re-solve/i)).not.toBeInTheDocument();
  });

  it("shows every warning when asked", () => {
    const example = SOLVED_EXAMPLES[0];
    const warnings = ["First note.", "Second note.", "Third note.", "Fourth note."];
    const result = { ...example.result, warnings };
    render(<ResultsPageContent sessionId={example.id} example={{ ...example, result }} />);
    expect(screen.queryByText("Third note.")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Show 2 more" }));
    for (const w of warnings) expect(screen.getByText(w)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Show \d+ more/ })).not.toBeInTheDocument();
  });
});
