import type { Tier, UserTierChoice } from "@/lib/api-client";
import { readCopy, type Copy } from "@/lib/copy";

/** Every Tier, lowest first. */
export const tiers: Tier[] = ["understand", "reflect", "act"];

/** Each Tier's name as Admins see it, the same in every Copy. */
export const tierNames: Record<Tier, string> = {
  understand: "Understand",
  reflect: "Reflect",
  act: "Act",
};

/**
 * Tells whether a value, such as a chosen option, is a Tier.
 *
 * @param value - The value.
 * @returns True when it is one of the Tiers.
 */
export function isTier(value: string): value is Tier {
  return (tiers as string[]).includes(value);
}

/**
 * Tells whether a value, such as a chosen option, is an Admin's choice of
 * Tier for one User: "default" or a Tier.
 *
 * @param value - The value.
 * @returns True when it is "default" or one of the Tiers.
 */
export function isUserTierChoice(value: string): value is UserTierChoice {
  return value === "default" || isTier(value);
}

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
