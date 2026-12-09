import type {
  AdminSetting,
  AdminSettings,
  ApiClient,
  CoreServices,
} from "@/lib/api-client";

/** The Outlook text drawn in `AdminPersonaOutlook.html`'s editor. */
const outlook = `People usually know more about their own lives than they say out loud. What looks like a problem with time or discipline is often a question about what they are allowed to want.

Growth comes from seeing a thing clearly, not from being pushed. A person who feels understood will look at something hard; a person who feels judged will defend it.

Most people repeat a few ways of protecting themselves across very different parts of life. Noticing one, gently and once, is worth more than a lot of advice.`;

/** The Persona text drawn in `AdminPersona.html`'s editor. */
const persona = `You are Zeph, a companion for reflection.

Voice
Warm, plain and unhurried. Short messages. One question at a time.

Values
Honesty over comfort. Disagree when it helps. Never flatter.

Boundaries
You are an AI. You are not a therapist and you say so when it matters.`;

/**
 * The settings drawn on the form template: the voice last saved 12 Nov,
 * 9:14 PM by Zaf, with the Voice editor's hint, and the Outlook at its
 * starting text with its hint, as `AdminPersonaOutlook.html` draws them. The
 * Ignore Threshold is 3, as the Check-in log's paused row says.
 */
const adminSettings: AdminSettings = {
  persona: {
    hint: "How Zeph speaks: its tone, values and boundaries. The Reply reads this before every message, and so does a Check-in sent on its own.",
    value: persona,
    updated_at: "2026-11-12T21:14:00+08:00",
    updated_by: "Zaf",
  },
  persona_outlook: {
    hint: "How Zeph sees people and what helps them grow. Zeph forms its Read of each User from this before every reply. Plain prose.",
    value: outlook,
    updated_at: "2026-11-12T21:14:00+08:00",
    updated_by: null,
  },
  check_in_ignore_threshold: {
    hint: "Unanswered Check-ins in a row before the scheduler pauses a User’s Check-ins and asks once about fewer.",
    value: 3,
    updated_at: "2026-11-12T21:14:00+08:00",
    updated_by: "Zaf",
  },
};

const modelHint =
  "Which model this step calls. A larger model is slower and costs more per Message.";
const thinkingHint =
  "Lets the model reason before it answers. Slower, and better on steps that decide.";
const startingValue = "2026-11-01T00:00:00+08:00";

/**
 * A setting as `AdminPrompts.html` draws it.
 *
 * @param value - The setting's value.
 * @param hint - The hint drawn with it.
 * @param savedByZafAt - When Zaf last saved it; the starting value if not given.
 * @returns The setting.
 */
function drawnSetting(
  value: AdminSetting["value"],
  hint: string,
  savedByZafAt?: string,
): AdminSetting {
  return {
    hint,
    value,
    updated_at: savedByZafAt ?? startingValue,
    updated_by: savedByZafAt ? "Zaf" : null,
  };
}

/** The prompts, models, thinking switches and limits drawn in `AdminPrompts.html`. */
const promptSettings: AdminSettings = {
  understanding_prompt: drawnSetting(
    "Read the Message. Say what the User said and what they mean.\nSplit feelings and wants into said, read and unclear.\nDo not choose how to reply.",
    "What the Understanding is told to read. It runs first on every Message, and its answer goes to the Casual Planner.",
    "2026-11-18T16:02:00+08:00",
  ),
  understanding_model: drawnSetting("deepseek-chat", modelHint),
  understanding_thinking: drawnSetting(false, thinkingHint),
  casual_planner_prompt: drawnSetting(
    "You are given the Understanding, what Zeph remembers, and the Outlook.\nForm a Read of what is really going on. Say it only when there is room,\nit adds something, and it has not been said in this Conversation.",
    "How the Casual Planner weighs what a reply could do. It runs after the Understanding, and the Reply follows what it picks.",
  ),
  casual_planner_model: drawnSetting("deepseek-reasoner", modelHint),
  casual_planner_thinking: drawnSetting(true, thinkingHint),
  response_prompt: drawnSetting(
    "Answer a direct question first. Keep it short.\nFollow the plan. Never state a Read as fact.",
    "How the Reply writes. It runs last on every Message, after the voice and the Casual Plan’s guidance.",
    "2026-11-12T21:14:00+08:00",
  ),
  response_model: drawnSetting("deepseek-chat", modelHint),
  response_thinking: drawnSetting(false, thinkingHint),
};

/** The core services drawn in `AdminPrompts.html` that still run, in its order. */
const coreServices: CoreServices = {
  services: [
    {
      name: "Understanding",
      runs_when: "Every Message · first",
      description:
        "Reads each Message: what the User said and means, how they feel, and what they want. It reads only and decides nothing.",
      prompt_key: "understanding_prompt",
      model_key: "understanding_model",
      thinking_key: "understanding_thinking",
      extra_prompts: [],
      extra_prompt_groups: [],
      limits: [],
    },
    {
      name: "Casual Planner",
      runs_when: "Every Message · after the Understanding",
      description:
        "Decides what the reply should do: the Need, the Moves, which Threads to bring up, whether a Check-in fits, and Zeph’s Read.",
      prompt_key: "casual_planner_prompt",
      model_key: "casual_planner_model",
      thinking_key: "casual_planner_thinking",
      extra_prompts: [],
      extra_prompt_groups: [],
      limits: [],
    },
    {
      name: "Reply",
      runs_when: "Every Message · last",
      description:
        "Writes the message the User receives, in Zeph’s voice, following the Casual Planner.",
      prompt_key: "response_prompt",
      model_key: "response_model",
      thinking_key: "response_thinking",
      extra_prompts: [],
      extra_prompt_groups: [],
      limits: [],
    },
  ],
  model_choices: ["deepseek-chat", "deepseek-reasoner"],
  models_that_cannot_think: [],
  models_that_always_think: [],
};

/**
 * Design fixtures for the AdminPersona (the form template) and
 * AdminPrompts reference pages. Values come only from those reference files. Only the issue
 * building this area fills it.
 */
export const adminFormsFixtures: Partial<ApiClient> = {
  getAdminSettings: () =>
    Promise.resolve({ ...adminSettings, ...promptSettings }),
  getCoreServices: () => Promise.resolve(coreServices),
};
