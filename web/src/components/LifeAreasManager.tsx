"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { CardCount } from "@/components/CardCount";
import { CardList } from "@/components/CardList";
import { CardListFlash, type Flash } from "@/components/CardListFlash";
import { CardListLoading } from "@/components/CardListLoading";
import { FormSectionHeading } from "@/components/FormSectionHeading";
import { LifeAreaCard } from "@/components/LifeAreaCard";
import { LoadFailed } from "@/components/LoadFailed";
import type { AdminLifeArea, LifeAreaInput } from "@/lib/api-client";
import { queryKeys } from "@/lib/queries";
import { useApiClient } from "@/lib/use-api-client";

/**
 * The admin life areas list, under the Memory Categories: a folding card
 * per life area of the Life Map to change its name and description and
 * read its checklist. The ten areas are fixed: none can be added, archived
 * or deleted.
 *
 * @returns The heading and the list, or a loading or error state.
 */
export function LifeAreasManager() {
  const apiClient = useApiClient();
  const queryClient = useQueryClient();
  const [flash, setFlash] = useState<Flash | null>(null);

  const areasQuery = useQuery({
    queryKey: queryKeys.adminLifeAreas,
    queryFn: () => apiClient.listAdminLifeAreas(),
  });
  const areas = areasQuery.data;

  async function save(area: AdminLifeArea, input: LifeAreaInput) {
    setFlash(null);
    await apiClient.updateAdminLifeArea(area.area, input);
    setFlash({ text: `Saved ${input.name.trim()}.`, isError: false });
    void queryClient.invalidateQueries({ queryKey: queryKeys.lifeMap });
    await queryClient.invalidateQueries({ queryKey: queryKeys.adminLifeAreas });
  }

  return (
    <>
      <FormSectionHeading
        title="Life areas"
        caption="The parts of a User’s life the Life Map covers. Users see each name on their Memories page; the description tells Zeph what belongs there."
      />
      {areas ? (
        <CardList
          items={areas.map((area) => ({ ...area, id: area.area }))}
          count={<CardCount count={areas.length} words="life areas" />}
          startsFolded
          aboveList={<CardListFlash flash={flash} />}
          renderCard={(area, _index, folding) => (
            <LifeAreaCard
              key={area.id}
              area={area}
              isOpen={folding.isOpen}
              onToggle={folding.onToggle}
              onSave={(input) => save(area, input)}
            />
          )}
        />
      ) : null}
      {!areas && areasQuery.isError ? (
        <LoadFailed
          title="Couldn’t load the life areas"
          body="Zeph keeps using the last saved wording."
          onRetry={() => void areasQuery.refetch()}
        />
      ) : null}
      {!areas && !areasQuery.isError ? (
        <CardListLoading label="Loading life areas" />
      ) : null}
    </>
  );
}
