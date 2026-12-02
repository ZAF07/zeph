import { describe, expect, it } from "vitest";

import type { ReplyPlanShape } from "@/lib/api-client";
import {
  curiosityKeepingShapeFacts,
  describePatternUse,
  describeSteps,
  formatDuration,
  formatTokens,
  modelStepLabel,
  traceKindLabel,
  replyPlanShapeFacts,
  taggingShapeFacts,
  understandingShapeFacts,
} from "@/lib/model-calls";

describe("model call labels", () => {
  it("names steps and trace kinds in plain words", () => {
    expect(modelStepLabel("understanding")).toBe("Understanding");
    expect(modelStepLabel("life_threads")).toBe("Life Threads");
    expect(modelStepLabel("move_outcomes")).toBe("Move Outcomes");
    expect(modelStepLabel("patterns")).toBe("Pattern keeping");
    expect(traceKindLabel("conversation_end")).toBe("Conversation end");
    expect(modelStepLabel("portrait")).toBe("User Portrait");
    expect(traceKindLabel("portrait_rewrite")).toBe("Portrait rewrite");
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

  it("writes an Understanding's intensity, cause, struggling and look-ups", () => {
    const facts = understandingShapeFacts({
      intensity: "high",
      cause_known: true,
      struggling: false,
      past_look_ups: 1,
    });
    expect(facts).toEqual([
      { label: "Mood intensity", value: "Strong" },
      { label: "Cause known", value: "Yes" },
      { label: "Struggling", value: "No" },
      { label: "Past look-ups", value: "1" },
    ]);
  });

  it("writes how many Curiosities a Reply Plan was offered and whether it asked one", () => {
    const facts = replyPlanShapeFacts({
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
      pattern_used: false,
      pattern_offered: false,
      curiosities_offered: 2,
      curiosity_asked: true,
    });
    expect(facts.slice(-2)).toEqual([
      { label: "Curiosities offered", value: "2" },
      { label: "Curiosity asked", value: "Yes" },
    ]);
  });

  it("says what came of a ready Pattern the Reply Plan was offered", () => {
    const shape = {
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
      pattern_used: false,
      pattern_offered: false,
    };
    const patternToShare = (
      offered: boolean,
      planned: boolean,
      shared: boolean | null,
    ) =>
      replyPlanShapeFacts({
        ...shape,
        pattern_to_share_offered: offered,
        pattern_share_planned: planned,
        pattern_shared: shared,
      }).find((fact) => fact.label === "Pattern to share")?.value;

    expect(patternToShare(false, false, null)).toBe("None offered");
    expect(patternToShare(true, false, null)).toBe("Offered, not picked");
    expect(patternToShare(true, true, null)).toBe("Picked");
    expect(patternToShare(true, true, false)).toBe("Picked, not shared");
    expect(patternToShare(true, true, true)).toBe("Shared");
    expect(replyPlanShapeFacts(shape).map((fact) => fact.label)).not.toContain(
      "Pattern to share",
    );
  });

  it("writes each Agenda entry's kind of aim, in rank order", () => {
    const shape: ReplyPlanShape = {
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
      pattern_used: false,
      pattern_offered: false,
    };
    const agenda = (aims: ReplyPlanShape["agenda_aims"]) =>
      replyPlanShapeFacts({ ...shape, agenda_aims: aims }).find(
        (fact) => fact.label === "Agenda",
      )?.value;

    expect(agenda(["suspected", "noticed", "part_of_life", "unmatched"])).toBe(
      "Suspected Pattern, noticed Pattern, part of life, unmatched Pattern",
    );
    expect(agenda([])).toBe("Empty");
    expect(agenda(null)).toBeUndefined();
    expect(agenda(undefined)).toBeUndefined();
  });

  it("writes the Learning aim's source, status, change and counts", () => {
    const shape: ReplyPlanShape = {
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
      pattern_used: false,
      pattern_offered: false,
    };
    const aim = (learningAim: ReplyPlanShape["learning_aim"]) =>
      replyPlanShapeFacts({ ...shape, learning_aim: learningAim }).find(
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
  });

  it("writes a Reply Plan with no Moves or Threads brought up", () => {
    const facts = replyPlanShapeFacts({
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
      pattern_used: false,
      pattern_offered: false,
    });
    expect(facts).toContainEqual({ label: "Need picked", value: "Ask more" });
    expect(facts.map((fact) => fact.label)).not.toContain(
      "Curiosities offered",
    );
    expect(facts).toContainEqual({ label: "Pattern", value: "None" });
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

  it("names the lead, supporting and next Moves a Reply Plan picked", () => {
    const facts = replyPlanShapeFacts({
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
      pattern_used: true,
      pattern_offered: true,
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
    expect(facts.slice(-5)).toEqual([
      { label: "Read formed", value: "Yes" },
      { label: "Read said", value: "Yes" },
      { label: "Pattern", value: "Offered" },
      { label: "Check-in Kinds offered", value: "2" },
      { label: "Check-in Kind chosen", value: "A follow-up" },
    ]);
  });
});

describe("describePatternUse", () => {
  const shape = {
    need: "Be heard",
    lead_move: null,
    support_move: null,
    next_move: null,
    threads_reminded: 0,
    threads_led_with: 0,
    threads_woven_in: 0,
    threads_left_alone: 0,
    threads_held_back: 0,
    read_formed: true,
    read_said: false,
    check_in_kinds_offered: 0,
    check_in_kind: null,
  };

  it("says None when the Read used no Pattern", () => {
    expect(
      describePatternUse({
        ...shape,
        pattern_used: false,
        pattern_offered: false,
      }),
    ).toBe("None");
  });

  it("says a Pattern was used but not offered", () => {
    expect(
      describePatternUse({
        ...shape,
        pattern_used: true,
        pattern_offered: false,
      }),
    ).toBe("Used, not offered");
  });

  it("says a Pattern was offered", () => {
    expect(
      describePatternUse({
        ...shape,
        pattern_used: true,
        pattern_offered: true,
      }),
    ).toBe("Offered");
  });
});

describe("taggingShapeFacts", () => {
  it("names the tagging step and counts what was tagged and dropped", () => {
    expect(modelStepLabel("pattern_tagging")).toBe("Pattern tagging");
    expect(modelStepLabel("pattern_matching")).toBe("Pattern matching");
    expect(modelStepLabel("pattern_other_side")).toBe("Other side");
    expect(modelStepLabel("pattern_shared_check")).toBe("Pattern shared check");
    expect(modelStepLabel("prediction_given_check")).toBe(
      "Prediction given check",
    );
    expect(modelStepLabel("curiosity_asked_check")).toBe(
      "Curiosity asked check",
    );
    expect(modelStepLabel("settings_claim_check")).toBe("Settings claim check");
    expect(taggingShapeFacts({ tagged: 3, dropped: 1 })).toEqual([
      { label: "Observations tagged", value: "3" },
      { label: "Dropped by code", value: "1" },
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
