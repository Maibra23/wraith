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

  it("treats You with a role as you, but not a name that starts with You", () => {
    expect(possessive("You (buyer)")).toBe("Your");
    expect(verbFor("You (buyer)", "choose")).toBe("choose");
    expect(possessive("Young")).toBe("Young's");
    expect(verbFor("You and Sam", "choose")).toBe("chooses");
  });
});
