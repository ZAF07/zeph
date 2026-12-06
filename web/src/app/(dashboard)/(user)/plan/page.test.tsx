import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import PlanPage from "@/app/(dashboard)/(user)/plan/page";
import type { Me, Tier } from "@/lib/api-client";
import type { Copy } from "@/lib/copy";
import { seedCopy } from "@/test/copy";
import { userWithRole } from "@/test/fixtures";
import { renderWithQueries } from "@/test/render-with-queries";

const fakeEnv = vi.hoisted(() => ({ designFixtures: false }));
const loadCopy = vi.hoisted(() => vi.fn<() => Promise<Copy | null>>());
const apiClient = vi.hoisted(() => ({ getMe: vi.fn<() => Promise<Me>>() }));

vi.mock("@/env", () => ({ env: fakeEnv }));
vi.mock("@/lib/server-copy", () => ({ loadCopy }));
vi.mock("@/lib/use-api-client", () => ({ useApiClient: () => apiClient }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

/**
 * Renders the Plan page for a User on a Tier.
 *
 * @param tier - The User's Tier.
 */
async function renderPlanFor(tier: Tier) {
  apiClient.getMe.mockResolvedValue({ ...userWithRole("user"), tier });
  renderWithQueries(await PlanPage());
}

/**
 * Finds one Tier's card under "Change plan" by its name.
 *
 * @param name - The Tier's name.
 * @returns The card.
 */
function choiceCard(name: string): HTMLElement {
  const heading = screen.getByRole("heading", { level: 3, name });
  return heading.parentElement?.parentElement as HTMLElement;
}

describe("PlanPage", () => {
  beforeEach(() => {
    fakeEnv.designFixtures = false;
    loadCopy.mockReset();
    loadCopy.mockResolvedValue(seedCopy());
    apiClient.getMe.mockReset();
  });

  it("shows the User's Tier with its price and marks it among the three", async () => {
    await renderPlanFor("reflect");

    expect(
      await screen.findByText("Reflect", { selector: "span" }),
    ).toBeVisible();
    expect(screen.getByText("· S$12 /month")).toBeVisible();
    expect(within(choiceCard("Reflect")).getByText("Your plan")).toBeVisible();
    expect(
      within(choiceCard("Reflect")).getByRole("button", {
        name: "Current plan",
      }),
    ).toBeDisabled();
    expect(
      within(choiceCard("Understand")).queryByText("Your plan"),
    ).toBeNull();
    expect(
      within(choiceCard("Act")).getByText("Practices picked for you"),
    ).toBeVisible();
    expect(
      within(choiceCard("Understand")).getByText("Patterns Zeph notices"),
    ).toBeVisible();
  });

  it("keeps billing as to build, with the design's placeholders", async () => {
    await renderPlanFor("understand");

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "PlanTo build",
    );
    expect(await screen.findByText("Renews on [RENEWAL DATE].")).toBeVisible();
  });

  it("shows the drawn sample in design-fixture mode", async () => {
    fakeEnv.designFixtures = true;

    renderWithQueries(await PlanPage());

    expect(screen.getAllByText("[PLAN NAME]").length).toBeGreaterThan(0);
    expect(apiClient.getMe).not.toHaveBeenCalled();
    expect(loadCopy).not.toHaveBeenCalled();
  });

  it("shows the error state when Copy can't be read", async () => {
    loadCopy.mockResolvedValue(null);

    renderWithQueries(await PlanPage());

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Couldn’t load this page",
    );
  });
});
