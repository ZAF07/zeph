"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { filledPill, outlinedPill } from "@/components/card-styles";
import { EmptyState } from "@/components/EmptyState";
import { MemoriesPanelHeading } from "@/components/MemoriesPanelHeading";
import { MemoryCard } from "@/components/MemoryCard";
import { SaveFailedNote } from "@/components/SaveFailedNote";
import type { Pattern } from "@/lib/api-client";
import { type Copy, fillCopy, readCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/queries";
import { useApiClient } from "@/lib/use-api-client";

/**
 * The Patterns tab: each Pattern Zeph has noticed, with its name, what it
 * is, the situation and how the User responds in it, and whether it is
 * emerging, established or faded; each can be deleted, so Zeph forgets it.
 *
 * @param props - `patterns` are the User's Patterns, in the order to show
 *   them, and `copy` is the Memories page's Copy.
 * @returns The tab's content.
 */
export function PatternsList({
  patterns,
  copy,
}: {
  patterns: Pattern[];
  copy: Copy;
}) {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  const deletePattern = useMutation({
    mutationFn: (patternId: string) => apiClient.deletePattern(patternId),
    onSuccess: (_, patternId) =>
      queryClient.setQueryData(
        queryKeys.patterns,
        patterns.filter((pattern) => pattern.id !== patternId),
      ),
  });

  return (
    <>
      <MemoriesPanelHeading
        title={readCopy(copy, "memories.patterns.heading")}
        body={readCopy(copy, "memories.patterns.lead")}
      />

      {deletePattern.isError ? (
        <SaveFailedNote>
          {readCopy(copy, "memories.delete_failed")}
        </SaveFailedNote>
      ) : null}

      {patterns.length > 0 ? (
        <ul className="m-0 flex list-none flex-col gap-6 p-0">
          {patterns.map((pattern) => (
            <li key={pattern.id}>
              <MemoryCard
                deleteLabel={fillCopy(copy, "memories.patterns.delete", {
                  pattern: pattern.name,
                })}
                isDeleting={deletePattern.isPending}
                onDelete={() => deletePattern.mutate(pattern.id)}
                compact
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="text-[16px] font-normal text-text">
                      {pattern.name}
                    </span>
                    <span
                      className={
                        pattern.status === "established"
                          ? filledPill
                          : outlinedPill
                      }
                    >
                      {readCopy(
                        copy,
                        `memories.patterns.status.${pattern.status}`,
                      )}
                    </span>
                  </div>
                  <p className="mt-2 mb-0 text-[14px] text-soft">
                    {pattern.description}
                  </p>
                  <p className="mt-1.5 mb-0 text-[14px] text-soft">
                    {fillCopy(copy, "memories.patterns.situation_response", {
                      situation: pattern.situation,
                      response: pattern.response,
                    })}
                  </p>
                </div>
              </MemoryCard>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          title={readCopy(copy, "memories.patterns.empty_title")}
          body={readCopy(copy, "memories.patterns.empty_body")}
        />
      )}
    </>
  );
}
