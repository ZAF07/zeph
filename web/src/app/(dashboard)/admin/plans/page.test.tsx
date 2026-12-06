import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import AdminPlansPage from "@/app/(dashboard)/admin/plans/page";
import type { EveryoneTier, Tier } from "@/lib/api-client";
import type { Copy } from "@/lib/copy";
import { seedCopy } from "@/test/copy";
import { renderWithQueries } from "@/test/render-with-queries";

const loadCopy = vi.hoisted(() => vi.fn<() => Promise<Copy | null>>());
const apiClient = vi.hoisted(() => ({
  getEveryoneTier: vi.fn<() => Promise<EveryoneTier>>(),
  setEveryoneTier: vi.fn<(tier: Tier) => Promise<EveryoneTier>>(),
}));

vi.mock("@/lib/server-copy", () => ({ loadCopy }));
vi.mock("@/lib/use-api-client", () => ({ useApiClient: () => apiClient }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

const neverChanged: EveryoneTier = {
  tier: "understand",
  changed_by_email: null,
  changed_at: null,
};

describe("AdminPlansPage", () => {
  beforeEach(() => {
    loadCopy.mockReset();
    loadCopy.mockResolvedValue(seedCopy());
    apiClient.getEveryoneTier.mockReset();
    apiClient.setEveryoneTier.mockReset();
    apiClient.getEveryoneTier.mockResolvedValue(neverChanged);
  });

  it("shows the Tier for everyone and the three Tiers from the Pricing Copy", async () => {
    renderWithQueries(await AdminPlansPage());

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Plans",
    );
    const select = await screen.findByLabelText("Tier for everyone");
    expect(select).toHaveValue("understand");
    expect(screen.getByText("Never changed")).toBeVisible();
    expect(screen.getByText("Get to know yourself.")).toBeVisible();
    expect(screen.getByText("S$12")).toBeVisible();
    expect(
      screen.getByText(
        "Everything in Reflect · Practices picked for you · Plans and follow-ups at times you choose · Reviews of what's working",
      ),
    ).toBeVisible();
  });

  it("saves a new Tier for everyone as soon as it is chosen", async () => {
    apiClient.setEveryoneTier.mockResolvedValue({
      tier: "reflect",
      changed_by_email: "zaf@example.com",
      changed_at: "2026-12-06T09:00:00Z",
    });
    renderWithQueries(await AdminPlansPage());

    fireEvent.change(await screen.findByLabelText("Tier for everyone"), {
      target: { value: "reflect" },
    });

    expect(await screen.findByText(/by zaf@example.com/)).toBeVisible();
    expect(apiClient.setEveryoneTier).toHaveBeenCalledWith("reflect");
    expect(screen.getByLabelText("Tier for everyone")).toHaveValue("reflect");
  });

  it("says when the Tier for everyone couldn't be changed", async () => {
    apiClient.setEveryoneTier.mockRejectedValue(new Error("down"));
    renderWithQueries(await AdminPlansPage());

    fireEvent.change(await screen.findByLabelText("Tier for everyone"), {
      target: { value: "act" },
    });

    expect(
      await screen.findByText(
        "Couldn’t change the Tier for everyone. It is still Understand.",
      ),
    ).toBeVisible();
  });
});
