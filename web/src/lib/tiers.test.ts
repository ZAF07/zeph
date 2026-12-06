import { describe, expect, it } from "vitest";

import { tierPlan } from "@/lib/tiers";
import { seedCopy } from "@/test/copy";

describe("tierPlan", () => {
  it("reads each Tier's name, line, price and what it includes from the Pricing Copy", () => {
    const copy = seedCopy();

    expect(tierPlan(copy, "understand")).toEqual({
      tier: "understand",
      name: "Understand",
      blurb: "Get to know yourself.",
      price: "S$0",
      includes: [
        "Natural conversations that remember you",
        "Patterns Zeph notices",
        "Possible reasons why, explored together",
      ],
    });
    expect(tierPlan(copy, "reflect").includes).toHaveLength(4);
    expect(tierPlan(copy, "act").name).toBe("Act");
    expect(tierPlan(copy, "act").price).toBe("S$19");
  });
});
