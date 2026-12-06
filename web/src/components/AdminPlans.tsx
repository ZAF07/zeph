"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { FieldRow } from "@/components/FieldRow";
import { FieldRows } from "@/components/FieldRows";
import { FieldSelect } from "@/components/FieldSelect";
import { FormSectionHeading } from "@/components/FormSectionHeading";
import { LoadFailed } from "@/components/LoadFailed";
import { LoadingPanel } from "@/components/LoadingPanel";
import { SaveFailedNote } from "@/components/SaveFailedNote";
import type { EveryoneTier, Tier } from "@/lib/api-client";
import type { Copy } from "@/lib/copy";
import { lastChangeNote } from "@/lib/features";
import { queryKeys, reloadUserPages } from "@/lib/queries";
import { tierNames } from "@/lib/tier-names";
import { tierPlan, tiers } from "@/lib/tiers";
import { useApiClient } from "@/lib/use-api-client";

const tierOptions = tiers.map((tier) => ({
  value: tier,
  label: tierNames[tier],
}));

/**
 * The admin Plans page's body: the Tier for everyone, which saves as soon
 * as it is chosen, then the three Tiers with what each includes and its
 * price, from the Pricing Copy.
 *
 * @param props - `copy` holds the Pricing slots.
 * @returns The page body, or a loading block or error with Try again.
 */
export function AdminPlans({ copy }: { copy: Copy }) {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();
  const everyoneQuery = useQuery({
    queryKey: queryKeys.everyoneTier,
    queryFn: () => apiClient.getEveryoneTier(),
  });
  const setForEveryone = useMutation({
    mutationFn: (tier: Tier) => apiClient.setEveryoneTier(tier),
    onSuccess: (changed) => {
      queryClient.setQueryData<EveryoneTier>(queryKeys.everyoneTier, changed);
      void queryClient.invalidateQueries({ queryKey: queryKeys.adminUsers });
      reloadUserPages(queryClient);
    },
  });
  const everyone = everyoneQuery.data;

  if (!everyone) {
    if (everyoneQuery.isError) {
      return (
        <LoadFailed
          title="Couldn’t load the Tier for everyone"
          body="Everyone keeps their Tier."
          onRetry={() => void everyoneQuery.refetch()}
        />
      );
    }
    return <LoadingPanel shape="card" label="Loading Tiers" />;
  }

  return (
    <>
      {setForEveryone.isError ? (
        <SaveFailedNote>
          Couldn’t change the Tier for everyone. It is still{" "}
          {tierNames[everyone.tier]}.
        </SaveFailedNote>
      ) : null}
      <FieldRows>
        <FieldRow
          title="Tier for everyone"
          caption="Every User without a Tier of their own has this one. Set one User’s Tier on Users."
          htmlFor="everyone-tier"
          note={
            <div className="text-[12px] text-soft">
              {lastChangeNote(everyone)}
            </div>
          }
        >
          <FieldSelect
            id="everyone-tier"
            value={everyone.tier}
            options={tierOptions}
            onChange={(tier) => {
              if (tier !== everyone.tier) {
                setForEveryone.mutate(tier as Tier);
              }
            }}
          />
        </FieldRow>
      </FieldRows>
      <FormSectionHeading
        title="The Tiers"
        caption="Each includes the ones before it. Names, lines and prices are the Pricing Copy."
      />
      <FieldRows>
        {tiers.map((tier) => {
          const plan = tierPlan(copy, tier);
          return (
            <FieldRow
              key={tier}
              title={plan.name}
              caption={plan.blurb}
              note={
                <div className="text-[12px] text-soft">
                  {plan.includes.join(" · ")}
                </div>
              }
            >
              <span className="text-[15px] text-text">{plan.price}</span>
            </FieldRow>
          );
        })}
      </FieldRows>
    </>
  );
}
