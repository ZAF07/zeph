"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { deleteIconButton } from "@/components/button-styles";
import { DeleteIcon } from "@/components/DeleteIcon";
import { EmptyState } from "@/components/EmptyState";
import { HomeCard } from "@/components/HomeCard";
import { SaveFailedNote } from "@/components/SaveFailedNote";
import type { ChangePlan } from "@/lib/api-client";
import { readCopy, type Copy } from "@/lib/copy";
import { changePlanDetails } from "@/lib/home";
import { queryKeys } from "@/lib/queries";
import { useApiClient } from "@/lib/use-api-client";

/**
 * "Your change plans": each change the User wants, in their words, with the
 * practice, how often, the tries so far and the day it started (the dots
 * between them are hidden from screen readers), and a delete button; after a
 * delete, Home loads again.
 *
 * @param props - `copy` is Home's Copy; `changePlans` are the User's Change
 *   Plans, newest first; `timeZone` is the User's.
 * @returns The card.
 */
export function HomeChangePlans({
  copy,
  changePlans,
  timeZone,
}: {
  copy: Copy;
  changePlans: ChangePlan[];
  timeZone?: string;
}) {
  const text = (key: string) => readCopy(copy, `home.change_plans.${key}`);
  const apiClient = useApiClient();
  const queryClient = useQueryClient();
  const deleteChangePlan = useMutation({
    mutationFn: (id: string) => apiClient.deleteChangePlan(id),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.home }),
  });

  return (
    <HomeCard
      headingId="home-change-plans-heading"
      title={text("title")}
      basis="wide"
    >
      {deleteChangePlan.isError ? (
        <SaveFailedNote>{text("delete_failed")}</SaveFailedNote>
      ) : null}
      {changePlans.length === 0 ? (
        <EmptyState title={text("empty_title")} body={text("empty_body")} />
      ) : (
        <ul className="m-0 list-none p-0">
          {changePlans.map((changePlan) => (
            <li
              key={changePlan.id}
              className="flex items-start justify-between gap-x-4 gap-y-1 border-t border-line py-3 first:border-t-0"
            >
              <div className="flex min-w-0 flex-col gap-1">
                <span className="text-[14px] text-text">{changePlan.goal}</span>
                <span className="text-[12px] text-soft">
                  {changePlanDetails(copy, changePlan, timeZone).map(
                    (part, index) => (
                      <span key={index}>
                        {index > 0 ? <span aria-hidden="true"> · </span> : null}
                        {part}
                      </span>
                    ),
                  )}
                </span>
              </div>
              <button
                type="button"
                aria-label={text("delete")}
                className={deleteIconButton}
                disabled={deleteChangePlan.isPending}
                onClick={() => deleteChangePlan.mutate(changePlan.id)}
              >
                <DeleteIcon />
              </button>
            </li>
          ))}
        </ul>
      )}
    </HomeCard>
  );
}
