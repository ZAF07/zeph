import type { Tier } from "@/lib/api-client";
import type { Copy } from "@/lib/copy";
import { planSample, type PlanSample } from "@/lib/design-fixtures/plan";
import { tierPlan, tiers } from "@/lib/tiers";

/**
 * What the Plan page shows a User: their Tier's name and price, and each
 * Tier to switch to with what it includes, from the Pricing Copy. Billing
 * has no backend yet, so the renewal day, message count, payment method
 * and billing history stay the design's placeholders.
 *
 * @param copy - Copy holding the `pricing.` slots.
 * @param current - The User's Tier.
 * @returns The Plan page's values.
 */
export function planOfTier(copy: Copy, current: Tier): PlanSample {
  const currentPlan = tierPlan(copy, current);
  return {
    ...planSample,
    name: currentPlan.name,
    price: currentPlan.price,
    choices: tiers.map((tier) => {
      const plan = tierPlan(copy, tier);
      return {
        name: plan.name,
        price: plan.price,
        includes: plan.includes,
        isCurrent: tier === current,
      };
    }),
  };
}
