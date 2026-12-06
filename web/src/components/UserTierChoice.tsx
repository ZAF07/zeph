"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { FieldSelect } from "@/components/FieldSelect";
import { LoadFailed } from "@/components/LoadFailed";
import { LoadingPanel } from "@/components/LoadingPanel";
import { SaveFailedNote } from "@/components/SaveFailedNote";
import type { AdminUser, UserTier, UserTierChoice } from "@/lib/api-client";
import { lastChangeNote } from "@/lib/features";
import { queryKeys, reloadUserPages } from "@/lib/queries";
import { tierNames } from "@/lib/tier-names";
import { tiers } from "@/lib/tiers";
import { useApiClient } from "@/lib/use-api-client";
import { displayNameOf } from "@/lib/users";

/**
 * One User's Tier in the Users side panel: which Tier they have, whether it
 * is their own or everyone's, and a choice of Default (everyone's) or one
 * Tier. Choosing Default drops their own Tier. A choice saves as soon as it
 * is made.
 *
 * @param props - `user` is the User whose Tier is shown.
 * @returns The Tier row, or a loading or error state.
 */
export function UserTierChoice({ user }: { user: AdminUser }) {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();
  const displayName = displayNameOf(user);
  const userTierKey = queryKeys.userTier(user.id);

  const userTierQuery = useQuery({
    queryKey: userTierKey,
    queryFn: () => apiClient.getUserTier(user.id),
  });
  const setChoice = useMutation({
    mutationFn: (choice: UserTierChoice) =>
      apiClient.setUserTier(user.id, choice),
    onSuccess: (changed) => {
      queryClient.setQueryData<UserTier>(userTierKey, changed);
      void queryClient.invalidateQueries({ queryKey: queryKeys.adminUsers });
      reloadUserPages(queryClient);
    },
  });
  const userTier = userTierQuery.data;

  if (userTierQuery.isPending) {
    return <LoadingPanel shape="card" label="Loading Tier" />;
  }

  if (!userTier) {
    return (
      <LoadFailed
        title="Couldn’t load the Tier"
        body="This User’s Tier is unchanged."
        onRetry={() => void userTierQuery.refetch()}
      />
    );
  }

  const options = [
    { value: "default", label: `Default (${tierNames[userTier.everyone]})` },
    ...tiers.map((tier) => ({ value: tier, label: tierNames[tier] })),
  ];

  return (
    <>
      {setChoice.isError ? (
        <SaveFailedNote>
          Couldn’t change {displayName}’s Tier. It is still{" "}
          {tierNames[userTier.tier]}.
        </SaveFailedNote>
      ) : null}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[14px] text-text">
            {tierNames[userTier.tier]}
          </div>
          <div className="text-[12px] text-soft">
            {userTier.choice === "default"
              ? "Follows everyone’s Tier"
              : "This user’s own Tier"}
          </div>
          {userTier.choice !== "default" ? (
            <div className="text-[12px] text-soft">
              {lastChangeNote(userTier)}
            </div>
          ) : null}
        </div>
        <div className="min-w-0 flex-[0_1_220px]">
          <FieldSelect
            id="user-tier"
            value={userTier.choice}
            options={options}
            onChange={(choice) => {
              if (choice !== userTier.choice) {
                setChoice.mutate(choice as UserTierChoice);
              }
            }}
          />
        </div>
      </div>
    </>
  );
}
