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

describe("the Observation and Formulation Evals", () => {
  it("are listed last, by name", () => {
    expect(evalOrder.slice(-2)).toEqual(["observation", "formulation"]);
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
