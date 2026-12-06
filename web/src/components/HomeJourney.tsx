import { EmptyState } from "@/components/EmptyState";
import { HomeCard } from "@/components/HomeCard";
import { cardListRow } from "@/components/card-styles";
import type { HomeJourney as HomeJourneyItem } from "@/lib/api-client";
import { fillCopy, readCopy, type Copy } from "@/lib/copy";

/**
 * "Your journey": the User's active Journeys, each with the possible reason
 * it is about and, in plain words, its stage and next step.
 *
 * @param props - `copy` is Home's Copy; `journeys` are the active Journeys,
 *   oldest first.
 * @returns The card.
 */
export function HomeJourney({
  copy,
  journeys,
}: {
  copy: Copy;
  journeys: HomeJourneyItem[];
}) {
  const text = (key: string) => readCopy(copy, `home.journey.${key}`);
  return (
    <HomeCard
      headingId="home-journey-heading"
      title={text("title")}
      basis="wide"
    >
      {journeys.length === 0 ? (
        <EmptyState title={text("empty_title")} body={text("empty_body")} />
      ) : (
        <ul className="m-0 list-none p-0">
          {journeys.map((journey) => (
            <li key={journey.id} className={cardListRow}>
              <span className="text-[14px] text-text">
                {journey.hypothesis}
              </span>
              <span className="text-[12px] text-soft">
                {fillCopy(copy, "home.journey.next", {
                  stage: text(`stage.${journey.stage}`),
                  step: text(`step.${journey.next_step}`),
                })}
              </span>
            </li>
          ))}
        </ul>
      )}
    </HomeCard>
  );
}
