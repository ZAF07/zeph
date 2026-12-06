import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { UserTierChoice } from "@/components/UserTierChoice";
import type { AdminUser, ApiClient, UserTier } from "@/lib/api-client";
import { renderWithQueries } from "@/test/render-with-queries";

const apiClient = {
  getUserTier: vi.fn<ApiClient["getUserTier"]>(),
  setUserTier: vi.fn<ApiClient["setUserTier"]>(),
};

vi.mock("@/lib/use-api-client", () => ({
  useApiClient: () => apiClient,
}));

const ren: AdminUser = {
  id: "ren",
  name: "Ren Okafor",
  email: "ren@example.com",
  role: "user",
  signed_up_at: "2026-10-05T09:00:00Z",
  telegram_connected: true,
  conversation_count: 3,
  messages_sent: 20,
  life_thread_count: 0,
  move_outcome_count: 0,
  observation_count: 0,
  pattern_count: 0,
  formulation_counts: {
    hypothesised: 0,
    exploring: 0,
    supported_and_relevant: 0,
    set_aside: 0,
  },
  journey_counts: { active: 0, paused: 0, ended: 0 },
  journey_steps_reached: 0,
  reflection_count: 0,
  tier: "understand",
  has_portrait: false,
};

const followingEveryone: UserTier = {
  tier: "reflect",
  choice: "default",
  everyone: "reflect",
  changed_by_email: null,
  changed_at: null,
};

const ownAct: UserTier = {
  tier: "act",
  choice: "act",
  everyone: "reflect",
  changed_by_email: "zaf@example.com",
  changed_at: "2026-12-06T09:00:00Z",
};

/**
 * Renders the Tier row with its select labelled, as the side panel does.
 */
function renderTierRow() {
  renderWithQueries(
    <>
      <label htmlFor="user-tier">Tier</label>
      <UserTierChoice user={ren} />
    </>,
  );
}

describe("UserTierChoice", () => {
  beforeEach(() => {
    apiClient.getUserTier.mockReset();
    apiClient.setUserTier.mockReset();
  });

  it("shows a User following everyone's Tier with Default chosen", async () => {
    apiClient.getUserTier.mockResolvedValue(followingEveryone);

    renderTierRow();

    expect(await screen.findByText("Follows everyone’s Tier")).toBeVisible();
    expect(screen.getByText("Reflect", { selector: "div" })).toBeVisible();
    expect(screen.getByLabelText("Tier")).toHaveValue("default");
    expect(
      screen.getByRole("option", { name: "Default (Reflect)" }),
    ).toBeInTheDocument();
  });

  it("saves a User's own Tier and says who set it", async () => {
    apiClient.getUserTier.mockResolvedValue(followingEveryone);
    apiClient.setUserTier.mockResolvedValue(ownAct);
    renderTierRow();

    await userEvent.selectOptions(await screen.findByLabelText("Tier"), "act");

    expect(apiClient.setUserTier).toHaveBeenCalledWith("ren", "act");
    expect(await screen.findByText("This user’s own Tier")).toBeVisible();
    expect(screen.getByText(/by zaf@example.com/)).toBeVisible();
    expect(screen.getByLabelText("Tier")).toHaveValue("act");
  });

  it("drops the User's own Tier when set back to Default", async () => {
    apiClient.getUserTier.mockResolvedValue(ownAct);
    apiClient.setUserTier.mockResolvedValue(followingEveryone);
    renderTierRow();

    await userEvent.selectOptions(
      await screen.findByLabelText("Tier"),
      "default",
    );

    expect(apiClient.setUserTier).toHaveBeenCalledWith("ren", "default");
    expect(await screen.findByText("Follows everyone’s Tier")).toBeVisible();
  });

  it("says when the Tier couldn't be changed", async () => {
    apiClient.getUserTier.mockResolvedValue(followingEveryone);
    apiClient.setUserTier.mockRejectedValue(new Error("down"));
    renderTierRow();

    await userEvent.selectOptions(await screen.findByLabelText("Tier"), "act");

    expect(
      await screen.findByText(
        "Couldn’t change Ren Okafor’s Tier. It is still Reflect.",
      ),
    ).toBeVisible();
  });
});
