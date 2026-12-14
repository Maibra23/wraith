import { possessive, verbFor } from "@/lib/player-names";

describe("player names", () => {
  it("uses your for a player called You", () => {
    expect(possessive("You")).toBe("Your");
    expect(possessive("you", false)).toBe("your");
    expect(possessive("Sam")).toBe("Sam's");
    expect(possessive("Sam", false)).toBe("Sam's");
  });

  it("makes the verb agree with the player", () => {
    expect(verbFor("You", "choose")).toBe("choose");
    expect(verbFor("Sam", "choose")).toBe("chooses");
  });
});
