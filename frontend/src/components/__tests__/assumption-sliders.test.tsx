import { fireEvent, render, screen } from "@testing-library/react";
import { AssumptionSliders } from "../results/assumption-sliders";

beforeAll(() => {
  global.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
});

async function tooltipFor(label: string) {
  const param = { current: 450, min: 0, max: 1350, step: 0.5, label };
  render(<AssumptionSliders parameters={{ "outside_options.player_1": param }} onRefine={jest.fn()} isRefining={false} />);
  fireEvent.focus(screen.getByRole("button", { name: `About ${label}` }));
  return (await screen.findByRole("tooltip")).textContent;
}

describe("AssumptionSliders", () => {
  it("explains a bidder's value as the value of the prize", async () => {
    expect(await tooltipFor("What winning is worth to you")).toContain("The value of the prize to this bidder");
  });

  it("explains a negotiator's fallback as a backup option", async () => {
    expect(await tooltipFor("What you get with no deal")).toContain("Your backup option if no deal is reached");
  });
});
