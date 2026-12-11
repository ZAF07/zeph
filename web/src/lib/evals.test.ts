import { describe, expect, it } from "vitest";

import {
  caseOf,
  describeEvals,
  evalCaseEditHref,
  evalCasesHref,
  evalOrder,
  toEvalName,
} from "@/lib/evals";

describe("eval case addresses", () => {
  it("points at one Eval's cases", () => {
    expect(evalCasesHref("persona")).toBe("/admin/evals/cases/persona");
  });

  it("points at a case's editor", () => {
    expect(evalCaseEditHref({ eval: "persona", key: "small-talk" })).toBe(
      "/admin/evals/cases/persona/edit/small-talk",
    );
  });
});

describe("the Journey judging Eval", () => {
  it("is listed by name, with its article and page address", () => {
    expect(evalOrder.at(-9)).toBe("journey_judging");
    expect(describeEvals(["journey_judging"])).toBe("Journey judging");
    expect(caseOf("journey_judging")).toBe("A Journey judging case");
    expect(toEvalName("journey_judging")).toBe("journey_judging");
  });
});

describe("the Conversation Director Eval", () => {
  it("is listed by name, with its article and page address", () => {
    expect(evalOrder.at(-8)).toBe("conversation_director");
    expect(describeEvals(["conversation_director"])).toBe(
      "Conversation Director",
    );
    expect(caseOf("conversation_director")).toBe(
      "A Conversation Director case",
    );
    expect(toEvalName("conversation_director")).toBe("conversation_director");
  });
});

describe("the Stage Planner and Step Check Evals", () => {
  it("are listed by name, with their articles and page addresses", () => {
    expect(evalOrder.slice(-7, -3)).toEqual([
      "understand_stage_planner",
      "step_check",
      "reflect_stage_planner",
      "act_stage_planner",
    ]);
    expect(caseOf("act_stage_planner")).toBe("An Act Stage Planner case");
    expect(caseOf("reflect_stage_planner")).toBe(
      "A Reflect Stage Planner case",
    );
    expect(toEvalName("reflect_stage_planner")).toBe("reflect_stage_planner");
    expect(describeEvals(["understand_stage_planner", "step_check"])).toBe(
      "Understand Stage Planner, Step Check",
    );
    expect(caseOf("understand_stage_planner")).toBe(
      "An Understand Stage Planner case",
    );
    expect(caseOf("step_check")).toBe("A Step Check case");
    expect(toEvalName("step_check")).toBe("step_check");
  });
});

describe("the Observation and Formulation Evals", () => {
  it("are listed after the others, by name", () => {
    expect(evalOrder.slice(-11, -9)).toEqual(["observation", "formulation"]);
    expect(describeEvals(["observation", "formulation"])).toBe(
      "Observation, Formulation",
    );
  });

  it("name a case with the right article", () => {
    expect(caseOf("observation")).toBe("An Observation case");
    expect(caseOf("formulation")).toBe("A Formulation case");
  });

  it("are found from a page address", () => {
    expect(toEvalName("observation")).toBe("observation");
    expect(toEvalName("formulation")).toBe("formulation");
  });
});

describe("the Curiosity keeping Eval", () => {
  it("is listed before the Check-in opener, by name, with its article and page address", () => {
    expect(evalOrder.at(-3)).toBe("curiosity_keeping");
    expect(describeEvals(["curiosity_keeping"])).toBe("Curiosity keeping");
    expect(caseOf("curiosity_keeping")).toBe("A Curiosity keeping case");
    expect(toEvalName("curiosity_keeping")).toBe("curiosity_keeping");
  });
});

describe("the Check-in opener Eval", () => {
  it("is listed before the Knowledge Fit Check, by name, with its article and page address", () => {
    expect(evalOrder.at(-2)).toBe("check_in_opener");
    expect(describeEvals(["check_in_opener"])).toBe("Check-in opener");
    expect(caseOf("check_in_opener")).toBe("A Check-in opener case");
    expect(toEvalName("check_in_opener")).toBe("check_in_opener");
  });
});

describe("the Knowledge Fit Check Eval", () => {
  it("is listed last, by name, with its article and page address", () => {
    expect(evalOrder.at(-1)).toBe("knowledge_fit_check");
    expect(describeEvals(["knowledge_fit_check"])).toBe("Knowledge Fit Check");
    expect(caseOf("knowledge_fit_check")).toBe("A Knowledge Fit Check case");
    expect(toEvalName("knowledge_fit_check")).toBe("knowledge_fit_check");
  });
});
