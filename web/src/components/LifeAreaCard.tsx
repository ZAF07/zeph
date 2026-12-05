"use client";

import { useState } from "react";

import { CardSaveBar } from "@/components/CardSaveBar";
import { FoldingCard } from "@/components/FoldingCard";
import { MemoryCategoryFields } from "@/components/MemoryCategoryFields";
import type { AdminLifeArea, LifeAreaInput } from "@/lib/api-client";
import { useCardAction } from "@/lib/use-card-action";

/**
 * One life area as a card of the card list. The folded row shows its name
 * and the start of its description. Open, it has the name and description
 * to change, the checklist of what a close friend would know (read only)
 * and the save bar. A life area can't be added, archived or deleted.
 *
 * @param props - `area` is the life area as saved; `isOpen` and `onToggle`
 *   open and fold it; `onSave` saves the name and description and rejects
 *   if the backend refuses.
 * @returns The card.
 */
export function LifeAreaCard({
  area,
  isOpen,
  onToggle,
  onSave,
}: {
  area: AdminLifeArea;
  isOpen: boolean;
  onToggle: () => void;
  onSave: (input: LifeAreaInput) => Promise<void>;
}) {
  const [name, setName] = useState(area.name);
  const [description, setDescription] = useState(area.description);
  const action = useCardAction();

  const isDirty = name !== area.name || description !== area.description;
  const isComplete = name.trim() !== "" && description.trim() !== "";

  return (
    <FoldingCard
      title={area.name}
      summary={area.description}
      isDirty={isDirty}
      isOpen={isOpen}
      onToggle={onToggle}
    >
      <MemoryCategoryFields
        name={name}
        description={description}
        onNameChange={(next) => {
          setName(next);
          action.clearFailure();
        }}
        onDescriptionChange={(next) => {
          setDescription(next);
          action.clearFailure();
        }}
      />
      <div className="flex flex-col gap-1.5">
        <span className="text-[13px] text-soft">
          What a close friend would know
        </span>
        <ul
          aria-label={`What a close friend would know about ${area.name}`}
          className="m-0 flex list-none flex-col gap-1 p-0 text-[15px] text-text"
        >
          {area.checklist.map((point) => (
            <li key={point}>{point}</li>
          ))}
        </ul>
        <span className="text-[12px] text-soft">
          Zeph gets curious about the points it is still missing. This list
          can’t be changed here.
        </span>
      </div>
      <CardSaveBar
        note="Changes apply from the next Conversation after saving."
        failedMessage={action.failedMessage}
        isDirty={isDirty}
        canSave={isDirty && isComplete}
        isBusy={action.isBusy}
        onDiscard={() => {
          setName(area.name);
          setDescription(area.description);
          action.clearFailure();
        }}
        onSave={() =>
          void action.run(
            () => onSave({ name, description }),
            "Couldn’t save the life area. Please try again.",
          )
        }
      />
    </FoldingCard>
  );
}
