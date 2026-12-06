import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Memories } from "@/components/Memories";
import type {
  ApiClient,
  DaySummary,
  LifeMapArea,
  LifeThread,
  MemoryGroup,
  Pattern,
  SharedPhoto,
  UserPortrait,
} from "@/lib/api-client";
import { markedCopy, seedCopy, wordsNotFromCopy } from "@/test/copy";
import { userWithRole } from "@/test/fixtures";
import { renderWithQueries } from "@/test/render-with-queries";

const apiClient = {
  getMe: vi.fn<ApiClient["getMe"]>(),
  updatePreferences: vi.fn<ApiClient["updatePreferences"]>(),
  listMemoryGroups: vi.fn<ApiClient["listMemoryGroups"]>(),
  deleteMemoryItem: vi.fn<ApiClient["deleteMemoryItem"]>(),
  deleteAllMemoryItems: vi.fn<ApiClient["deleteAllMemoryItems"]>(),
  listDaySummaries: vi.fn<ApiClient["listDaySummaries"]>(),
  deleteDaySummary: vi.fn<ApiClient["deleteDaySummary"]>(),
  listSharedPhotos: vi.fn<ApiClient["listSharedPhotos"]>(),
  getSharedPhotoImage: vi.fn<ApiClient["getSharedPhotoImage"]>(),
  deleteSharedPhoto: vi.fn<ApiClient["deleteSharedPhoto"]>(),
  listLifeThreads: vi.fn<ApiClient["listLifeThreads"]>(),
  deleteLifeThread: vi.fn<ApiClient["deleteLifeThread"]>(),
  listPatterns: vi.fn<ApiClient["listPatterns"]>(),
  deletePattern: vi.fn<ApiClient["deletePattern"]>(),
  listLifeMap: vi.fn<ApiClient["listLifeMap"]>(),
  deleteLifeMapArea: vi.fn<ApiClient["deleteLifeMapArea"]>(),
  getUserPortrait: vi.fn<ApiClient["getUserPortrait"]>(),
  deleteUserPortrait: vi.fn<ApiClient["deleteUserPortrait"]>(),
};

vi.mock("@/lib/use-api-client", () => ({
  useApiClient: () => apiClient,
}));

const navigation = { search: "" };

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(navigation.search),
}));

const maya = { ...userWithRole("user"), time_zone: "UTC" };

const groups: MemoryGroup[] = [
  {
    category: "Life details",
    items: [
      {
        id: "item-1",
        content: "Started a new role in product design",
        source: "conversation",
        created_at: "2026-10-02T09:00:00Z",
        updated_at: "2026-10-02T09:00:00Z",
      },
      {
        id: "item-2",
        content: "Goes by Maya",
        source: "onboarding",
        created_at: "2026-09-30T09:00:00Z",
        updated_at: "2026-09-30T09:00:00Z",
      },
    ],
  },
  {
    category: "What helps",
    items: [
      {
        id: "item-3",
        content: "Walking helps when thoughts spiral",
        source: "conversation",
        created_at: "2026-10-15T09:00:00Z",
        updated_at: "2026-10-15T09:00:00Z",
      },
    ],
  },
];

const summaries: DaySummary[] = [
  {
    id: "summary-1",
    summary: "Talked through whether to accept the new role.",
    mood: "unsettled at first, then calmer",
    offered: "Suggested a walk; they said it helped.",
    day: "2026-11-11",
    written_at: "2026-11-11T23:30:00Z",
  },
  {
    id: "summary-2",
    summary: "A short Conversation after a morning swim.",
    mood: "light and content",
    offered: "",
    day: "2026-11-09",
    written_at: "2026-11-09T09:00:00Z",
  },
];

const lifeThreads: LifeThread[] = [
  {
    id: "thread-1",
    title: "Falling-out with Mei",
    story: "Fell out with their sister Mei in February over money.",
    is_open: true,
    updated_at: "2026-11-12T09:00:00Z",
  },
  {
    id: "thread-2",
    title: "Moving flat",
    story: "Moved into the new flat in March.",
    is_open: false,
    updated_at: "2026-10-03T09:00:00Z",
  },
];

const patterns: Pattern[] = [
  {
    id: "pattern-1",
    name: "Going quiet when criticised",
    description: "Pulls back and stops replying when their work is criticised.",
    situation: "Someone criticises their work",
    response: "Goes quiet and withdraws",
    status: "established",
  },
  {
    id: "pattern-2",
    name: "Saying yes too fast",
    description: "Agrees to extra work before checking they have the time.",
    situation: "Asked to take on more",
    response: "Says yes straight away",
    status: "emerging",
  },
  {
    id: "pattern-3",
    name: "Late-night planning",
    description: "Plans the whole week late at night when worried.",
    situation: "Worried on a Sunday night",
    response: "Stays up planning",
    status: "faded",
  },
];

const portrait: UserPortrait = {
  text: "Maya is a designer weighing a new role. Walks help; pep talks don’t.",
  updated_at: "2026-11-13T09:00:00Z",
};

const lifeMap: LifeMapArea[] = [
  {
    area: "work",
    name: "Work and career",
    description: "Their job or studies.",
    known: "Designs products at a small studio and is weighing a new role.",
    updated_at: "2026-11-14T09:00:00Z",
  },
  {
    area: "family",
    name: "Family",
    description: "Parents, siblings, children.",
    known: "Close to their sister Mei, though they fell out over money.",
    updated_at: "2026-11-12T09:00:00Z",
  },
  {
    area: "partner",
    name: "Partner",
    description: "Their partner or love life.",
    known: null,
    updated_at: null,
  },
  {
    area: "money",
    name: "Money",
    description: "How they stand with money.",
    known: null,
    updated_at: null,
  },
];

const sharedPhotos: SharedPhoto[] = [
  {
    id: "photo-1",
    description: "A ginger cat asleep on a sunny windowsill.",
    note: "Miso is their cat, who keeps them company at home.",
    caption: "this is Miso",
    sent_at: "2026-11-10T09:00:00Z",
  },
  {
    id: "photo-2",
    description: "A hand-thrown blue mug on a kitchen counter.",
    note: "The first mug they made at their pottery class.",
    caption: "",
    sent_at: "2026-11-02T09:00:00Z",
  },
];

describe("Memories", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    navigation.search = "";
    window.history.replaceState({}, "", "/memories");
    apiClient.getMe.mockResolvedValue(maya);
    apiClient.listMemoryGroups.mockResolvedValue(groups);
    apiClient.listDaySummaries.mockResolvedValue(summaries);
    apiClient.deleteMemoryItem.mockResolvedValue(undefined);
    apiClient.deleteAllMemoryItems.mockResolvedValue(undefined);
    apiClient.deleteDaySummary.mockResolvedValue(undefined);
    apiClient.listSharedPhotos.mockResolvedValue(sharedPhotos);
    apiClient.getSharedPhotoImage.mockResolvedValue(
      new Blob(["jpeg"], { type: "image/jpeg" }),
    );
    apiClient.deleteSharedPhoto.mockResolvedValue(undefined);
    apiClient.listLifeThreads.mockResolvedValue(lifeThreads);
    apiClient.deleteLifeThread.mockResolvedValue(undefined);
    apiClient.listPatterns.mockResolvedValue(patterns);
    apiClient.deletePattern.mockResolvedValue(undefined);
    apiClient.listLifeMap.mockResolvedValue(lifeMap);
    apiClient.deleteLifeMapArea.mockResolvedValue(undefined);
    apiClient.getUserPortrait.mockResolvedValue(portrait);
    apiClient.deleteUserPortrait.mockResolvedValue(undefined);
    URL.createObjectURL = vi.fn(() => "blob:photo");
    URL.revokeObjectURL = vi.fn();
  });

  it("swaps the panel and sets ?tab= when a tab is clicked, without a page load", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    const lifeMapTab = await screen.findByRole("tab", { name: "Life map" });

    await user.click(screen.getByRole("tab", { name: "Photos" }));

    expect(window.location.pathname).toBe("/memories");
    expect(window.location.search).toBe("?tab=photos");
    expect(screen.getByRole("tab", { name: "Photos" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("heading", { name: "Photos" })).toBeVisible();
    expect(screen.queryByText(portrait.text)).not.toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Life map" })).toBe(lifeMapTab);

    await user.click(lifeMapTab);

    expect(window.location.search).toBe("");
    expect(screen.getByText(portrait.text)).toBeVisible();
  });

  it("keeps other query flags when it sets ?tab=", async () => {
    navigation.search = "design=menu-open";
    window.history.replaceState({}, "", "/memories?design=menu-open");
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(await screen.findByRole("tab", { name: "Facts" }));

    expect(window.location.search).toBe("?design=menu-open&tab=facts");
  });

  it.each([
    ["patterns", "Patterns", "Patterns"],
    ["threads", "What's going on", "What's going on in your life"],
    ["facts", "Facts", "Delete all memories"],
    ["summaries", "Conversation Summaries", "Conversation Summaries"],
    ["photos", "Photos", "Photos"],
  ])(
    "opens the %s tab when loaded with ?tab=",
    async (tab, tabName, heading) => {
      navigation.search = `tab=${tab}`;
      renderWithQueries(<Memories copy={seedCopy()} />);

      expect(
        await screen.findByRole("heading", { name: heading }),
      ).toBeVisible();
      expect(screen.getByRole("tab", { name: tabName })).toHaveAttribute(
        "aria-selected",
        "true",
      );
    },
  );

  it("has no User Memory switch or Memory-off notice", async () => {
    renderWithQueries(<Memories copy={seedCopy()} />);

    expect(await screen.findByText(portrait.text)).toBeVisible();
    expect(screen.queryByRole("switch")).not.toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(apiClient.updatePreferences).not.toHaveBeenCalled();
  });

  it.each(["nonsense", "about", "helps", "memories"])(
    "opens the Life map tab when loaded with ?tab=%s",
    async (tab) => {
      navigation.search = `tab=${tab}`;
      renderWithQueries(<Memories copy={seedCopy()} />);

      expect(
        await screen.findByRole("heading", { name: "Your life map" }),
      ).toBeVisible();
      expect(screen.getByRole("tab", { name: "Life map" })).toHaveAttribute(
        "aria-selected",
        "true",
      );
    },
  );

  it("lists the tabs with the Life map first and no What helps you or About you tab", async () => {
    renderWithQueries(<Memories copy={seedCopy()} />);

    await screen.findByRole("tabpanel");

    expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Life map",
      "Patterns",
      "What's going on",
      "Facts",
      "Conversation Summaries",
      "Photos",
    ]);
    expect(screen.getByRole("tab", { name: "Life map" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(apiClient.listLifeMap).toHaveBeenCalled();
  });

  it("shows the Life Map by default: the Portrait, then what Zeph knows in each life area", async () => {
    renderWithQueries(<Memories copy={seedCopy()} />);

    expect(
      await screen.findByRole("heading", { name: "Your life map" }),
    ).toBeVisible();
    expect(window.location.search).toBe("");
    expect(
      screen.getByRole("heading", { name: "What I know about you" }),
    ).toBeVisible();
    expect(screen.getByText(portrait.text)).toBeVisible();
    expect(screen.getByText("Work and career")).toBeVisible();
    expect(
      screen.getByText(
        "Designs products at a small studio and is weighing a new role.",
      ),
    ).toBeVisible();
    expect(screen.getByText("Updated 14 Nov")).toBeVisible();
    expect(screen.getByText("Family")).toBeVisible();
    expect(
      screen.getByText(
        "Close to their sister Mei, though they fell out over money.",
      ),
    ).toBeVisible();
    expect(screen.getByText("Updated 12 Nov")).toBeVisible();
  });

  it("names the life areas Zeph knows nothing about yet in one line, with no card", async () => {
    renderWithQueries(<Memories copy={seedCopy()} />);

    expect(
      await screen.findByText(
        "Zeph doesn't know much yet about: Partner, Money.",
      ),
    ).toBeVisible();
    expect(
      screen.queryByRole("button", {
        name: "Delete what Zeph knows about: Partner",
      }),
    ).not.toBeInTheDocument();
  });

  it("has no line of unknown life areas when Zeph knows something in each", async () => {
    apiClient.listLifeMap.mockResolvedValue(lifeMap.slice(0, 2));
    renderWithQueries(<Memories copy={seedCopy()} />);

    await screen.findByRole("heading", { name: "Your life map" });

    expect(
      screen.queryByText("Zeph doesn't know much yet", { exact: false }),
    ).not.toBeInTheDocument();
  });

  it("deletes what Zeph knows about a life area and loads the Life Map again", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    const deleteWork = await screen.findByRole("button", {
      name: "Delete what Zeph knows about: Work and career",
    });
    apiClient.listLifeMap.mockResolvedValue([
      { ...lifeMap[0], known: null, updated_at: null },
      ...lifeMap.slice(1),
    ]);

    await user.click(deleteWork);

    expect(apiClient.deleteLifeMapArea).toHaveBeenCalledWith("work");
    expect(
      await screen.findByText(
        "Zeph doesn't know much yet about: Work and career, Partner, Money.",
      ),
    ).toBeVisible();
    expect(apiClient.listLifeMap).toHaveBeenCalledTimes(2);
    expect(
      screen.queryByText(
        "Designs products at a small studio and is weighing a new role.",
      ),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Family")).toBeVisible();
  });

  it("keeps a life area and explains when deleting it fails", async () => {
    apiClient.deleteLifeMapArea.mockRejectedValue(new Error("down"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("button", {
        name: "Delete what Zeph knows about: Family",
      }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn’t delete that. Please try again.",
    );
    expect(screen.getByText("Family")).toBeVisible();
  });

  it("explains when Zeph knows nothing in any life area yet", async () => {
    apiClient.listLifeMap.mockResolvedValue(
      lifeMap.map((area) => ({ ...area, known: null, updated_at: null })),
    );
    renderWithQueries(<Memories copy={seedCopy()} />);

    expect(
      await screen.findByText(
        "As you talk with Zeph, what it learns about each part of your life appears here a little while after the Conversation ends.",
      ),
    ).toBeVisible();
    expect(
      screen.queryByText("Zeph doesn't know much yet", { exact: false }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(portrait.text)).toBeVisible();
  });

  it("loads the Life Map again after a Memory Item is deleted", async () => {
    navigation.search = "tab=facts";
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("button", {
        name: "Delete memory: Goes by Maya",
      }),
    );

    await waitFor(() => expect(apiClient.listLifeMap).toHaveBeenCalledTimes(2));
  });

  it("loads the Life Map again after a Life Thread is deleted", async () => {
    navigation.search = "tab=threads";
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("button", {
        name: "Delete story: Falling-out with Mei",
      }),
    );

    await waitFor(() => expect(apiClient.listLifeMap).toHaveBeenCalledTimes(2));
  });

  it("shows Memory Items grouped by Memory Category with where they came from", async () => {
    navigation.search = "tab=facts";
    renderWithQueries(<Memories copy={seedCopy()} />);

    const lifeDetails = within(
      await screen.findByRole("region", { name: "Life details" }),
    );
    expect(
      lifeDetails.getByText("Started a new role in product design"),
    ).toBeVisible();
    expect(lifeDetails.getByText("From a conversation · 2 Oct")).toBeVisible();
    expect(lifeDetails.getByText("From onboarding · 30 Sept")).toBeVisible();
    expect(
      screen.getByRole("region", { name: "What helps" }),
    ).toBeInTheDocument();
  });

  it("deletes a single Memory Item", async () => {
    navigation.search = "tab=facts";
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("button", {
        name: "Delete memory: Walking helps when thoughts spiral",
      }),
    );

    expect(apiClient.deleteMemoryItem).toHaveBeenCalledWith("item-3");
    expect(
      screen.queryByText("Walking helps when thoughts spiral"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("region", { name: "What helps" }),
    ).not.toBeInTheDocument();
  });

  it("keeps a Memory Item and explains when deleting it fails", async () => {
    navigation.search = "tab=facts";
    apiClient.deleteMemoryItem.mockRejectedValue(new Error("down"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("button", {
        name: "Delete memory: Goes by Maya",
      }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn’t delete that. Please try again.",
    );
    expect(screen.getByText("Goes by Maya")).toBeVisible();
  });

  it("deletes all Memory Items only after confirming", async () => {
    navigation.search = "tab=facts";
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("button", { name: "Delete all memories" }),
    );
    const dialog = within(
      screen.getByRole("alertdialog", { name: "Delete all memories?" }),
    );
    expect(
      dialog.getByText(
        "Zeph will forget every memory it holds about you. Conversation Summaries and your account stay. This can’t be undone.",
      ),
    ).toBeVisible();
    await user.click(dialog.getByRole("button", { name: "Keep them" }));
    expect(apiClient.deleteAllMemoryItems).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: "Delete all memories" }),
    );
    await user.click(
      within(
        screen.getByRole("alertdialog", { name: "Delete all memories?" }),
      ).getByRole("button", { name: "Delete all memories" }),
    );

    expect(apiClient.deleteAllMemoryItems).toHaveBeenCalledOnce();
    expect(await screen.findByText("Nothing remembered yet")).toBeVisible();
    expect(
      screen.queryByRole("button", { name: "Delete all memories" }),
    ).not.toBeInTheDocument();
  });

  it("lists one Summary per day, by its day, with how the User seemed", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("tab", { name: "Conversation Summaries" }),
    );

    expect(
      screen.getByRole("tab", { name: "Conversation Summaries" }),
    ).toHaveAttribute("aria-selected", "true");
    const [newest, older] = screen.getAllByRole("listitem");
    expect(within(newest).getByText("11 Nov")).toBeVisible();
    expect(
      within(newest).getByText(
        "Talked through whether to accept the new role.",
      ),
    ).toBeVisible();
    expect(within(newest).getByText("Seemed")).toBeVisible();
    expect(
      within(newest).getByText("unsettled at first, then calmer"),
    ).toBeVisible();
    expect(within(newest).getByText("Zeph offered")).toBeVisible();
    expect(
      within(newest).getByText("Suggested a walk; they said it helped."),
    ).toBeVisible();
    expect(within(older).getByText("9 Nov")).toBeVisible();
    expect(within(older).queryByText("Zeph offered")).not.toBeInTheDocument();
  });

  it("deletes a Day Summary", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(
      await screen.findByRole("tab", { name: "Conversation Summaries" }),
    );

    await user.click(
      screen.getByRole("button", { name: "Delete summary from 9 Nov" }),
    );

    expect(apiClient.deleteDaySummary).toHaveBeenCalledWith("summary-2");
    expect(
      screen.queryByText("A short Conversation after a morning swim."),
    ).not.toBeInTheDocument();
  });

  it("explains when there are no Day Summaries yet", async () => {
    apiClient.listDaySummaries.mockResolvedValue([]);
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("tab", { name: "Conversation Summaries" }),
    );

    expect(screen.getByText("No Conversation Summaries yet")).toBeVisible();
  });

  it("shows what Zeph knows about the User and when it was updated", async () => {
    renderWithQueries(<Memories copy={seedCopy()} />);

    await screen.findByRole("heading", { name: "Your life map" });

    expect(
      screen.getByRole("heading", { name: "What I know about you" }),
    ).toBeVisible();
    expect(screen.getByText(portrait.text)).toBeVisible();
    expect(screen.getByText("Written 13 Nov")).toBeVisible();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  it("deletes what Zeph knows about the User", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await screen.findByRole("heading", { name: "Your life map" });

    await user.click(
      screen.getByRole("button", { name: "Delete what Zeph knows about you" }),
    );

    expect(apiClient.deleteUserPortrait).toHaveBeenCalled();
    expect(screen.queryByText(portrait.text)).not.toBeInTheDocument();
    expect(screen.getByText("Nothing here yet")).toBeVisible();
  });

  it("keeps the Portrait and explains when deleting it fails", async () => {
    apiClient.deleteUserPortrait.mockRejectedValue(new Error("down"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await screen.findByRole("heading", { name: "Your life map" });

    await user.click(
      screen.getByRole("button", { name: "Delete what Zeph knows about you" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn’t delete that. Please try again.",
    );
    expect(screen.getByText(portrait.text)).toBeVisible();
  });

  it("explains when there is no Portrait yet", async () => {
    apiClient.getUserPortrait.mockResolvedValue(null);
    renderWithQueries(<Memories copy={seedCopy()} />);

    await screen.findByRole("heading", { name: "Your life map" });

    expect(screen.getByText("Nothing here yet")).toBeVisible();
  });

  it("shows and deletes the Portrait", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await screen.findByRole("heading", { name: "Your life map" });

    await user.click(
      screen.getByRole("button", { name: "Delete what Zeph knows about you" }),
    );

    expect(apiClient.deleteUserPortrait).toHaveBeenCalled();
  });

  it("shows each Life Thread's story, whether it is open, and when it was updated", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("tab", { name: "What's going on" }),
    );

    expect(
      screen.getByRole("heading", { name: "What's going on in your life" }),
    ).toBeVisible();
    const [open, closed] = screen.getAllByRole("listitem");
    expect(within(open).getByText("Falling-out with Mei")).toBeVisible();
    expect(
      within(open).getByText(
        "Fell out with their sister Mei in February over money.",
      ),
    ).toBeVisible();
    expect(within(open).getByText("Open")).toBeVisible();
    expect(within(open).getByText("Updated 12 Nov")).toBeVisible();
    expect(within(closed).getByText("Moving flat")).toBeVisible();
    expect(within(closed).getByText("Closed")).toBeVisible();
    expect(within(closed).getByText("Updated 3 Oct")).toBeVisible();
  });

  it("deletes a Life Thread", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(
      await screen.findByRole("tab", { name: "What's going on" }),
    );

    await user.click(
      screen.getByRole("button", {
        name: "Delete story: Falling-out with Mei",
      }),
    );

    expect(apiClient.deleteLifeThread).toHaveBeenCalledWith("thread-1");
    expect(screen.queryByText("Falling-out with Mei")).not.toBeInTheDocument();
    expect(screen.getByText("Moving flat")).toBeVisible();
  });

  it("keeps a Life Thread and explains when deleting it fails", async () => {
    apiClient.deleteLifeThread.mockRejectedValue(new Error("down"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(
      await screen.findByRole("tab", { name: "What's going on" }),
    );

    await user.click(
      screen.getByRole("button", { name: "Delete story: Moving flat" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn’t delete that. Please try again.",
    );
    expect(screen.getByText("Moving flat")).toBeVisible();
  });

  it("explains when there are no Life Threads yet", async () => {
    apiClient.listLifeThreads.mockResolvedValue([]);
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(
      await screen.findByRole("tab", { name: "What's going on" }),
    );

    expect(screen.getByText("Nothing here yet")).toBeVisible();
  });

  it("shows and deletes Life Threads", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(
      await screen.findByRole("tab", { name: "What's going on" }),
    );

    await user.click(
      screen.getByRole("button", { name: "Delete story: Moving flat" }),
    );

    expect(apiClient.deleteLifeThread).toHaveBeenCalledWith("thread-2");
  });

  it("shows each Pattern's name, description, situation and response, and status", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(await screen.findByRole("tab", { name: "Patterns" }));

    expect(screen.getByRole("heading", { name: "Patterns" })).toBeVisible();
    const [established, emerging, faded] = screen.getAllByRole("listitem");
    expect(
      within(established).getByText("Going quiet when criticised"),
    ).toBeVisible();
    expect(
      within(established).getByText(
        "Pulls back and stops replying when their work is criticised.",
      ),
    ).toBeVisible();
    expect(
      within(established).getByText(
        "Someone criticises their work → Goes quiet and withdraws",
      ),
    ).toBeVisible();
    expect(within(established).getByText("Established")).toBeVisible();
    expect(within(emerging).getByText("Saying yes too fast")).toBeVisible();
    expect(within(emerging).getByText("Emerging")).toBeVisible();
    expect(within(faded).getByText("Late-night planning")).toBeVisible();
    expect(within(faded).getByText("Faded")).toBeVisible();
  });

  it("deletes a Pattern", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(await screen.findByRole("tab", { name: "Patterns" }));

    await user.click(
      screen.getByRole("button", {
        name: "Delete pattern: Going quiet when criticised",
      }),
    );

    expect(apiClient.deletePattern).toHaveBeenCalledWith("pattern-1");
    expect(
      screen.queryByText("Going quiet when criticised"),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Saying yes too fast")).toBeVisible();
  });

  it("keeps a Pattern and explains when deleting it fails", async () => {
    apiClient.deletePattern.mockRejectedValue(new Error("down"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(await screen.findByRole("tab", { name: "Patterns" }));

    await user.click(
      screen.getByRole("button", {
        name: "Delete pattern: Saying yes too fast",
      }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn’t delete that. Please try again.",
    );
    expect(screen.getByText("Saying yes too fast")).toBeVisible();
  });

  it("explains when there are no Patterns yet", async () => {
    apiClient.listPatterns.mockResolvedValue([]);
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(await screen.findByRole("tab", { name: "Patterns" }));

    expect(screen.getByText("No patterns yet")).toBeVisible();
  });

  it("shows and deletes Patterns", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(await screen.findByRole("tab", { name: "Patterns" }));

    await user.click(
      screen.getByRole("button", {
        name: "Delete pattern: Late-night planning",
      }),
    );

    expect(apiClient.deletePattern).toHaveBeenCalledWith("pattern-3");
  });

  it("shows each Shared Photo with its photo, description, note and date", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(await screen.findByRole("tab", { name: "Photos" }));

    const cat = within(screen.getAllByRole("listitem")[0]);
    expect(
      await cat.findByAltText("A ginger cat asleep on a sunny windowsill."),
    ).toHaveAttribute("src", "blob:photo");
    expect(
      cat.getByText("A ginger cat asleep on a sunny windowsill."),
    ).toBeVisible();
    expect(
      cat.getByText("Miso is their cat, who keeps them company at home."),
    ).toBeVisible();
    expect(cat.getByText("Sent 10 Nov")).toBeVisible();
    expect(apiClient.getSharedPhotoImage).toHaveBeenCalledWith("photo-1");
    expect(apiClient.getSharedPhotoImage).toHaveBeenCalledWith("photo-2");
  });

  it("says so when a Shared Photo's image can't be loaded", async () => {
    apiClient.getSharedPhotoImage.mockRejectedValue(new Error("gone"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(await screen.findByRole("tab", { name: "Photos" }));

    expect(
      await screen.findAllByText("This photo can’t be shown right now"),
    ).toHaveLength(2);
    expect(
      screen.getByRole("img", { name: "Photo from 10 Nov" }),
    ).toHaveTextContent("This photo can’t be shown right now");
    expect(
      screen.getByText("A ginger cat asleep on a sunny windowsill."),
    ).toBeVisible();
  });

  it("deletes a Shared Photo", async () => {
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(await screen.findByRole("tab", { name: "Photos" }));

    await user.click(
      screen.getByRole("button", { name: "Delete photo from 2 Nov" }),
    );

    expect(apiClient.deleteSharedPhoto).toHaveBeenCalledWith("photo-2");
    expect(
      screen.queryByText("A hand-thrown blue mug on a kitchen counter."),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText("A ginger cat asleep on a sunny windowsill."),
    ).toBeVisible();
  });

  it("keeps a Shared Photo and explains when deleting it fails", async () => {
    apiClient.deleteSharedPhoto.mockRejectedValue(new Error("down"));
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);
    await user.click(await screen.findByRole("tab", { name: "Photos" }));

    await user.click(
      screen.getByRole("button", { name: "Delete photo from 2 Nov" }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "We couldn’t delete that. Please try again.",
    );
    expect(
      screen.getByText("A hand-thrown blue mug on a kitchen counter."),
    ).toBeVisible();
  });

  it("explains when there are no Shared Photos yet", async () => {
    apiClient.listSharedPhotos.mockResolvedValue([]);
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    await user.click(await screen.findByRole("tab", { name: "Photos" }));

    expect(screen.getByText("No photos kept yet")).toBeVisible();
  });

  it("explains when nothing has been remembered yet", async () => {
    navigation.search = "tab=facts";
    apiClient.listMemoryGroups.mockResolvedValue([]);
    renderWithQueries(<Memories copy={seedCopy()} />);

    expect(await screen.findByText("Nothing remembered yet")).toBeVisible();
    expect(screen.getByRole("link", { name: "Talk to Zeph" })).toBeVisible();
  });

  it("offers Try again when memories cannot be loaded", async () => {
    apiClient.listMemoryGroups
      .mockRejectedValueOnce(new Error("down"))
      .mockResolvedValue(groups);
    const user = userEvent.setup();
    renderWithQueries(<Memories copy={seedCopy()} />);

    expect(
      await screen.findByText("Couldn’t load your memories"),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText(portrait.text)).toBeVisible();
  });

  describe("reads every word from Copy", () => {
    const tabSlots = [
      "life_map",
      "patterns",
      "threads",
      "facts",
      "summaries",
      "photos",
    ];

    /**
     * Says what words on the page did not come from Copy, leaving out the
     * days shown on their own, like "12 Nov", which are values, not words.
     *
     * @param container - The rendered page.
     * @returns Each piece of text not from Copy or a day.
     */
    function wordsNotFromCopyOrDays(container: HTMLElement): string[] {
      const words = container.cloneNode(true) as HTMLElement;
      words.querySelectorAll("span").forEach((span) => {
        if (/^\d{1,2} [A-Z][a-z]{2,3}$/.test(span.textContent ?? "")) {
          span.remove();
        }
      });
      return wordsNotFromCopy(words);
    }

    function markData() {
      apiClient.listMemoryGroups.mockResolvedValue(
        groups.map((group) => ({
          category: "⟦data⟧",
          items: group.items.map((item) => ({ ...item, content: "⟦data⟧" })),
        })),
      );
      apiClient.getUserPortrait.mockResolvedValue({
        ...portrait,
        text: "⟦data⟧",
      });
      apiClient.listLifeThreads.mockResolvedValue(
        lifeThreads.map((thread) => ({
          ...thread,
          title: "⟦data⟧",
          story: "⟦data⟧",
        })),
      );
      apiClient.listPatterns.mockResolvedValue(
        patterns.map((pattern) => ({
          ...pattern,
          name: "⟦data⟧",
          description: "⟦data⟧",
          situation: "⟦data⟧",
          response: "⟦data⟧",
        })),
      );
      apiClient.listLifeMap.mockResolvedValue(
        lifeMap.map((area) => ({
          ...area,
          name: "⟦data⟧",
          known: area.known === null ? null : "⟦data⟧",
        })),
      );
      apiClient.listDaySummaries.mockResolvedValue(
        summaries.map((summary) => ({
          ...summary,
          summary: "⟦data⟧",
          mood: "⟦data⟧",
          offered: "⟦data⟧",
        })),
      );
      apiClient.listSharedPhotos.mockResolvedValue(
        sharedPhotos.map((photo) => ({
          ...photo,
          description: "⟦data⟧",
          note: "⟦data⟧",
        })),
      );
    }

    async function expectOnlyCopyOnEveryTab(container: HTMLElement) {
      const user = userEvent.setup();
      await screen.findByRole("tabpanel");
      for (const tab of tabSlots) {
        await user.click(
          screen.getByRole("tab", { name: `⟦memories.tabs.${tab}⟧` }),
        );
        expect(wordsNotFromCopyOrDays(container)).toEqual([]);
      }
    }

    it("shows only Copy text on every tab with things remembered", async () => {
      markData();

      const { container } = renderWithQueries(<Memories copy={markedCopy()} />);

      await expectOnlyCopyOnEveryTab(container);
    });

    it("shows only Copy text in a photo's box when it can't be shown", async () => {
      const user = userEvent.setup();
      markData();
      apiClient.getSharedPhotoImage.mockRejectedValue(new Error("down"));
      const { container } = renderWithQueries(<Memories copy={markedCopy()} />);

      await user.click(
        await screen.findByRole("tab", { name: "⟦memories.tabs.photos⟧" }),
      );

      expect(
        (await screen.findAllByText("⟦memories.photos.photo_failed⟧")).length,
      ).toBe(2);
      expect(wordsNotFromCopyOrDays(container)).toEqual([]);
    });

    it("shows only Copy text on every tab with nothing remembered", async () => {
      apiClient.listMemoryGroups.mockResolvedValue([]);
      apiClient.getUserPortrait.mockResolvedValue(null);
      apiClient.listLifeThreads.mockResolvedValue([]);
      apiClient.listPatterns.mockResolvedValue([]);
      apiClient.listLifeMap.mockResolvedValue(
        lifeMap.map((area) => ({ ...area, known: null, updated_at: null })),
      );
      apiClient.listDaySummaries.mockResolvedValue([]);
      apiClient.listSharedPhotos.mockResolvedValue([]);

      const { container } = renderWithQueries(<Memories copy={markedCopy()} />);

      await expectOnlyCopyOnEveryTab(container);
    });

    it("shows only Copy text while loading", () => {
      apiClient.listMemoryGroups.mockReturnValue(new Promise(() => {}));

      const { container } = renderWithQueries(<Memories copy={markedCopy()} />);

      expect(
        screen.getByRole("status", { name: "⟦memories.loading⟧" }),
      ).toBeInTheDocument();
      expect(wordsNotFromCopy(container)).toEqual([]);
    });

    it("shows only Copy text when the memories couldn't load", async () => {
      apiClient.listMemoryGroups.mockRejectedValue(new Error("down"));

      const { container } = renderWithQueries(<Memories copy={markedCopy()} />);

      expect(await screen.findByRole("alert")).toHaveTextContent(
        "⟦memories.load_failed.title⟧",
      );
      expect(
        screen.getByRole("button", { name: "⟦memories.load_failed.retry⟧" }),
      ).toBeVisible();
      expect(wordsNotFromCopy(container)).toEqual([]);
    });

    it("shows only Copy text when a change or a delete fails, and in the delete all dialog", async () => {
      const user = userEvent.setup();
      navigation.search = "tab=facts";
      markData();
      apiClient.deleteMemoryItem.mockRejectedValue(new Error("down"));

      const { container } = renderWithQueries(<Memories copy={markedCopy()} />);
      await user.click(
        (
          await screen.findAllByRole("button", {
            name: "⟦memories.items.delete⟧",
          })
        )[0],
      );
      await screen.findByText("⟦memories.delete_failed⟧");
      await user.click(
        screen.getByRole("button", {
          name: "⟦memories.items.delete_all.button⟧",
        }),
      );

      const dialog = within(screen.getByRole("alertdialog"));
      expect(
        dialog.getByText("⟦memories.items.delete_all.confirm_body_many⟧"),
      ).toBeVisible();
      expect(wordsNotFromCopy(container)).toEqual([]);
    });

    it("words the delete all dialog for one memory with one Memory Item", async () => {
      navigation.search = "tab=facts";
      const user = userEvent.setup();
      apiClient.listMemoryGroups.mockResolvedValue([
        { category: "Life details", items: [groups[0].items[0]] },
      ]);
      renderWithQueries(<Memories copy={markedCopy()} />);

      await user.click(
        await screen.findByRole("button", {
          name: "⟦memories.items.delete_all.button⟧",
        }),
      );

      expect(
        within(screen.getByRole("alertdialog")).getByText(
          "⟦memories.items.delete_all.confirm_body_one⟧",
        ),
      ).toBeVisible();
    });

    it("words the delete all dialog for several memories with more than one", async () => {
      navigation.search = "tab=facts";
      const user = userEvent.setup();
      renderWithQueries(<Memories copy={markedCopy()} />);

      await user.click(
        await screen.findByRole("button", {
          name: "⟦memories.items.delete_all.button⟧",
        }),
      );

      expect(
        within(screen.getByRole("alertdialog")).getByText(
          "⟦memories.items.delete_all.confirm_body_many⟧",
        ),
      ).toBeVisible();
    });
  });
});
