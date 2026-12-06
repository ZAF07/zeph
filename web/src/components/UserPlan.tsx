"use client";

import { LoadFailed } from "@/components/LoadFailed";
import { LoadingPanel } from "@/components/LoadingPanel";
import { PlanDetails } from "@/components/PlanDetails";
import type { Copy } from "@/lib/copy";
import { planOfTier } from "@/lib/plan";
import { useMe } from "@/lib/queries";

/**
 * The Plan page's body for the signed-in User: their Tier and the Tiers to
 * switch to, from the Pricing Copy.
 *
 * @param props - `copy` holds the Pricing slots.
 * @returns The plan, a loading panel, or an error with Try again.
 */
export function UserPlan({ copy }: { copy: Copy }) {
  const meQuery = useMe();
  const me = meQuery.data;

  if (meQuery.isPending) {
    return <LoadingPanel shape="card" label="Loading your plan" />;
  }

  if (!me) {
    return (
      <LoadFailed
        title="Couldn’t load your plan"
        body="Your plan hasn’t changed."
        onRetry={() => void meQuery.refetch()}
      />
    );
  }

  return <PlanDetails plan={planOfTier(copy, me.tier)} />;
}
