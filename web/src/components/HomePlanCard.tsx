import Link from "next/link";

import { secondaryButton } from "@/components/button-styles";
import { HomeCard } from "@/components/HomeCard";
import { ToBuildTag } from "@/components/ToBuildTag";
import type { Tier } from "@/lib/api-client";
import { fillCopy, readCopy, type Copy } from "@/lib/copy";
import { tierPlan } from "@/lib/tiers";

/**
 * The Dashboard home card for the User's Plan: their Tier's name and price
 * from the Pricing Copy. Billing has no backend yet, so the renewal line
 * stays the design's placeholder and the card keeps the "To build" tag.
 *
 * @param props - `copy` is Home's Copy with the Pricing slots; `tier` is
 *   the User's Tier.
 * @returns The card.
 */
export function HomePlanCard({ copy, tier }: { copy: Copy; tier: Tier }) {
  const text = (key: string) => readCopy(copy, `home.plan.${key}`);
  const plan = tierPlan(copy, tier);
  return (
    <HomeCard
      headingId="home-plan-heading"
      title={
        <>
          {text("title")}
          <ToBuildTag />
        </>
      }
      caption={text("caption")}
      basis="wide"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[22px] font-normal text-cream">
            {fillCopy(copy, "home.plan.name", { plan: plan.name })}
          </span>
          <span className="text-[13px] text-soft">
            {" "}
            {fillCopy(copy, "home.plan.price", { price: plan.price })}
          </span>
        </div>
        <Link href="/plan" className={secondaryButton}>
          {text("manage_button")}
        </Link>
      </div>
    </HomeCard>
  );
}
