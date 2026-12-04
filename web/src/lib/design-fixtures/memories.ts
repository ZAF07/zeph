import type {
  ApiClient,
  DaySummary,
  LifeThread,
  Pattern,
  MemoryGroup,
  MoveOutcome,
  SharedPhoto,
  UserPortrait,
} from "@/lib/api-client";

/** Alex's Memory Items, as drawn in `Memories.html` and `M-Memories.html`. */
const memoryGroups: MemoryGroup[] = [
  {
    category: "Goals",
    items: [
      {
        id: "design-memory-goal-1",
        content: "Rest without feeling I am falling behind",
        source: "conversation",
        created_at: "2026-11-12T21:00:00+08:00",
        updated_at: "2026-11-12T21:00:00+08:00",
      },
      {
        id: "design-memory-goal-2",
        content: "Decide about travelling in a van for a while",
        source: "conversation",
        created_at: "2026-11-09T20:00:00+08:00",
        updated_at: "2026-11-09T20:00:00+08:00",
      },
    ],
  },
  {
    category: "Relationships",
    items: [
      {
        id: "design-memory-relationship-1",
        content: "Wants more patience with his father",
        source: "conversation",
        created_at: "2026-11-02T20:00:00+08:00",
        updated_at: "2026-11-02T20:00:00+08:00",
      },
    ],
  },
  {
    category: "Challenges",
    items: [
      {
        id: "design-memory-challenge-1",
        content: "Afraid that resting means losing ground",
        source: "conversation",
        created_at: "2026-11-12T21:00:00+08:00",
        updated_at: "2026-11-12T21:00:00+08:00",
      },
      {
        id: "design-memory-challenge-2",
        content: "Has been running on autopilot since starting a new job",
        source: "onboarding",
        created_at: "2026-10-28T20:00:00+08:00",
        updated_at: "2026-10-28T20:00:00+08:00",
      },
    ],
  },
];

/** Alex's User Portrait, as drawn in `Memories--tab-about.html`. */
const portrait: UserPortrait = {
  text: "Alex works hard and measures himself by momentum, which makes rest feel like a risk. He is weighing a bigger change and wants to be sure it is a choice and not an escape. He responds well to direct questions.",
  updated_at: "2026-11-12T22:00:00+08:00",
};

/** Alex's Life Threads, as drawn in `Memories--tab-threads.html`. */
const lifeThreads: LifeThread[] = [
  {
    id: "design-thread-1",
    title: "The van idea",
    story:
      "Thinking about moving into a van and travelling for a while. Excited, and unsure whether it is an escape.",
    is_open: true,
    updated_at: "2026-11-12T22:00:00+08:00",
  },
  {
    id: "design-thread-2",
    title: "Performance review",
    story: "Prepared carefully and it went better than feared.",
    is_open: false,
    updated_at: "2026-11-07T20:00:00+08:00",
  },
];

/** Alex's Patterns, as drawn in `Memories--tab-patterns.html`. */
const patterns: Pattern[] = [
  {
    id: "design-pattern-1",
    name: "Rest has to be earned",
    description:
      "Treats rest as something to be earned, and feels he is falling behind whenever he stops.",
    situation: "Taking time off or slowing down",
    response: "Feels guilty and lists what he should be doing instead",
    status: "established",
  },
  {
    id: "design-pattern-2",
    name: "Naming the worst first",
    description: "Says what could go wrong with a plan before anyone else can.",
    situation: "Sharing a plan with someone close",
    response: "Starts with what could go wrong",
    status: "emerging",
  },
  {
    id: "design-pattern-3",
    name: "Keeping disagreements small",
    description:
      "Goes along with things to keep the peace, even when they matter to him.",
    situation: "Asked for something he would rather not do",
    response: "Says yes before he has decided",
    status: "faded",
  },
];

/** Alex's Move Outcomes, as drawn in `Memories--tab-helps.html`. */
const moveOutcomes: MoveOutcome[] = [
  {
    id: "design-outcome-1",
    move: "Ask a question",
    role: "lead",
    situation: "Worried about a review the day before",
    feeling: "Anxious, restless",
    result: "helped",
    why: "Separating what he controls from what he doesn't calmed him down",
    made_at: "2026-11-11T20:00:00+08:00",
  },
];

/** Alex's Day Summaries, as drawn in `Memories--tab-summaries.html`. */
const summaries: DaySummary[] = [
  {
    id: "design-summary-1",
    summary:
      "Talked about being tired but afraid to slow down. Traced the fear to self-trust more than productivity.",
    mood: "Tired, thoughtful",
    offered: "A question about what rest would look like as part of progress",
    day: "2026-11-12",
    written_at: "2026-11-12T22:00:00+08:00",
  },
];

/** Alex's Shared Photos, as drawn in `Memories--tab-photos.html`. */
const sharedPhotos: SharedPhoto[] = [
  {
    id: "design-photo-1",
    description: "A camper van parked beside a lake at dusk.",
    note: "Kept because it shows the kind of life he is thinking about.",
    caption: "",
    sent_at: "2026-11-09T19:00:00+08:00",
  },
];

/**
 * Design fixtures for the Memories reference pages. Values come only from
 * those reference files. Only the issue building this area fills it. The
 * reference draws the photo as its dashed "Photo" box, so the photo's
 * image never finishes loading.
 */
export const memoriesFixtures: Partial<ApiClient> = {
  listMemoryGroups: async () => memoryGroups,
  getUserPortrait: async () => portrait,
  listLifeThreads: async () => lifeThreads,
  listPatterns: async () => patterns,
  listMoveOutcomes: async () => moveOutcomes,
  listDaySummaries: async () => summaries,
  listSharedPhotos: async () => sharedPhotos,
  getSharedPhotoImage: () => new Promise<Blob>(() => {}),
};
