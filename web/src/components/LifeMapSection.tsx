"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { EmptyState } from "@/components/EmptyState";
import { MemoriesPanelHeading } from "@/components/MemoriesPanelHeading";
import { MemoryCard } from "@/components/MemoryCard";
import { SaveFailedNote } from "@/components/SaveFailedNote";
import type { LifeArea, LifeMapArea } from "@/lib/api-client";
import { type Copy, fillCopy, readCopy } from "@/lib/copy";
import { formatShortDay } from "@/lib/dates";
import { queryKeys } from "@/lib/queries";
import { useApiClient } from "@/lib/use-api-client";

/**
 * The Life Map on the Life map tab: one card per life area Zeph knows
 * something about, with the area's name, what Zeph knows and when it was
 * last written; each can be deleted, and the Life Map then loads again.
 * The areas Zeph knows nothing about yet are named together in one line
 * under the cards.
 *
 * @param props - `areas` is the User's Life Map, every life area in its
 *   fixed order, `copy` is the Memories page's Copy, and `timeZone` is the
 *   User's time zone.
 * @returns The section.
 */
export function LifeMapSection({
  areas,
  copy,
  timeZone,
}: {
  areas: LifeMapArea[];
  copy: Copy;
  timeZone?: string;
}) {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();

  const deleteArea = useMutation({
    mutationFn: (area: LifeArea) => apiClient.deleteLifeMapArea(area),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.lifeMap }),
  });

  const knownAreas = areas.filter((area) => area.known !== null);
  const unknownNames = areas
    .filter((area) => area.known === null)
    .map((area) => area.name);

  return (
    <>
      <MemoriesPanelHeading
        title={readCopy(copy, "memories.life_map.heading")}
        body={readCopy(copy, "memories.life_map.lead")}
      />

      {deleteArea.isError ? (
        <SaveFailedNote>
          {readCopy(copy, "memories.delete_failed")}
        </SaveFailedNote>
      ) : null}

      {knownAreas.length > 0 ? (
        <ul className="m-0 flex list-none flex-col gap-6 p-0">
          {knownAreas.map((area) => (
            <li key={area.area}>
              <MemoryCard
                deleteLabel={fillCopy(copy, "memories.life_map.delete", {
                  area: area.name,
                })}
                isDeleting={deleteArea.isPending}
                onDelete={() => deleteArea.mutate(area.area)}
                compact
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="text-[16px] font-normal text-text">
                      {area.name}
                    </span>
                  </div>
                  <p className="mt-2 mb-1.5 text-[14px] text-soft">
                    {area.known}
                  </p>
                  {area.updated_at ? (
                    <span className="text-[12px] text-soft">
                      {fillCopy(copy, "memories.life_map.updated", {
                        day: formatShortDay(area.updated_at, timeZone),
                      })}
                    </span>
                  ) : null}
                </div>
              </MemoryCard>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          title={readCopy(copy, "memories.life_map.empty_title")}
          body={readCopy(copy, "memories.life_map.empty_body")}
        />
      )}

      {knownAreas.length > 0 && unknownNames.length > 0 ? (
        <p className="m-0 text-[14px] text-soft">
          {fillCopy(copy, "memories.life_map.unknown", {
            areas: unknownNames.join(", "),
          })}
        </p>
      ) : null}
    </>
  );
}
