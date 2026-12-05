import { describe, expect, it } from "vitest";

import {
  memoriesTabFromQuery,
  memoriesTabs,
  searchWithMemoriesTab,
} from "@/lib/memories";

describe("memoriesTabs", () => {
  it("lists the Life map first and has no What helps you or About you tab", () => {
    expect(memoriesTabs).toEqual([
      "life_map",
      "patterns",
      "threads",
      "facts",
      "summaries",
      "photos",
    ]);
  });
});

describe("memoriesTabFromQuery", () => {
  it.each([
    ["patterns", "patterns"],
    ["threads", "threads"],
    ["facts", "facts"],
    ["summaries", "summaries"],
    ["photos", "photos"],
  ])("picks the %s tab", (value, tab) => {
    expect(memoriesTabFromQuery(value)).toBe(tab);
  });

  it.each([null, "", "nonsense", "life_map", "about", "helps", "memories"])(
    "falls back to the Life map tab for %j",
    (value) => {
      expect(memoriesTabFromQuery(value)).toBe("life_map");
    },
  );
});

describe("searchWithMemoriesTab", () => {
  it("sets the tab", () => {
    expect(searchWithMemoriesTab("", "photos")).toBe("?tab=photos");
  });

  it("replaces the tab and keeps other values", () => {
    expect(searchWithMemoriesTab("?design=menu-open&tab=about", "facts")).toBe(
      "?design=menu-open&tab=facts",
    );
  });

  it("drops the tab for the Life map tab", () => {
    expect(searchWithMemoriesTab("?tab=facts", "life_map")).toBe("");
    expect(
      searchWithMemoriesTab("?tab=facts&design=menu-open", "life_map"),
    ).toBe("?design=menu-open");
  });
});
