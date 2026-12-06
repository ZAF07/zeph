import type {
  ApiClient,
  DaySummary,
  LifeMapArea,
  LifeThread,
  Pattern,
  MemoryGroup,
  SharedPhoto,
  UserPortrait,
} from "@/lib/api-client";

/** Alex's Memory Items, as drawn in `Memories--tab-facts.html`. */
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

/** Alex's User Portrait, as drawn in `Memories.html` and `M-Memories.html`. */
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

/**
 * A life area of Alex's Life Map that Zeph knows nothing about yet.
 *
 * @param area - The life area's key.
 * @param name - Its name.
 * @param description - What belongs in it.
 * @returns The life area with nothing known.
 */
function unknownArea(
  area: LifeMapArea["area"],
  name: string,
  description: string,
): LifeMapArea {
  return { area, name, description, known: null, updated_at: null };
}

/** Alex's Life Map, as drawn in `Memories.html` and `M-Memories.html`. */
const lifeMap: LifeMapArea[] = [
  {
    area: "work",
    name: "Work and career",
    description:
      "Their job or studies, the people there and where they want it to go.",
    known:
      "Started a new job a few weeks ago and has been running on autopilot since. Prepared carefully for his performance review, and it went better than feared.",
    updated_at: "2026-11-12T22:00:00+08:00",
  },
  {
    area: "family",
    name: "Family",
    description:
      "Parents, siblings, children and other relatives, and how they get on.",
    known: "Wants more patience with his father.",
    updated_at: "2026-11-02T20:00:00+08:00",
  },
  unknownArea(
    "partner",
    "Partner",
    "Their partner or love life: who, how it is going and what they want.",
  ),
  unknownArea(
    "friends",
    "Friends",
    "Their friends and social life, and who they lean on.",
  ),
  unknownArea(
    "health",
    "Health",
    "Body and mind: conditions, sleep, food, exercise and how they cope.",
  ),
  unknownArea(
    "money",
    "Money",
    "How they stand with money: income, worries, debts and savings.",
  ),
  unknownArea(
    "home",
    "Home",
    "Where and with whom they live, pets included, and how home feels.",
  ),
  unknownArea(
    "interests",
    "Interests",
    "What they do for fun and what they are into.",
  ),
  {
    area: "goals",
    name: "Goals and ambitions",
    description: "What they are working toward and want their life to become.",
    known:
      "Wants to rest without feeling he is falling behind. Weighing whether to move into a van and travel for a while, and whether that would be a choice or an escape.",
    updated_at: "2026-11-12T22:00:00+08:00",
  },
  unknownArea(
    "values",
    "Values",
    "What matters most to them and what they believe about living well.",
  ),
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
  listLifeMap: async () => lifeMap,
  listLifeThreads: async () => lifeThreads,
  listPatterns: async () => patterns,
  listDaySummaries: async () => summaries,
  listSharedPhotos: async () => sharedPhotos,
  getSharedPhotoImage: () => new Promise<Blob>(() => {}),
};
