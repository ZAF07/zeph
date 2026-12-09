"use client";

import { useState } from "react";

import { CardCount } from "@/components/CardCount";
import { CardList } from "@/components/CardList";
import { EditorLabel } from "@/components/EditorLabel";
import { FieldNumber } from "@/components/FieldNumber";
import { FieldRow } from "@/components/FieldRow";
import { FieldRows } from "@/components/FieldRows";
import { FoldingCard } from "@/components/FoldingCard";
import { FormEditor } from "@/components/FormEditor";
import { LoadFailed } from "@/components/LoadFailed";
import { LoadingPanel } from "@/components/LoadingPanel";
import { SaveBar } from "@/components/SaveBar";
import { SavedNote } from "@/components/SavedNote";
import { Switch } from "@/components/Switch";
import type {
  AdminSettings,
  CheckInFrequency,
  SettingValue,
} from "@/lib/api-client";
import { checkInFrequencyOptions } from "@/lib/check-ins";
import { saveFailedMessage } from "@/lib/save-failed-message";
import { lastSavedNote, textSetting } from "@/lib/settings";
import {
  useAdminSettings,
  useSaveAdminSettings,
} from "@/lib/use-admin-settings";

type NumberField = {
  key: string;
  label: string;
  unit: string;
  note?: string;
};

type TextField = {
  key: string;
  label: string;
};

type SwitchField = {
  key: string;
  label: string;
  isSwitch: true;
};

const checkInGapsKey = "check_in_hours_between";

/** One field per Check-in Frequency; together they save the Check-in gaps. */
const checkInGapFields: (NumberField & { frequency: CheckInFrequency })[] =
  checkInFrequencyOptions.map((option) => ({
    key: `${checkInGapsKey}.${option.value}`,
    frequency: option.value,
    label: `Gap for “${option.label}”`,
    unit: "hours",
  }));

const checkInGapKeys = checkInGapFields.map((field) => field.key);

/** The trailing words, edited as one comma-separated text. */
const trailingWordsField: TextField = {
  key: "message_wait_trailing_words",
  label: "Trailing words",
};

/** The settings kept as a list of words and edited as comma-separated text. */
const wordListKeys = [trailingWordsField.key];

/** The texts sent when a reply can't be written, edited one per line. */
const replyFailedMessagesField: TextField = {
  key: "reply_failed_messages",
  label: "“Couldn’t reply” texts",
};

/** The example lines Zeph words a Journey moment from, edited one per line. */
const invitationLineFields: TextField[] = [
  {
    key: "invitation_lines_start_reflect",
    label: "Invitation lines: start Reflect",
  },
  {
    key: "invitation_lines_follow_up_time",
    label: "Invitation lines: pick a Follow-up time",
  },
  { key: "invitation_lines_start_act", label: "Invitation lines: start Act" },
  {
    key: "invitation_lines_act_no_formulation",
    label: "Invitation lines: Act ask, no possible reason yet",
  },
  {
    key: "invitation_lines_act_open_formulations",
    label: "Invitation lines: Act ask, possible reasons still open",
  },
];

/** The Moves each Journey stage's Stage Planner may make, one Move name per line. */
const stageMoveFields: TextField[] = [
  { key: "understand_stage_moves", label: "Moves for the Understand stage" },
  { key: "reflect_stage_moves", label: "Moves for the Reflect stage" },
  { key: "act_stage_moves", label: "Moves for the Act stage" },
];

/** The settings kept as a list of texts and edited one text per line. */
const lineListKeys = [
  replyFailedMessagesField.key,
  ...invitationLineFields.map((field) => field.key),
  ...stageMoveFields.map((field) => field.key),
];

/** The number and on/off settings on this page, grouped by section, with any editors below them. */
const fieldSections: {
  heading: string;
  fields: (NumberField | SwitchField)[];
  editors?: TextField[];
}[] = [
  {
    heading: "Conversations",
    editors: [trailingWordsField],
    fields: [
      {
        key: "conversation_quiet_gap_minutes",
        label: "Conversation quiet gap",
        unit: "min",
      },
      {
        key: "message_wait_finished_seconds",
        label: "Wait after a finished text",
        unit: "sec",
      },
      {
        key: "message_wait_trailing_seconds",
        label: "Wait after a trailing text",
        unit: "sec",
      },
      {
        key: "message_wait_seconds",
        label: "Wait after any other text",
        unit: "sec",
      },
      {
        key: "message_wait_cap_seconds",
        label: "Wait cap",
        unit: "sec",
      },
      {
        key: "message_wait_long_text_words",
        label: "Long text",
        unit: "words",
      },
      {
        key: "typing_repeat_seconds",
        label: "Typing repeat",
        unit: "sec",
      },
      {
        key: "daily_message_limit",
        label: "Daily message limit",
        unit: "msgs",
      },
      {
        key: "recent_messages_hours",
        label: "Recent messages",
        unit: "hours",
      },
      {
        key: "recent_messages_cap",
        label: "Recent messages cap",
        unit: "msgs",
      },
      {
        key: "model_retry_count",
        label: "Model retries",
        unit: "tries",
      },
    ],
  },
  {
    heading: "Memory",
    fields: [
      {
        key: "older_summaries_per_reply",
        label: "Most older Conversations per reply",
        unit: "summaries",
      },
      {
        key: "older_summaries_closeness_percent",
        label: "Older Conversation closeness bar",
        unit: "%",
      },
      {
        key: "life_threads_per_reply",
        label: "Most Life Threads in mind",
        unit: "threads",
      },
      {
        key: "life_threads_texts_to_search",
        label: "Texts searched for Life Threads",
        unit: "texts",
      },
      {
        key: "life_threads_closeness_percent",
        label: "Life Thread closeness bar",
        unit: "%",
      },
      {
        key: "life_thread_brushed_off_wait_days",
        label: "Wait after a brushed-off Life Thread",
        unit: "days",
      },
      {
        key: "pattern_fade_days",
        label: "Days before a Pattern fades",
        unit: "days",
      },
      {
        key: "formulation_calls_per_conversation_end",
        label: "Most Formulation calls per Conversation end",
        unit: "calls",
      },
      {
        key: "formulation_knowledge_entries",
        label: "Knowledge entries shown per Formulation",
        unit: "entries",
      },
      {
        key: "formulations_open_per_pattern",
        label: "Most open Formulations per Pattern",
        unit: "Formulations",
      },
      {
        key: "formulations_open_per_user",
        label: "Most open Formulations per User",
        unit: "Formulations",
      },
      {
        key: "formulations_exploring_at_once",
        label: "Most Formulations being explored at once",
        unit: "Formulations",
      },
      {
        key: "formulation_share_gap_days",
        label: "Days between shared Formulations",
        unit: "days",
      },
      {
        key: "formulation_next_share_days",
        label: "Days before sharing the next Formulation without a reaction",
        unit: "days",
      },
      {
        key: "move_outcomes_per_understanding",
        label: "Most Move Outcomes per Understanding",
        unit: "outcomes",
      },
      {
        key: "move_outcomes_closeness_percent",
        label: "Move Outcome closeness bar",
        unit: "%",
      },
    ],
  },
  {
    heading: "Curiosities",
    fields: [
      {
        key: "curiosities_per_conversation",
        label: "Most Curiosities raised per Conversation",
        unit: "per chat",
      },
      {
        key: "curiosities_per_reply",
        label: "Most Curiosities per reply",
        unit: "per reply",
      },
      {
        key: "curiosity_held_when_asking_why",
        label: "Hold a Curiosity when the reply asks why",
        isSwitch: true,
      },
      {
        key: "curiosities_waiting_limit",
        label: "Most Curiosities waiting at once",
        unit: "waiting",
      },
      {
        key: "curiosity_ask_by_days",
        label: "Days a Curiosity can be asked",
        unit: "days",
      },
      {
        key: "curiosity_replies_between_gentle",
        label: "Fewest replies between Curiosities: gentle",
        unit: "replies",
      },
      {
        key: "curiosity_replies_between",
        label: "Fewest replies between Curiosities: balanced",
        unit: "replies",
      },
      {
        key: "curiosity_replies_between_direct",
        label: "Fewest replies between Curiosities: direct",
        unit: "replies",
      },
      {
        key: "follow_ups_per_conversation",
        label: "Most follow-up questions per Conversation",
        unit: "per chat",
      },
      {
        key: "curiosity_brush_offs_to_back_off",
        label: "Brush-offs before backing off",
        unit: "in a row",
      },
      {
        key: "curiosity_back_off_days",
        label: "Days of doubled spacing",
        unit: "days",
      },
      {
        key: "curiosity_check_ins_per_week",
        label: "Most Curiosity Check-ins per week",
        unit: "per week",
      },
      {
        key: "curiosity_wait_again_days_gentle",
        label: "Wait before asking again: gentle",
        unit: "days",
      },
      {
        key: "curiosity_wait_again_days",
        label: "Wait before asking again: balanced",
        unit: "days",
      },
      {
        key: "curiosity_wait_again_days_direct",
        label: "Wait before asking again: direct",
        unit: "days",
      },
    ],
  },
  {
    heading: "Journeys",
    editors: [...invitationLineFields, ...stageMoveFields],
    fields: [
      {
        key: "journeys_active_at_once",
        label: "Most active Journeys at once",
        unit: "Journeys",
      },
      {
        key: "journey_asks_per_week",
        label: "Journey asks per week",
        unit: "per week",
      },
      {
        key: "journey_pause_after_no_days",
        label: "Days a Journey pauses after a first no",
        unit: "days",
      },
      {
        key: "journey_follow_up_check_in_window_hours",
        label: "Hours a Check-in waits after a Follow-up",
        unit: "hours",
      },
      {
        key: "journey_origins_closeness_percent",
        label: "Origins closeness bar",
        unit: "%",
      },
      {
        key: "journey_evidence_context_messages",
        label: "Messages kept around Journey evidence",
        unit: "messages",
      },
      {
        key: "gap_match_closeness_percent",
        label: "Gap Match closeness bar",
        unit: "%",
      },
      {
        key: "journey_drift_limit",
        label: "Drift pull-backs",
        unit: "times",
      },
      {
        key: "journey_nudge_wait_days",
        label: "Days before a nudge on a paused Journey",
        unit: "days",
      },
    ],
  },
  {
    heading: "Knowledge",
    fields: [
      {
        key: "knowledge_entries_per_reply",
        label: "Knowledge entries per reply",
        unit: "entries",
      },
      {
        key: "knowledge_closeness_percent",
        label: "Knowledge closeness bar",
        unit: "%",
      },
    ],
  },
  {
    heading: "Check-ins",
    fields: [
      {
        key: "check_in_ignore_threshold",
        label: "Ignore threshold",
        unit: "in a row",
      },
      ...checkInGapFields,
    ],
  },
  {
    heading: "Photos",
    fields: [
      {
        key: "photo_retry_count",
        label: "Photo retries",
        unit: "tries",
      },
      {
        key: "photo_album_max_photos",
        label: "Most photos per album",
        unit: "photos",
      },
    ],
  },
  {
    heading: "Stickers",
    fields: [
      {
        key: "personal_stickers_limit",
        label: "Most Personal Stickers per User",
        unit: "stickers",
      },
      {
        key: "sticker_adding_quiet_gap_minutes",
        label: "Sticker adding quiet gap",
        unit: "min",
      },
    ],
  },
  {
    heading: "Data",
    fields: [
      {
        key: "message_retention_days",
        label: "Message retention",
        unit: "days",
        note: "Shortening applies to existing messages within a minute.",
      },
    ],
  },
];

/** The daily limit row; Web Search itself is switched on the Features page. */
const webSearchLimitField: NumberField = {
  key: "web_search_daily_limit",
  label: "Per-user daily web search limit",
  unit: "per day",
};

/** The shared wording on this page. */
const textFields: TextField[] = [
  {
    key: "data_deleted_reply",
    label: "“Data deleted” reply",
  },
  {
    key: "check_in_fewer_message",
    label: "“Would you like fewer?” message",
  },
  {
    key: "daily_limit_reply",
    label: "Limit-reached reply",
  },
  {
    key: "onboarding_unfinished_reply",
    label: "“Finish onboarding first” reply",
  },
  {
    key: "photo_not_viewed_note",
    label: "“Didn’t come through” note",
  },
  {
    key: "photo_viewing_off_note",
    label: "“Photo Viewing off” note",
  },
];

/**
 * Says whether a field is an on/off switch rather than a number.
 *
 * @param field - The field.
 * @returns True for a switch.
 */
function isSwitchField(field: NumberField | SwitchField): field is SwitchField {
  return "isSwitch" in field;
}

const sectionFields = fieldSections.flatMap((section) => section.fields);

const numberKeys = [
  ...sectionFields
    .filter((field) => !isSwitchField(field))
    .map((field) => field.key),
  webSearchLimitField.key,
];

const switchKeys = sectionFields
  .filter(isSwitchField)
  .map((field) => field.key);

const allKeys = [
  ...numberKeys,
  ...switchKeys,
  ...textFields.map((field) => field.key),
  ...wordListKeys,
  ...lineListKeys,
];

/** Every setting group on this page, each one folding card, in order. */
const settingGroups: {
  heading: string;
  fields: (NumberField | SwitchField)[];
  editors: TextField[];
}[] = [
  ...fieldSections.map((section) => ({
    heading: section.heading,
    fields: section.fields,
    editors: section.editors ?? [],
  })),
  { heading: "Web search", fields: [webSearchLimitField], editors: [] },
  {
    heading: "Wording",
    fields: [],
    editors: [...textFields, replyFailedMessagesField],
  },
];

const wholeNumber = /^-?\d+$/;

/**
 * Names the saved setting a field belongs to: each Check-in gap field
 * belongs to the one Check-in gaps setting.
 *
 * @param key - The field's key.
 * @returns The setting's key.
 */
function settingKeyFor(key: string): string {
  return checkInGapKeys.includes(key) ? checkInGapsKey : key;
}

/**
 * Reads one field's saved value as text; a Check-in gap field reads its
 * frequency's hours.
 *
 * @param settings - The saved settings.
 * @param key - The field's key.
 * @returns The value as text, or "" if it is missing.
 */
function savedText(settings: AdminSettings, key: string): string {
  const value = settings[key]?.value;
  if (Array.isArray(value)) {
    return value.join(lineListKeys.includes(key) ? "\n" : ", ");
  }
  if (typeof value === "boolean") {
    return String(value);
  }
  const gapField = checkInGapFields.find((field) => field.key === key);
  if (!gapField) {
    return textSetting(settings, key);
  }
  const gaps = settings[checkInGapsKey]?.value;
  const hours =
    typeof gaps === "object" && !Array.isArray(gaps)
      ? gaps[gapField.frequency]
      : undefined;
  return hours === undefined ? "" : String(hours);
}

/**
 * Builds the form's starting values from the saved settings.
 *
 * @param settings - The saved settings.
 * @returns Each field's value as typed text.
 */
function savedDrafts(settings: AdminSettings): Record<string, string> {
  return Object.fromEntries(
    allKeys.map((key) => [key, savedText(settings, key)]),
  );
}

/**
 * Turns a field's typed text into the value the backend keeps.
 *
 * @param key - The setting's key.
 * @param value - The typed text.
 * @returns A number, on or off, or the text itself.
 */
function settingValue(key: string, value: string): SettingValue {
  if (wordListKeys.includes(key)) {
    return wordList(value);
  }
  if (lineListKeys.includes(key)) {
    return lineList(value);
  }
  if (switchKeys.includes(key)) {
    return value === "true";
  }
  return numberKeys.includes(key) ? Number(value) : value;
}

/**
 * Splits comma-separated words into a list, leaving out blank ones.
 *
 * @param value - The typed text, e.g. "and, ok so".
 * @returns The words, trimmed.
 */
function wordList(value: string): string[] {
  return value
    .split(",")
    .map((word) => word.trim())
    .filter((word) => word !== "");
}

/**
 * Splits text into one item per line, leaving out blank lines.
 *
 * @param value - The typed text, one item per line.
 * @returns The lines, trimmed.
 */
function lineList(value: string): string[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
}

/**
 * The admin Platform settings page's form: timings, Check-in gaps, message
 * retention, web search and shared wording, in the form template's field
 * rows and editors, saved together with one save bar. Each setting group is
 * a folding card, as on the card-list template; the first starts open, and
 * a group with unsaved edits says so while folded.
 *
 * @returns The form, or a loading block or error with Try again.
 */
export function PlatformSettingsForm() {
  const settingsQuery = useAdminSettings();
  const saveSettings = useSaveAdminSettings();
  const [drafts, setDrafts] = useState<Record<string, string> | null>(null);
  const settings = settingsQuery.data;

  if (!settings) {
    if (settingsQuery.isError) {
      return (
        <LoadFailed
          title="Couldn’t load platform settings"
          body="The platform keeps running on the last saved values."
          onRetry={() => void settingsQuery.refetch()}
        />
      );
    }
    return <LoadingPanel shape="card" label="Loading settings" />;
  }

  const saved = savedDrafts(settings);
  const values = drafts ?? saved;
  const changedKeys = allKeys.filter((key) => values[key] !== saved[key]);
  const isValid =
    numberKeys.every((key) => wholeNumber.test(values[key] ?? "")) &&
    textFields.every((field) => (values[field.key] ?? "").trim() !== "") &&
    wordListKeys.every((key) => wordList(values[key] ?? "").length > 0) &&
    lineListKeys.every((key) => lineList(values[key] ?? "").length > 0);
  const isDirty = changedKeys.length > 0;

  function hintFor(key: string, loadedSettings: AdminSettings): string {
    return loadedSettings[settingKeyFor(key)]?.hint ?? "";
  }

  function numberRow(field: NumberField, loadedSettings: AdminSettings) {
    const noteId = `${field.key}-note`;
    return (
      <FieldRow
        key={field.key}
        title={field.label}
        caption={hintFor(field.key, loadedSettings)}
        htmlFor={field.key}
        note={
          field.note ? (
            <div id={noteId} className="text-[12px] text-soft">
              {field.note}
            </div>
          ) : null
        }
      >
        <FieldNumber
          id={field.key}
          value={values[field.key] ?? ""}
          unit={field.unit}
          describedById={field.note ? noteId : undefined}
          onChange={(value) => edit(field.key, value)}
        />
      </FieldRow>
    );
  }

  function switchRow(field: SwitchField, loadedSettings: AdminSettings) {
    return (
      <FieldRow
        key={field.key}
        title={field.label}
        caption={hintFor(field.key, loadedSettings)}
      >
        <Switch
          label={field.label}
          checked={values[field.key] === "true"}
          onChange={(isOn) => edit(field.key, String(isOn))}
        />
      </FieldRow>
    );
  }

  function textEditor(field: TextField, loadedSettings: AdminSettings) {
    const hintId = `${field.key}-hint`;
    return (
      <div key={field.key} className="flex flex-col gap-3">
        <EditorLabel
          label={field.label}
          hint={hintFor(field.key, loadedSettings)}
          hintId={hintId}
        />
        <FormEditor
          label={field.label}
          size="short"
          describedById={hintId}
          caption={lastSavedNote(loadedSettings, [field.key])}
          value={values[field.key] ?? ""}
          onChange={(value) => edit(field.key, value)}
        />
      </div>
    );
  }

  function groupCard(
    group: (typeof settingGroups)[number],
    loadedSettings: AdminSettings,
    isOpen: boolean,
    onToggle: () => void,
  ) {
    const groupKeys = [...group.fields, ...group.editors].map(
      (field) => field.key,
    );
    return (
      <FoldingCard
        key={group.heading}
        title={group.heading}
        summary={[...group.fields, ...group.editors]
          .map((field) => field.label)
          .join(", ")}
        isDirty={groupKeys.some((key) => changedKeys.includes(key))}
        isOpen={isOpen}
        onToggle={onToggle}
      >
        {group.fields.length > 0 ? (
          <FieldRows
            footnote={lastSavedNote(
              loadedSettings,
              group.fields.map((field) => settingKeyFor(field.key)),
            )}
          >
            {group.fields.map((field) =>
              isSwitchField(field)
                ? switchRow(field, loadedSettings)
                : numberRow(field, loadedSettings),
            )}
          </FieldRows>
        ) : null}
        {group.editors.map((field) => textEditor(field, loadedSettings))}
      </FoldingCard>
    );
  }

  function edit(key: string, value: string) {
    setDrafts({ ...values, [key]: value });
    saveSettings.reset();
  }

  function saveChanges() {
    const changes: Record<string, SettingValue> = Object.fromEntries(
      changedKeys
        .filter((key) => !checkInGapKeys.includes(key))
        .map((key) => [key, settingValue(key, values[key] ?? "")]),
    );
    if (changedKeys.some((key) => checkInGapKeys.includes(key))) {
      changes[checkInGapsKey] = Object.fromEntries(
        checkInGapFields.map((field) => [
          field.frequency,
          Number(values[field.key] ?? ""),
        ]),
      );
    }
    saveSettings.mutate(changes, { onSuccess: () => setDrafts(null) });
  }

  return (
    <>
      <CardList
        items={settingGroups.map((group) => ({ id: group.heading, group }))}
        count={
          <CardCount
            count={settingGroups.length}
            words={settingGroups.length === 1 ? "group" : "groups"}
          />
        }
        renderCard={({ group }, _index, folding) =>
          groupCard(group, settings, folding.isOpen, folding.onToggle)
        }
      />

      <SaveBar
        placement="alone"
        sticky
        isDirty={isDirty}
        isSaving={saveSettings.isPending}
        failedMessage={saveFailedMessage(
          saveSettings.error,
          "Couldn’t save. The platform keeps running on the last saved values.",
        )}
        canSave={isDirty && isValid}
        saveLabel="Save settings"
        onDiscard={() => {
          setDrafts(null);
          saveSettings.reset();
        }}
        onSave={saveChanges}
      />
      {saveSettings.isSuccess ? <SavedNote>Saved.</SavedNote> : null}
    </>
  );
}
