import type { Tier } from "@/lib/api-client";

/** Each Tier's name as Admins see it, the same in every Copy. */
export const tierNames: Record<Tier, string> = {
  understand: "Understand",
  reflect: "Reflect",
  act: "Act",
};
