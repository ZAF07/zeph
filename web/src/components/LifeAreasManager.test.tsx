import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { LifeAreasManager } from "@/components/LifeAreasManager";
import { ApiError, type AdminLifeArea, type ApiClient } from "@/lib/api-client";
import { renderWithQueries } from "@/test/render-with-queries";

const apiClient = {
  listAdminLifeAreas: vi.fn<ApiClient["listAdminLifeAreas"]>(),
  updateAdminLifeArea: vi.fn<ApiClient["updateAdminLifeArea"]>(),
};

vi.mock("@/lib/use-api-client", () => ({
  useApiClient: () => apiClient,
}));

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
}));

const work: AdminLifeArea = {
  area: "work",
  name: "Work and career",
  description: "Their job or studies and where they want it to go.",
  checklist: ["What they do for work or study", "How they feel about it"],
};
const family: AdminLifeArea = {
  area: "family",
  name: "Family",
  description: "Parents, siblings, children and other relatives.",
  checklist: ["Who is in their family"],
};

async function openCard(name: string): Promise<ReturnType<typeof within>> {
  const user = userEvent.setup();
  const card = within(await screen.findByRole("region", { name }));
  await user.click(card.getByRole("button", { name: new RegExp(`^${name}`) }));
  return card;
}

describe("LifeAreasManager", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    apiClient.listAdminLifeAreas.mockResolvedValue([work, family]);
  });

  it("lists every life area with its name, description and checklist", async () => {
    renderWithQueries(<LifeAreasManager />);

    const workCard = await openCard("Work and career");

    expect(screen.getByRole("heading", { name: "Life areas" })).toBeVisible();
    expect(
      screen.getByText("life areas", { exact: false, selector: "span" }),
    ).toHaveTextContent("2 life areas");
    expect(workCard.getByLabelText("Name")).toHaveValue("Work and career");
    expect(workCard.getByLabelText("Description")).toHaveValue(
      "Their job or studies and where they want it to go.",
    );
    const checklist = within(
      workCard.getByRole("list", {
        name: "What a close friend would know about Work and career",
      }),
    );
    expect(
      checklist.getAllByRole("listitem").map((point) => point.textContent),
    ).toEqual(["What they do for work or study", "How they feel about it"]);
    expect(screen.getByRole("region", { name: "Family" })).toBeInTheDocument();
  });

  it("has no way to add, archive or delete a life area", async () => {
    renderWithQueries(<LifeAreasManager />);

    await openCard("Work and career");

    expect(
      screen.queryByRole("button", { name: /Add|Archive|Remove|Delete/ }),
    ).toBeNull();
  });

  it("saves a changed name and description and shows the saved area", async () => {
    const user = userEvent.setup();
    const renamed = { ...work, name: "Work", description: "Their job." };
    apiClient.updateAdminLifeArea.mockResolvedValue(renamed);
    renderWithQueries(<LifeAreasManager />);
    const workCard = await openCard("Work and career");
    apiClient.listAdminLifeAreas.mockResolvedValue([renamed, family]);

    await user.clear(workCard.getByLabelText("Name"));
    await user.type(workCard.getByLabelText("Name"), "Work");
    await user.clear(workCard.getByLabelText("Description"));
    await user.type(workCard.getByLabelText("Description"), "Their job.");
    await user.click(workCard.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Saved Work.")).toBeVisible();
    expect(apiClient.updateAdminLifeArea).toHaveBeenCalledWith("work", {
      name: "Work",
      description: "Their job.",
    });
    expect(
      await screen.findByRole("region", { name: "Work" }),
    ).toBeInTheDocument();
  });

  it("can't save a blank name", async () => {
    const user = userEvent.setup();
    renderWithQueries(<LifeAreasManager />);
    const workCard = await openCard("Work and career");

    await user.clear(workCard.getByLabelText("Name"));

    expect(workCard.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("shows the backend's reason when a save is refused and keeps the text", async () => {
    const user = userEvent.setup();
    apiClient.updateAdminLifeArea.mockRejectedValue(
      new ApiError(
        422,
        "/api/admin/life-areas/work",
        "A life area's name can be at most 60 characters.",
      ),
    );
    renderWithQueries(<LifeAreasManager />);
    const workCard = await openCard("Work and career");

    await user.type(workCard.getByLabelText("Name"), " and more");
    await user.click(workCard.getByRole("button", { name: "Save" }));

    expect(await workCard.findByRole("alert")).toHaveTextContent(
      "A life area's name can be at most 60 characters.",
    );
    expect(workCard.getByLabelText("Name")).toHaveValue(
      "Work and career and more",
    );
    expect(workCard.getByRole("button", { name: "Try again" })).toBeEnabled();
  });

  it("offers Try again when the life areas can't be loaded", async () => {
    apiClient.listAdminLifeAreas
      .mockRejectedValueOnce(new Error("down"))
      .mockResolvedValue([work, family]);
    const user = userEvent.setup();
    renderWithQueries(<LifeAreasManager />);

    expect(
      await screen.findByText("Couldn’t load the life areas"),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(
      await screen.findByRole("region", { name: "Work and career" }),
    ).toBeInTheDocument();
  });
});
