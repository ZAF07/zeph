import { PageHeader } from "@/components/PageHeader";
import { PlanDetails } from "@/components/PlanDetails";
import { SiteLoadFailed } from "@/components/SiteLoadFailed";
import { ToBuildTag } from "@/components/ToBuildTag";
import { UserPlan } from "@/components/UserPlan";
import { env } from "@/env";
import { pickCopy } from "@/lib/copy";
import { planSample } from "@/lib/design-fixtures/plan";
import { loadCopy } from "@/lib/server-copy";

/**
 * The Plan page: the User's Tier, what it includes and the Tiers to switch
 * to, from the Pricing Copy. Billing has no backend yet, so its parts show
 * the design's placeholders and the title keeps the "To build" tag. In
 * design-fixture mode the whole page shows the drawn sample values.
 *
 * @returns The page, or the error state when Copy can't be read.
 */
export default async function PlanPage() {
  const designFixtures = env.designFixtures;
  const copy = designFixtures ? {} : await loadCopy();
  if (!copy) {
    return <SiteLoadFailed />;
  }
  return (
    <>
      <PageHeader
        eyebrow="Plan"
        title={
          <>
            Plan
            <ToBuildTag />
          </>
        }
        lead="What you are on, what it includes and how you are billed."
      />
      {designFixtures ? (
        <PlanDetails plan={planSample} />
      ) : (
        <UserPlan copy={pickCopy(copy, ["pricing."])} />
      )}
    </>
  );
}
