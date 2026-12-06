"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { deleteIconButton } from "@/components/button-styles";
import { DeleteIcon } from "@/components/DeleteIcon";
import { EmptyState } from "@/components/EmptyState";
import { HomeCard } from "@/components/HomeCard";
import { SaveFailedNote } from "@/components/SaveFailedNote";
import type { Reflection } from "@/lib/api-client";
import { fillCopy, readCopy, type Copy } from "@/lib/copy";
import { formatShortDay } from "@/lib/dates";
import { queryKeys } from "@/lib/queries";
import { useApiClient } from "@/lib/use-api-client";

/**
 * "Your reflections": what the User said they now see, in their own words,
 * each with the day it was kept and a delete button; after a delete, Home
 * loads again.
 *
 * @param props - `copy` is Home's Copy; `reflections` are the User's
 *   Reflections, newest first; `timeZone` is the User's.
 * @returns The card.
 */
export function HomeReflections({
  copy,
  reflections,
  timeZone,
}: {
  copy: Copy;
  reflections: Reflection[];
  timeZone?: string;
}) {
  const text = (key: string) => readCopy(copy, `home.reflections.${key}`);
  const apiClient = useApiClient();
  const queryClient = useQueryClient();
  const deleteReflection = useMutation({
    mutationFn: (id: string) => apiClient.deleteReflection(id),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.home }),
  });

  return (
    <HomeCard
      headingId="home-reflections-heading"
      title={text("title")}
      basis="wide"
    >
      {deleteReflection.isError ? (
        <SaveFailedNote>{text("delete_failed")}</SaveFailedNote>
      ) : null}
      {reflections.length === 0 ? (
        <EmptyState title={text("empty_title")} body={text("empty_body")} />
      ) : (
        <ul className="m-0 list-none p-0">
          {reflections.map((reflection) => (
            <li
              key={reflection.id}
              className="flex items-start justify-between gap-x-4 gap-y-1 border-t border-line py-3 first:border-t-0"
            >
              <div className="flex min-w-0 flex-col gap-1">
                <span className="text-[14px] text-text">{reflection.text}</span>
                <span className="text-[12px] text-soft">
                  {fillCopy(copy, "home.reflections.day", {
                    day: formatShortDay(reflection.created_at, timeZone),
                  })}
                </span>
              </div>
              <button
                type="button"
                aria-label={text("delete")}
                className={deleteIconButton}
                disabled={deleteReflection.isPending}
                onClick={() => deleteReflection.mutate(reflection.id)}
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
