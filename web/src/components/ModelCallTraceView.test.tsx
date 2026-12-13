import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ModelCallTraceView } from "@/components/ModelCallTraceView";
import {
  ApiError,
  type ApiClient,
  type ModelCallTraceDetails,
} from "@/lib/api-client";
import { renderWithQueries } from "@/test/render-with-queries";

const apiClient = {
  getModelCallTrace: vi.fn<ApiClient["getModelCallTrace"]>(),
};

vi.mock("@/lib/use-api-client", () => ({
  useApiClient: () => apiClient,
}));

const plainUsersTrace: ModelCallTraceDetails = {
  trace_id: "t1",
  kind: "message",
  user_id: "u1",
  user_name: "Maya Lin",
  user_email: "maya@example.com",
  started_at: "2026-11-14T10:30:00Z",
  steps: ["safeguard", "understanding", "casual_planner", "reply"],
  tokens_in: 1200,
  tokens_out: 80,
  duration_ms: 2400,
  error_count: 1,
  has_content: false,
  calls: [
    {
      id: "c1",
      step: "safeguard",
      model: "deepseek-flash",
      thinking: false,
      started_at: "2026-11-14T10:30:00Z",
      duration_ms: 400,
      tokens_in: 300,
      tokens_out: 2,
      error: null,
      tools_called: [],
      content: null,
      understanding_shape: null,
      check_in_shape: null,
      curiosity_keeping_shape: null,
      stage_plan_shape: null,
      casual_plan_shape: null,
    },
    {
      id: "c4",
      step: "understanding",
      model: "deepseek-flash",
      thinking: true,
      started_at: "2026-11-14T10:30:00Z",
      duration_ms: 600,
      tokens_in: 800,
      tokens_out: 60,
      error: null,
      tools_called: [],
      content: null,
      understanding_shape: {
        intensity: "high",
        cause_known: false,
        distress: "overwhelmed",
        past_look_ups: 2,
      },
      check_in_shape: null,
      curiosity_keeping_shape: null,
      stage_plan_shape: null,
      casual_plan_shape: null,
    },
    {
      id: "c6",
      step: "casual_planner",
      model: "deepseek-flash",
      thinking: true,
      started_at: "2026-11-14T10:30:00Z",
      duration_ms: 900,
      tokens_in: 1600,
      tokens_out: 120,
      error: null,
      tools_called: [],
      content: null,
      understanding_shape: null,
      check_in_shape: null,
      curiosity_keeping_shape: null,
      stage_plan_shape: null,
      casual_plan_shape: {
        need: "Be heard",
        lead_move: "Calm",
        support_move: null,
        next_move: null,
        threads_reminded: 3,
        threads_led_with: 1,
        threads_woven_in: 1,
        threads_left_alone: 1,
        threads_held_back: 1,
        read_formed: true,
        read_said: false,
        check_in_kinds_offered: 4,
        check_in_kind: "A follow-up",
        learning_aim: {
          source: "curiosity",
          status: "learning",
          changed: false,
          brushed_off: false,
          learned: 1,
          missing: 2,
        },
      },
    },
    {
      id: "c5",
      step: "check_in",
      model: "deepseek-flash",
      thinking: true,
      started_at: "2026-11-14T10:30:01Z",
      duration_ms: 500,
      tokens_in: 700,
      tokens_out: 30,
      error: null,
      tools_called: [],
      content: null,
      understanding_shape: null,
      check_in_shape: { kind: "A follow-up", brought_up: true },
      curiosity_keeping_shape: null,
      stage_plan_shape: null,
      casual_plan_shape: null,
    },
    {
      id: "c2",
      step: "reply",
      model: "deepseek-flash",
      thinking: false,
      started_at: "2026-11-14T10:30:01Z",
      duration_ms: 2000,
      tokens_in: 900,
      tokens_out: 78,
      error: "TimeoutError",
      tools_called: ["web_search"],
      content: null,
      understanding_shape: null,
      check_in_shape: null,
      curiosity_keeping_shape: null,
      stage_plan_shape: null,
      casual_plan_shape: null,
    },
  ],
};

const adminsTrace: ModelCallTraceDetails = {
  ...plainUsersTrace,
  user_name: "Owner",
  error_count: 0,
  has_content: true,
  calls: [
    {
      id: "c3",
      step: "reply",
      model: "deepseek-flash",
      thinking: true,
      started_at: "2026-11-14T10:30:01Z",
      duration_ms: 2000,
      tokens_in: 900,
      tokens_out: 78,
      error: null,
      tools_called: ["web_search"],
      content: {
        instructions: "You are Zeph.",
        history: [{ role: "user", text: "tell me about lighthouses" }],
        tools_offered: [
          {
            name: "web_search",
            description: "Search the web.",
            parameters: {},
          },
        ],
        tool_calls: [
          {
            name: "web_search",
            arguments: { query: "lighthouses" },
            result: "Lighthouses guide ships.",
          },
        ],
        response: "They guide ships home.",
        reasoning: "They want facts.",
      },
      understanding_shape: null,
      check_in_shape: null,
      curiosity_keeping_shape: null,
      stage_plan_shape: null,
      casual_plan_shape: null,
    },
  ],
};

describe("ModelCallTraceView", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("shows each call's step, model, tokens, time, tools and error, with no content for a plain User", async () => {
    apiClient.getModelCallTrace.mockResolvedValue(plainUsersTrace);

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    const reply = await screen.findByRole("article", { name: "Reply" });
    expect(apiClient.getModelCallTrace).toHaveBeenCalledWith("t1");
    expect(within(reply).getByText("deepseek-flash")).toBeInTheDocument();
    expect(within(reply).getByText("Thinking")).toBeInTheDocument();
    expect(within(reply).getByText("Off")).toBeInTheDocument();
    const understanding = screen.getByRole("article", {
      name: "Understanding",
    });
    expect(within(understanding).getByText("On")).toBeInTheDocument();
    expect(within(reply).getByText("900 in / 78 out")).toBeInTheDocument();
    expect(within(reply).getByText("2.0 s")).toBeInTheDocument();
    expect(within(reply).getByText("web_search")).toBeInTheDocument();
    expect(within(reply).getByText("TimeoutError")).toBeInTheDocument();
    expect(screen.getAllByText("No content kept for this User")).toHaveLength(
      5,
    );
    const safeguard = screen.getByRole("article", { name: "Safeguard" });
    expect(within(safeguard).getByText("None")).toBeInTheDocument();
    expect(screen.queryByText("Instructions")).not.toBeInTheDocument();
  });

  it("shows the Understanding and the Casual Plan as separate steps, each with its own facts", async () => {
    apiClient.getModelCallTrace.mockResolvedValue(plainUsersTrace);

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    const understanding = await screen.findByRole("article", {
      name: "Understanding",
    });
    const casualPlan = screen.getByRole("article", { name: "Casual Planner" });
    const factValue = (card: HTMLElement, label: string) =>
      within(card).getByText(label).nextElementSibling?.textContent;
    expect(factValue(understanding, "Mood intensity")).toBe("Strong");
    expect(factValue(understanding, "Cause known")).toBe("No");
    expect(factValue(understanding, "Distress")).toBe("Overwhelmed");
    expect(factValue(understanding, "Past look-ups")).toBe("2");
    expect(
      within(understanding).queryByText("Need picked"),
    ).not.toBeInTheDocument();
    expect(factValue(casualPlan, "Need picked")).toBe("Be heard");
    expect(factValue(casualPlan, "Lead Move")).toBe("Calm");
    expect(factValue(casualPlan, "Supporting Move")).toBe("None");
    expect(factValue(casualPlan, "Life Threads reminded")).toBe("3");
    expect(factValue(casualPlan, "Threads brought up")).toBe(
      "2 (1 lead, 1 weave)",
    );
    expect(factValue(casualPlan, "Threads left alone")).toBe("1");
    expect(factValue(casualPlan, "Threads held back")).toBe("1");
    expect(factValue(casualPlan, "Read formed")).toBe("Yes");
    expect(factValue(casualPlan, "Read said")).toBe("No");
    expect(factValue(casualPlan, "Check-in Kinds offered")).toBe("4");
    expect(factValue(casualPlan, "Check-in Kind chosen")).toBe("A follow-up");
    expect(factValue(casualPlan, "Learning aim")).toBe(
      "From curiosity · learning · 1 learned, 2 missing",
    );
    expect(
      within(casualPlan).queryByText("Mood intensity"),
    ).not.toBeInTheDocument();
    const reply = screen.getByRole("article", { name: "Reply" });
    expect(within(reply).queryByText("Need picked")).not.toBeInTheDocument();
  });

  it("shows whether the reply brought up its Woven-in Check-in", async () => {
    apiClient.getModelCallTrace.mockResolvedValue(plainUsersTrace);

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    const checkIn = await screen.findByRole("article", { name: "Check-in" });
    const factValue = (label: string) =>
      within(checkIn).getByText(label).nextElementSibling?.textContent;
    expect(factValue("Check-in Kind")).toBe("A follow-up");
    expect(factValue("Brought up")).toBe("Yes");
    const reply = screen.getByRole("article", { name: "Reply" });
    expect(within(reply).queryByText("Brought up")).not.toBeInTheDocument();
  });

  it("shows a Conversation end's counts of Curiosities from aims and brush-offs", async () => {
    const [firstCall] = plainUsersTrace.calls;
    apiClient.getModelCallTrace.mockResolvedValue({
      ...plainUsersTrace,
      kind: "conversation_end",
      calls: [
        {
          ...firstCall,
          id: "c10",
          step: "curiosities",
          understanding_shape: null,
          casual_plan_shape: null,
          check_in_shape: null,
          curiosity_keeping_shape: {
            written_from_aims: 1,
            skipped_as_brushed_off: 1,
          },
        },
      ],
    });

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    const keeping = await screen.findByRole("article", { name: "Curiosities" });
    const factValue = (label: string) =>
      within(keeping).getByText(label).nextElementSibling?.textContent;
    expect(factValue("Curiosities from aims")).toBe("1");
    expect(factValue("Aims skipped as brushed off")).toBe("1");
  });

  it("shows whether a Stage Plan asked a question and its planner was asked again", async () => {
    const [firstCall] = plainUsersTrace.calls;
    apiClient.getModelCallTrace.mockResolvedValue({
      ...plainUsersTrace,
      calls: [
        {
          ...firstCall,
          id: "c11",
          step: "understand_stage_planner",
          understanding_shape: null,
          casual_plan_shape: null,
          stage_plan_shape: {
            asked_a_question: true,
            asked_again: true,
            told_to_ask_nothing: true,
            knowledge_rule: null,
          },
        },
      ],
    });

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    const planner = await screen.findByRole("article", {
      name: "Understand Stage Planner",
    });
    const factValue = (label: string) =>
      within(planner).getByText(label).nextElementSibling?.textContent;
    expect(factValue("Asked a question")).toBe("Yes");
    expect(factValue("Asked again")).toBe("Yes");
    expect(factValue("Told to ask nothing")).toBe("Yes");
  });

  it("shows full content for an Admin's own chat, tool calls included", async () => {
    apiClient.getModelCallTrace.mockResolvedValue(adminsTrace);

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    const reply = await screen.findByRole("article", { name: "Reply" });
    expect(within(reply).getByText("You are Zeph.")).toBeInTheDocument();
    expect(
      within(reply).getByText("tell me about lighthouses"),
    ).toBeInTheDocument();
    expect(
      within(reply).getByText(/"query": "lighthouses"/),
    ).toBeInTheDocument();
    expect(
      within(reply).getByText("Lighthouses guide ships."),
    ).toBeInTheDocument();
    expect(
      within(reply).getByText("They guide ships home."),
    ).toBeInTheDocument();
    expect(within(reply).getByText("They want facts.")).toBeInTheDocument();
  });

  it("says when the trace started with its year and a 12-hour time", async () => {
    apiClient.getModelCallTrace.mockResolvedValue(plainUsersTrace);

    renderWithQueries(<ModelCallTraceView traceId="t1" />);

    expect(
      await screen.findByText(/^Started 14 Nov 2026, \d{1,2}:30 (AM|PM)\.$/),
    ).toBeVisible();
  });

  it("labels the trace Sample data only in design-fixture mode", async () => {
    apiClient.getModelCallTrace.mockResolvedValue(plainUsersTrace);

    const { unmount } = renderWithQueries(
      <ModelCallTraceView traceId="t1" designFixtures />,
    );
    expect(await screen.findByText("Sample data")).toBeVisible();
    unmount();

    renderWithQueries(
      <ModelCallTraceView traceId="t1" designFixtures={false} />,
    );
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByText("Sample data")).not.toBeInTheDocument();
  });

  it("says when the trace no longer exists", async () => {
    apiClient.getModelCallTrace.mockRejectedValue(
      new ApiError(404, "/api/admin/model-calls/gone"),
    );

    renderWithQueries(<ModelCallTraceView traceId="gone" />);

    expect(await screen.findByText("This trace is gone")).toBeInTheDocument();
  });
});
