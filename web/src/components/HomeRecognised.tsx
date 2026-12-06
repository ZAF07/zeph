import { EmptyState } from "@/components/EmptyState";
import { HomeCard } from "@/components/HomeCard";
import { cardListRow } from "@/components/card-styles";
import type { RecognisedFormulation } from "@/lib/api-client";
import { fillCopy, readCopy, type Copy } from "@/lib/copy";
import { formatShortDay } from "@/lib/dates";

/**
 * "What you've recognised": the possible reasons the User said fit them,
 * each with the day they recognised it.
 *
 * @param props - `copy` is Home's Copy; `recognised` are the recognised
 *   Formulations, first recognised first; `timeZone` is the User's.
 * @returns The card.
 */
export function HomeRecognised({
  copy,
  recognised,
  timeZone,
}: {
  copy: Copy;
  recognised: RecognisedFormulation[];
  timeZone?: string;
}) {
  const text = (key: string) => readCopy(copy, `home.recognised.${key}`);
  return (
    <HomeCard
      headingId="home-recognised-heading"
      title={text("title")}
      basis="wide"
    >
      {recognised.length === 0 ? (
        <EmptyState title={text("empty_title")} body={text("empty_body")} />
      ) : (
        <ul className="m-0 list-none p-0">
          {recognised.map((formulation) => (
            <li key={formulation.id} className={cardListRow}>
              <span className="text-[14px] text-text">
                {formulation.hypothesis}
              </span>
              <span className="text-[12px] text-soft">
                {fillCopy(copy, "home.recognised.day", {
                  day: formatShortDay(formulation.recognised_at, timeZone),
                })}
              </span>
            </li>
          ))}
        </ul>
      )}
    </HomeCard>
  );
}
