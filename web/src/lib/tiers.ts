import type { Tier } from "@/lib/api-client";
import { readCopy, type Copy } from "@/lib/copy";

/** Every Tier, lowest first. */
export const tiers: Tier[] = ["understand", "reflect", "act"];

/**
 * Each Tier's Pricing Copy slots. The slots kept their keys from the
 * placeholder plans (Free, Plus, Pro) when the plans were named after the
 * Tiers.
 */
const pricingKeys: Record<Tier, string> = {
  understand: "pricing.free",
  reflect: "pricing.plus",
  act: "pricing.pro",
};

const mostIncludedLines = 4;

/** A Tier as the Pricing Copy describes it. */
export type TierPlan = {
  tier: Tier;
  name: string;
  blurb: string;
  price: string;
  includes: string[];
};

/**
 * Reads one Tier's name, line under the name, price and what it includes
 * from the Pricing Copy.
 *
 * @param copy - Copy holding the `pricing.` slots.
 * @param tier - The Tier.
 * @returns The Tier's plan; included lines with no slot are left out.
 */
export function tierPlan(copy: Copy, tier: Tier): TierPlan {
  const key = pricingKeys[tier];
  const includes: string[] = [];
  for (let number = 1; number <= mostIncludedLines; number += 1) {
    const line = copy[`${key}.feature_${number}`];
    if (line !== undefined) {
      includes.push(line);
    }
  }
  return {
    tier,
    name: readCopy(copy, `${key}.name`),
    blurb: readCopy(copy, `${key}.blurb`),
    price: readCopy(copy, `${key}.price`),
    includes,
  };
}
