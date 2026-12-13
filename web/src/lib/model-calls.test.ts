import { describe, expect, it } from "vitest";

import type { CasualPlanShape } from "@/lib/api-client";
import {
  curiosityKeepingShapeFacts,
  describeSteps,
  formatDuration,
  formatTokens,
  modelStepLabel,
  traceKindLabel,
  casualPlanShapeFacts,
  stagePlanShapeFacts,
  understandingShapeFacts,
} from "@/lib/model-calls";

describe("model call labels", () => {
  it("names steps and trace kinds in plain words", () => {
    expect(modelStepLabel("understanding")).toBe("Understanding");
    expect(modelStepLabel("conversation_director")).toBe(
      "Conversation Director",
    );
    expect(modelStepLabel("gap_match")).toBe("Gap Match");
    expect(modelStepLabel("understand_stage_planner")).toBe(
      "Understand Stage Planner",
    );
    expect(modelStepLabel("reflect_stage_planner")).toBe(
      "Reflect Stage Planner",
    );
    expect(modelStepLabel("act_stage_planner")).toBe("Act Stage Planner");
    expect(modelStepLabel("step_check")).toBe("Step Check");
    expect(modelStepLabel("life_threads")).toBe("Life Threads");
    expect(modelStepLabel("observations")).toBe("Observations");
    expect(modelStepLabel("patterns")).toBe("Patterns");
    expect(modelStepLabel("formulations")).toBe("Formulations");
    expect(modelStepLabel("move_outcomes")).toBe("Move Outcomes");
    expect(modelStepLabel("curiosity_asked_check")).toBe(
      "Curiosity asked check",
    );
    expect(modelStepLabel("settings_claim_check")).toBe("Settings claim check");
    expect(traceKindLabel("conversation_end")).toBe("Conversation end");
    expect(modelStepLabel("portrait")).toBe("User Portrait");
    expect(traceKindLabel("portrait_rewrite")).toBe("Portrait rewrite");
    expect(modelStepLabel("journey_follow_up")).toBe("Journey Follow-up");
    expect(traceKindLabel("journey_follow_up")).toBe("Journey Follow-up");
  });

  it("writes short times in milliseconds and longer ones in seconds", () => {
    expect(formatDuration(850)).toBe("850 ms");
    expect(formatDuration(2400)).toBe("2.4 s");
  });

  it("writes tokens in and out with thousands separators", () => {
    expect(formatTokens(1200, 80)).toBe("1,200 in / 80 out");
  });

  it("lists each step once, with how many times a retried one ran", () => {
    expect(describeSteps(["safeguard", "safeguard", "reply"])).toBe(
      "Safeguard ×2 → Reply",
    );
  });

  it("writes an Understanding's intensity, cause, distress and look-ups", () => {
    const facts = understandingShapeFacts({
      intensity: "high",
      cause_known: true,
      distress: "hurting",
      past_look_ups: 1,
    });
    expect(facts).toEqual([
      { label: "Mood intensity", value: "Strong" },
      { label: "Cause known", value: "Yes" },
      { label: "Distress", value: "Hurting" },
      { label: "Past look-ups", value: "1" },
    ]);
  });

  it("writes how many Curiosities a Casual Planner was offered and whether it asked one", () => {
    const facts = casualPlanShapeFacts({
      need: "Think it through",
      lead_move: null,
      support_move: null,
      next_move: null,
      threads_reminded: 0,
      threads_led_with: 0,
      threads_woven_in: 0,
      threads_left_alone: 0,
      threads_held_back: 0,
      read_formed: false,
      read_said: false,
      check_in_kinds_offered: 0,
      check_in_kind: null,
      curiosities_offered: 2,
      curiosity_asked: true,
    });
    expect(facts.slice(-2)).toEqual([
      { label: "Curiosities offered", value: "2" },
      { label: "Curiosity asked", value: "Yes" },
    ]);
  });

  it("writes whether a Casual Plan took an Opening, or why not", () => {
    const shape: CasualPlanShape = {
      need: "Just chatting",
      lead_move: null,
      support_move: null,
      next_move: null,
      threads_reminded: 0,
      threads_led_with: 0,
      threads_woven_in: 0,
      threads_left_alone: 0,
      threads_held_back: 0,
      read_formed: false,
      read_said: false,
      check_in_kinds_offered: 0,
      check_in_kind: null,
    };
    const opening = (call: CasualPlanShape["opening"]) =>
      casualPlanShapeFacts({ ...shape, opening: call }).find(
        (fact) => fact.label === "Opening",
      )?.value;

    expect(opening("taken")).toBe("Taken");
    expect(opening("mid_story")).toBe("No Opening: mid-story");
    expect(opening("asked_to_stop")).toBe("Held back: asked to stop");
    expect(opening("held_back_without_valid_reason")).toBe(
      "Held back without a valid reason",
    );
    expect(opening(null)).toBeUndefined();
    expect(opening(undefined)).toBeUndefined();
  });

  it("writes the Learning aim's source, status, change and counts", () => {
    const shape: CasualPlanShape = {
      need: "Ask more",
      lead_move: null,
      support_move: null,
      next_move: null,
      threads_reminded: 0,
      threads_led_with: 0,
      threads_woven_in: 0,
      threads_left_alone: 0,
      threads_held_back: 0,
      read_formed: false,
      read_said: false,
      check_in_kinds_offered: 0,
      check_in_kind: null,
    };
    const aim = (learningAim: CasualPlanShape["learning_aim"]) =>
      casualPlanShapeFacts({ ...shape, learning_aim: learningAim }).find(
        (fact) => fact.label === "Learning aim",
      )?.value;
    const learning = {
      source: "curiosity" as const,
      status: "learning" as const,
      changed: false,
      brushed_off: false,
      learned: 1,
      missing: 2,
    };

    expect(aim(learning)).toBe(
      "From curiosity · learning · 1 learned, 2 missing",
    );
    expect(
      aim({
        ...learning,
        source: "conversation",
        status: "set_aside",
        changed: true,
        brushed_off: true,
        learned: 0,
        missing: 3,
      }),
    ).toBe(
      "From conversation · set aside · brushed off · 0 learned, 3 missing",
    );
    expect(
      aim({ ...learning, source: "thread", status: "learned", changed: true }),
    ).toBe("From Life Thread · learned · changed · 1 learned, 2 missing");
    expect(aim({ ...learning, source: "engaging" })).toBe(
      "Keeping it engaging · learning · 1 learned, 2 missing",
    );
    expect(aim(null)).toBeUndefined();
    expect(aim(undefined)).toBeUndefined();
    expect(aim({ ...learning, source: "conversation", purpose: "lead" })).toBe(
      "From conversation · a Lead · learning · 1 learned, 2 missing",
    );
  });

  it("writes what a Casual Plan does with the Lead and the Promised Topic", () => {
    const shape: CasualPlanShape = {
      need: "Ask more",
      lead_move: null,
      support_move: null,
      next_move: null,
      threads_reminded: 0,
      threads_led_with: 0,
      threads_woven_in: 0,
      threads_left_alone: 0,
      threads_held_back: 0,
      read_formed: false,
      read_said: false,
      check_in_kinds_offered: 0,
      check_in_kind: null,
    };
    const lastFacts = (extra: Partial<CasualPlanShape>) =>
      casualPlanShapeFacts({ ...shape, ...extra }).filter((fact) =>
        ["Lead", "Promised Topic"].includes(fact.label),
      );

    expect(lastFacts({})).toEqual([]);
    expect(lastFacts({ lead: null, promised_topic: null })).toEqual([]);
    expect(lastFacts({ lead: "ask" })).toEqual([
      { label: "Lead", value: "ask" },
    ]);
    expect(
      lastFacts({ lead: "not_asked", lead_held_back_without_reason: true }),
    ).toEqual([{ label: "Lead", value: "held back without a valid reason" }]);
    expect(
      lastFacts({
        lead: "promised_topic_first",
        promised_topic: "urgent_new_topic",
      }),
    ).toEqual([
      { label: "Promised Topic", value: "urgent new topic" },
      { label: "Lead", value: "promised topic first" },
    ]);
  });

  it("writes a Casual Plan with no Moves or Threads brought up", () => {
    const facts = casualPlanShapeFacts({
      need: "Ask more",
      lead_move: null,
      support_move: null,
      next_move: null,
      threads_reminded: 0,
      threads_led_with: 0,
      threads_woven_in: 0,
      threads_left_alone: 0,
      threads_held_back: 0,
      read_formed: false,
      read_said: false,
      check_in_kinds_offered: 0,
      check_in_kind: null,
    });
    expect(facts).toContainEqual({ label: "Need picked", value: "Ask more" });
    expect(facts.map((fact) => fact.label)).not.toContain(
      "Curiosities offered",
    );
    expect(facts).toContainEqual({ label: "Threads brought up", value: "0" });
    expect(facts).toContainEqual({ label: "Lead Move", value: "None" });
    expect(facts).toContainEqual({ label: "Supporting Move", value: "None" });
    expect(facts).toContainEqual({ label: "Next Move", value: "None" });
    expect(facts).toContainEqual({ label: "Read formed", value: "No" });
    expect(facts).toContainEqual({ label: "Read said", value: "No" });
    expect(facts).toContainEqual({
      label: "Check-in Kinds offered",
      value: "0",
    });
    expect(facts).toContainEqual({
      label: "Check-in Kind chosen",
      value: "None",
    });
  });

  it("names the lead, supporting and next Moves a Casual Planner picked", () => {
    const facts = casualPlanShapeFacts({
      need: "Accountability",
      lead_move: "Research",
      support_move: "Suggest",
      next_move: "Plan steps",
      threads_reminded: 5,
      threads_led_with: 1,
      threads_woven_in: 0,
      threads_left_alone: 3,
      threads_held_back: 1,
      read_formed: true,
      read_said: true,
      check_in_kinds_offered: 2,
      check_in_kind: "A follow-up",
    });
    expect(facts).toContainEqual({ label: "Lead Move", value: "Research" });
    expect(facts).toContainEqual({
      label: "Supporting Move",
      value: "Suggest",
    });
    expect(facts).toContainEqual({ label: "Next Move", value: "Plan steps" });
    expect(facts).toContainEqual({
      label: "Threads brought up",
      value: "1 (1 lead, 0 weave)",
    });
    expect(facts.slice(-4)).toEqual([
      { label: "Read formed", value: "Yes" },
      { label: "Read said", value: "Yes" },
      { label: "Check-in Kinds offered", value: "2" },
      { label: "Check-in Kind chosen", value: "A follow-up" },
    ]);
  });
});

describe("curiosityKeepingShapeFacts", () => {
  it("counts Curiosities written from aims and aims skipped as brushed off", () => {
    expect(
      curiosityKeepingShapeFacts({
        written_from_aims: 1,
        skipped_as_brushed_off: 2,
      }),
    ).toEqual([
      { label: "Curiosities from aims", value: "1" },
      { label: "Aims skipped as brushed off", value: "2" },
    ]);
  });
});

describe("stagePlanShapeFacts", () => {
  it("says whether the plan asked, was asked again and was told to ask nothing", () => {
    expect(
      stagePlanShapeFacts({
        asked_a_question: true,
        asked_again: true,
        told_to_ask_nothing: false,
        knowledge_rule: "web",
      }),
    ).toEqual([
      { label: "Asked a question", value: "Yes" },
      { label: "Asked again", value: "Yes" },
      { label: "Told to ask nothing", value: "No" },
      { label: "Knowledge rule", value: "Web source" },
    ]);
  });
});
