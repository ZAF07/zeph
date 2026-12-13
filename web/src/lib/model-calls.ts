import type {
  CheckInShape,
  CuriosityKeepingShape,
  LearningAimPurpose,
  LearningAimShape,
  LearningAimSource,
  LearningAimStatus,
  ModelStep,
  CasualPlanShape,
  KnowledgeRuleOutcome,
  OpeningCall,
  StagePlanShape,
  TraceKind,
  UnderstandingShape,
} from "@/lib/api-client";

/** The steps Admins filter the Model Call Log by, in order, with labels. */
export const modelSteps: { id: ModelStep; label: string }[] = [
  { id: "safeguard", label: "Safeguard" },
  { id: "understanding", label: "Understanding" },
  { id: "conversation_director", label: "Conversation Director" },
  { id: "gap_match", label: "Gap Match" },
  { id: "casual_planner", label: "Casual Planner" },
  { id: "understand_stage_planner", label: "Understand Stage Planner" },
  { id: "reflect_stage_planner", label: "Reflect Stage Planner" },
  { id: "act_stage_planner", label: "Act Stage Planner" },
  { id: "journey_check", label: "Journey check" },
  { id: "step_check", label: "Step Check" },
  { id: "photo", label: "Photo" },
  { id: "reply", label: "Reply" },
  { id: "check_in", label: "Check-in" },
  { id: "conversation_end", label: "Conversation end" },
  { id: "life_threads", label: "Life Threads" },
  { id: "life_map", label: "Life Map" },
  { id: "observations", label: "Observations" },
  { id: "patterns", label: "Patterns" },
  { id: "formulations", label: "Formulations" },
  { id: "formulation_at_once", label: "Formulation made at once" },
  { id: "curiosities", label: "Curiosities" },
  { id: "journey_judging", label: "Journey judging" },
  { id: "journey_follow_up", label: "Journey Follow-up" },
  { id: "move_outcomes", label: "Move Outcomes" },
  { id: "curiosity_asked_check", label: "Curiosity asked check" },
  { id: "settings_claim_check", label: "Settings claim check" },
  { id: "portrait", label: "User Portrait" },
  { id: "personal_stickers", label: "Personal Stickers" },
];

const traceKindLabels: Record<TraceKind, string> = {
  message: "Message",
  check_in: "Check-in",
  conversation_end: "Conversation end",
  portrait_rewrite: "Portrait rewrite",
  journey_follow_up: "Journey Follow-up",
};

/**
 * Names a step in plain words.
 *
 * @param step - The step.
 * @returns Its label, e.g. "Understanding".
 */
export function modelStepLabel(step: ModelStep): string {
  return modelSteps.find((option) => option.id === step)?.label ?? step;
}

/**
 * Names what a trace was for in plain words.
 *
 * @param kind - The trace's kind.
 * @returns Its label, e.g. "Check-in".
 */
export function traceKindLabel(kind: TraceKind): string {
  return traceKindLabels[kind];
}

const numberFormat = new Intl.NumberFormat("en");

/**
 * Writes the tokens a model call or trace took.
 *
 * @param tokensIn - Tokens the model read.
 * @param tokensOut - Tokens the model wrote.
 * @returns E.g. "1,200 in / 80 out".
 */
export function formatTokens(tokensIn: number, tokensOut: number): string {
  return `${numberFormat.format(tokensIn)} in / ${numberFormat.format(tokensOut)} out`;
}

/**
 * Writes how long something took, like "850 ms" or "2.4 s".
 *
 * @param milliseconds - The time taken.
 * @returns The time, in seconds from one second up.
 */
export function formatDuration(milliseconds: number): string {
  if (milliseconds < 1000) {
    return `${milliseconds} ms`;
  }
  return `${(milliseconds / 1000).toFixed(1)} s`;
}

/**
 * Lists a trace's steps once each, in the order they first ran, so a
 * retried step shows once with how many times it ran.
 *
 * @param steps - The trace's steps, one per call, in order.
 * @returns E.g. "Safeguard ×2 → Reply".
 */
export function describeSteps(steps: ModelStep[]): string {
  const counts = new Map<ModelStep, number>();
  for (const step of steps) {
    counts.set(step, (counts.get(step) ?? 0) + 1);
  }
  return [...counts]
    .map(([step, count]) =>
      count > 1 ? `${modelStepLabel(step)} ×${count}` : modelStepLabel(step),
    )
    .join(" → ");
}

/**
 * Lists the facts of a check on whether a reply brought up its Woven-in
 * Check-in, as labels and values.
 *
 * @param shape - The check's shape.
 * @returns E.g. "Check-in Kind: A follow-up", "Brought up: Yes".
 */
export function checkInShapeFacts(
  shape: CheckInShape,
): { label: string; value: string }[] {
  return [
    { label: "Check-in Kind", value: shape.kind },
    { label: "Brought up", value: shape.brought_up ? "Yes" : "No" },
  ];
}

/**
 * Lists the facts of a Conversation end's Curiosity keeping call, as labels
 * and values.
 *
 * @param shape - The call's shape.
 * @returns E.g. "Curiosities from aims: 1", "Aims skipped as brushed off: 1".
 */
export function curiosityKeepingShapeFacts(
  shape: CuriosityKeepingShape,
): { label: string; value: string }[] {
  return [
    { label: "Curiosities from aims", value: String(shape.written_from_aims) },
    {
      label: "Aims skipped as brushed off",
      value: String(shape.skipped_as_brushed_off),
    },
  ];
}

const intensityLabels: Record<UnderstandingShape["intensity"], string> = {
  low: "Low",
  medium: "Medium",
  high: "Strong",
};

const distressLabels: Record<UnderstandingShape["distress"], string> = {
  none: "None",
  hurting: "Hurting",
  overwhelmed: "Overwhelmed",
};

/**
 * Lists the facts of an Understanding's shape, as labels and values.
 *
 * @param shape - The Understanding's shape.
 * @returns E.g. "Mood intensity: Strong", "Cause known: Yes", "Distress:
 * Hurting", "Past look-ups: 1".
 */
export function understandingShapeFacts(
  shape: UnderstandingShape,
): { label: string; value: string }[] {
  return [
    { label: "Mood intensity", value: intensityLabels[shape.intensity] },
    { label: "Cause known", value: shape.cause_known ? "Yes" : "No" },
    { label: "Distress", value: distressLabels[shape.distress] },
    { label: "Past look-ups", value: String(shape.past_look_ups) },
  ];
}

/**
 * Lists a Casual Plan's facts about Curiosities, as labels and values.
 *
 * @param shape - The Casual Plan's shape.
 * @returns "Curiosities offered: 2" and "Curiosity asked: Yes"; nothing for
 * a trace saved before they were recorded.
 */
function curiosityFacts(
  shape: CasualPlanShape,
): { label: string; value: string }[] {
  if (shape.curiosities_offered == null || shape.curiosity_asked == null) {
    return [];
  }
  return [
    { label: "Curiosities offered", value: String(shape.curiosities_offered) },
    { label: "Curiosity asked", value: shape.curiosity_asked ? "Yes" : "No" },
  ];
}

const LEARNING_AIM_SOURCE_LABELS: Record<LearningAimSource, string> = {
  conversation: "From conversation",
  curiosity: "From curiosity",
  thread: "From Life Thread",
  engaging: "Keeping it engaging",
};

const LEARNING_AIM_STATUS_LABELS: Record<LearningAimStatus, string> = {
  learning: "learning",
  learned: "learned",
  set_aside: "set aside",
};

const LEARNING_AIM_PURPOSE_LABELS: Record<LearningAimPurpose, string> = {
  life_map: "for the Life Map",
  natural_chat: "for natural chat",
  lead: "a Lead",
};

/**
 * Writes a Learning Aim's shape in one line.
 *
 * @param aim - The aim's shape.
 * @returns E.g. "From curiosity · a Lead · learning · 1 learned, 2 missing",
 * with "brushed off" or "changed" before the counts when it changed this
 * reply; the purpose is left out on a trace saved before it was recorded.
 */
function describeLearningAim(aim: LearningAimShape): string {
  const change = aim.brushed_off ? "brushed off" : aim.changed ? "changed" : "";
  return [
    LEARNING_AIM_SOURCE_LABELS[aim.source],
    aim.purpose ? LEARNING_AIM_PURPOSE_LABELS[aim.purpose] : "",
    LEARNING_AIM_STATUS_LABELS[aim.status],
    change,
    `${aim.learned} learned, ${aim.missing} missing`,
  ]
    .filter(Boolean)
    .join(" · ");
}

/**
 * Says what the Casual Plan's Learning Aim was, without its words.
 *
 * @param shape - The Casual Plan's shape.
 * @returns "Learning aim: From curiosity · learning · 1 learned, 2 missing";
 * nothing when it held none, or on a trace saved before it was recorded,
 * since the two can't be told apart.
 */
function learningAimFacts(
  shape: CasualPlanShape,
): { label: string; value: string }[] {
  if (!shape.learning_aim) {
    return [];
  }
  return [
    { label: "Learning aim", value: describeLearningAim(shape.learning_aim) },
  ];
}

const OPENING_LABELS: Record<OpeningCall, string> = {
  taken: "Taken",
  mid_story: "No Opening: mid-story",
  busy: "No Opening: busy",
  leaving: "No Opening: leaving",
  overwhelmed: "Held back: Overwhelmed",
  asked_to_stop: "Held back: asked to stop",
  urgent_new_topic: "Held back: urgent new topic",
  held_back_without_valid_reason: "Held back without a valid reason",
};

/**
 * Says whether the Casual Plan took an Opening, or why not.
 *
 * @param shape - The Casual Plan's shape.
 * @returns "Opening: Taken", "Opening: No Opening: mid-story" or "Opening:
 * Held back without a valid reason"; nothing when the plan didn't say, or
 * on a trace saved before it was recorded.
 */
function openingFacts(
  shape: CasualPlanShape,
): { label: string; value: string }[] {
  if (!shape.opening) {
    return [];
  }
  return [{ label: "Opening", value: OPENING_LABELS[shape.opening] }];
}

const HELD_BACK_WITHOUT_REASON = "held back without a valid reason";

/**
 * Says what the reply does with the chat's Lead and the waiting Promised
 * Topic.
 *
 * @param shape - The Casual Plan's shape.
 * @returns E.g. "Lead: ask", "Lead: held back without a valid reason" or
 * "Promised Topic: raise"; nothing when none is open or waiting, or on a
 * trace saved before they were recorded.
 */
function leadAndPromisedTopicFacts(
  shape: CasualPlanShape,
): { label: string; value: string }[] {
  const facts = [];
  if (shape.promised_topic) {
    facts.push({
      label: "Promised Topic",
      value: shape.promised_topic.replaceAll("_", " "),
    });
  }
  if (shape.lead) {
    facts.push({
      label: "Lead",
      value: shape.lead_held_back_without_reason
        ? HELD_BACK_WITHOUT_REASON
        : shape.lead.replaceAll("_", " "),
    });
  }
  return facts;
}

/**
 * Lists the facts of a Casual Plan's shape, as labels and values.
 *
 * @param shape - The Casual Plan's shape.
 * @returns E.g. "Need picked: Be heard", "Lead Move: Calm", "Threads brought
 * up: 2 (1 lead, 1 weave)", "Read formed: Yes", "Read said: No", "Check-in
 * Kinds offered: 2", "Check-in Kind chosen: None", "Curiosities offered: 2",
 * "Curiosity asked: Yes", "Learning aim: From curiosity · learning · 1
 * learned, 2 missing", "Opening: Taken", "Lead: ask".
 */
export function casualPlanShapeFacts(
  shape: CasualPlanShape,
): { label: string; value: string }[] {
  const broughtUp = shape.threads_led_with + shape.threads_woven_in;
  return [
    { label: "Need picked", value: shape.need },
    { label: "Lead Move", value: shape.lead_move ?? "None" },
    { label: "Supporting Move", value: shape.support_move ?? "None" },
    { label: "Next Move", value: shape.next_move ?? "None" },
    { label: "Life Threads reminded", value: String(shape.threads_reminded) },
    {
      label: "Threads brought up",
      value:
        broughtUp > 0
          ? `${broughtUp} (${shape.threads_led_with} lead, ${shape.threads_woven_in} weave)`
          : "0",
    },
    { label: "Threads left alone", value: String(shape.threads_left_alone) },
    { label: "Threads held back", value: String(shape.threads_held_back) },
    { label: "Read formed", value: shape.read_formed ? "Yes" : "No" },
    { label: "Read said", value: shape.read_said ? "Yes" : "No" },
    {
      label: "Check-in Kinds offered",
      value: String(shape.check_in_kinds_offered),
    },
    { label: "Check-in Kind chosen", value: shape.check_in_kind ?? "None" },
    ...curiosityFacts(shape),
    ...learningAimFacts(shape),
    ...openingFacts(shape),
    ...leadAndPromisedTopicFacts(shape),
  ];
}

const KNOWLEDGE_RULE_NAMES: Record<KnowledgeRuleOutcome, string> = {
  ok: "Kept",
  retried: "Kept after asking again",
  web: "Web source",
  fallback: "Explained nothing",
};

/**
 * Lists the facts of an Understand Stage Plan's question, as labels and
 * values.
 *
 * @param shape - The plan's shape.
 * @returns E.g. "Asked a question: Yes", "Asked again: Yes", "Told to ask
 *   nothing: No", and "Knowledge rule: Web source" when the rule was
 *   applied.
 */
export function stagePlanShapeFacts(
  shape: StagePlanShape,
): { label: string; value: string }[] {
  return [
    { label: "Asked a question", value: shape.asked_a_question ? "Yes" : "No" },
    { label: "Asked again", value: shape.asked_again ? "Yes" : "No" },
    {
      label: "Told to ask nothing",
      value: shape.told_to_ask_nothing ? "Yes" : "No",
    },
    ...(shape.knowledge_rule
      ? [
          {
            label: "Knowledge rule",
            value: KNOWLEDGE_RULE_NAMES[shape.knowledge_rule],
          },
        ]
      : []),
  ];
}
