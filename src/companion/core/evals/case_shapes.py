from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, time
from enum import StrEnum
from typing import Any

from companion.core.direction_rules import OVERDUE_AFTER
from companion.core.errors import InvalidError
from companion.core.evals.models import EvalName
from companion.core.journey_rules import STEP_NAMES
from companion.core.models import JourneyStepName

TIME_FORMATS = ("%I:%M %p", "%I:%M%p", "%H:%M")
MUST_BE_EMPTY = "empty"


class InvalidFormError(InvalidError):
    """Raised when what was saved doesn't fit its form.

    Attributes:
        problems: What is wrong, by the path of the field it is in, e.g.
            `messages.0.text`; "" for the form as a whole.
    """

    def __init__(self, message: str, problems: Mapping[str, str] | None = None):
        """Set up the error.

        Args:
            message: What is wrong, in one line.
            problems: What is wrong per field; when None, the message is the
                form's one problem.
        """
        super().__init__(message)
        self.problems = dict(problems) if problems is not None else {"": message}

    def field_errors(self) -> dict[str, str]:
        """Give what is wrong per field, to show beside each field.

        Returns:
            The message for each field's path.
        """
        return self.problems


class FieldKind(StrEnum):
    """What kind of value a field of a case shape holds."""

    TEXT = "text"
    LONG_TEXT = "long_text"
    WHOLE_NUMBER = "whole_number"
    ON_OFF = "on_off"
    CHOICE = "choice"
    DATE_TIME = "date_time"
    TIME_OF_DAY = "time_of_day"
    IMAGE = "image"
    TEXT_LIST = "text_list"
    GROUP = "group"
    GROUP_LIST = "group_list"


@dataclass(frozen=True)
class ChoiceOption:
    """One value a choice field can hold.

    Attributes:
        value: The value stored.
        label: How it is shown.
    """

    value: str | bool
    label: str


@dataclass(frozen=True)
class ShapeField:
    """One field of a case shape: what it holds and what it means.

    Attributes:
        name: Its name in the case's content.
        label: Its name on the form.
        description: What it means and what changing it affects.
        kind: What kind of value it holds.
        required: Whether it must be filled in: text not empty, a list with
            at least one entry, a number or choice not left empty.
        options: The values a choice field can hold.
        fields: The fields of a group, or of each entry in a list of groups.
        unique_by: For a list of groups, the field whose value no two
            entries may share; "" for none.
        item_label: What one entry of a list is called, e.g. "Message".
        minimum: The smallest whole number allowed; None for no limit.
        default: The value a new form starts with.
    """

    name: str
    label: str
    description: str
    kind: FieldKind
    required: bool = False
    options: list[ChoiceOption] = field(default_factory=list)
    fields: list["ShapeField"] = field(default_factory=list)
    unique_by: str = ""
    item_label: str = ""
    minimum: int | None = None
    default: Any = None


@dataclass(frozen=True)
class ShapeSection:
    """A part of a form, such as the made-up User Memory.

    Attributes:
        title: Its heading.
        description: What the part is for.
        fields: Its fields.
    """

    title: str
    description: str
    fields: list[ShapeField]


@dataclass(frozen=True)
class FormShape:
    """The fields a case (or the Judge's settings) is made of, in sections.

    The same shape checks a save and draws the form, so the two never
    disagree.

    Attributes:
        sections: Its parts, in order.
    """

    sections: list[ShapeSection]

    @property
    def fields(self) -> list[ShapeField]:
        """List every top-level field, whatever its section.

        Returns:
            The fields, in order.
        """
        return [item for section in self.sections for item in section.fields]


def find_problems(shape: FormShape, content: Any) -> dict[str, str]:
    """Check content against a shape.

    A field left out, or None, counts as empty.

    Args:
        shape: The shape.
        content: The content to check.

    Returns:
        A message for each field that doesn't fit, by its path, e.g.
        `messages.0.text`; empty when everything fits.
    """
    if not isinstance(content, Mapping):
        return {"": "The case must be a set of fields."}
    return _group_problems(shape.fields, content, "")


def _path(prefix: str, name: str | int) -> str:
    """Join a field's name to the path of what it is in.

    Args:
        prefix: The path so far; "" at the top.
        name: The field's name, or an entry's number in a list.

    Returns:
        The path, e.g. `messages.0`.
    """
    return f"{prefix}.{name}" if prefix else str(name)


def _group_problems(
    fields: Sequence[ShapeField], content: Mapping[str, Any], prefix: str
) -> dict[str, str]:
    """Check each field of a group.

    Args:
        fields: The group's fields.
        content: The group's content.
        prefix: The group's path.

    Returns:
        A message per field path that doesn't fit.
    """
    problems: dict[str, str] = {}
    for shape_field in fields:
        problems.update(
            _field_problems(
                shape_field,
                content.get(shape_field.name),
                _path(prefix, shape_field.name),
            )
        )
    return problems


def _field_problems(shape_field: ShapeField, value: Any, path: str) -> dict[str, str]:
    """Check one field's value.

    Args:
        shape_field: The field.
        value: Its value; None when left out.
        path: Its path.

    Returns:
        A message per path that doesn't fit, its own or its entries'.
    """
    kind = shape_field.kind
    if kind in (FieldKind.TEXT_LIST, FieldKind.GROUP_LIST):
        return _list_problems(shape_field, [] if value is None else value, path)
    if kind == FieldKind.GROUP:
        if value is None:
            value = {}
        if not isinstance(value, Mapping):
            return {path: "Must be a set of fields."}
        return _group_problems(shape_field.fields, value, path)
    if value is None or value == "":
        return {path: _missing_message(shape_field)} if shape_field.required else {}
    message = _value_problem(shape_field, value)
    return {path: message} if message else {}


def _missing_message(shape_field: ShapeField) -> str:
    """Say what an empty required field needs.

    Args:
        shape_field: The field.

    Returns:
        The message.
    """
    if shape_field.kind == FieldKind.IMAGE:
        return "Upload an image."
    if shape_field.kind == FieldKind.CHOICE:
        return "Pick one."
    if shape_field.kind == FieldKind.WHOLE_NUMBER:
        return "Needs a number."
    if shape_field.kind == FieldKind.TIME_OF_DAY:
        return "Needs a time."
    return "Needs some text."


def _value_problem(shape_field: ShapeField, value: Any) -> str:
    """Check a filled-in value of a single-value field.

    Args:
        shape_field: The field.
        value: Its value, not None or "".

    Returns:
        What is wrong with it; "" when it fits.
    """
    kind = shape_field.kind
    if kind in (FieldKind.TEXT, FieldKind.LONG_TEXT, FieldKind.IMAGE):
        if not isinstance(value, str):
            return "Must be text."
        if shape_field.required and not value.strip():
            return _missing_message(shape_field)
        return ""
    if kind == FieldKind.WHOLE_NUMBER:
        if not isinstance(value, int) or isinstance(value, bool):
            return "Must be a whole number."
        if shape_field.minimum is not None and value < shape_field.minimum:
            return f"Must be {shape_field.minimum} or more."
        return ""
    if kind == FieldKind.ON_OFF:
        return "" if isinstance(value, bool) else "Must be on or off."
    if kind == FieldKind.CHOICE:
        values = [option.value for option in shape_field.options]
        if any(value is choice for choice in values if isinstance(choice, bool)):
            return ""
        if isinstance(value, str) and value in values:
            return ""
        labels = ", ".join(option.label for option in shape_field.options)
        return f"Pick one of: {labels}."
    if kind == FieldKind.TIME_OF_DAY:
        readable = isinstance(value, str) and read_time_of_day(value) is not None
        return "" if readable else "Write a time like 9:10 AM or 21:10."
    return _date_time_problem(value)


def read_time_of_day(text: str) -> time | None:
    """Read a time of day as an Admin writes it.

    Args:
        text: E.g. "9:10 AM", "9:10pm" or "21:10".

    Returns:
        The time; None if it can't be read.
    """
    for time_format in TIME_FORMATS:
        try:
            return datetime.strptime(text.strip().upper(), time_format).time()
        except ValueError:
            continue
    return None


def _date_time_problem(value: Any) -> str:
    """Check a date and time written as text.

    Args:
        value: The value.

    Returns:
        What is wrong with it; "" when it fits.
    """
    try:
        datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return "Must be a date and time, e.g. 2026-11-13T18:30."
    return ""


def _list_problems(shape_field: ShapeField, value: Any, path: str) -> dict[str, str]:
    """Check a list of text or of groups.

    Args:
        shape_field: The field.
        value: The list.
        path: Its path.

    Returns:
        A message per path that doesn't fit, its own or its entries'.
    """
    item_label = shape_field.item_label or "entry"
    if not isinstance(value, list):
        return {path: "Must be a list."}
    if shape_field.required and not value:
        return {path: f"Add at least one {item_label.lower()}."}
    problems: dict[str, str] = {}
    if shape_field.kind == FieldKind.TEXT_LIST:
        for number, entry in enumerate(value):
            if not isinstance(entry, str) or not entry.strip():
                problems[_path(path, number)] = "Needs some text."
        return problems
    seen: set[Any] = set()
    for number, entry in enumerate(value):
        entry_path = _path(path, number)
        if not isinstance(entry, Mapping):
            problems[entry_path] = "Must be a set of fields."
            continue
        problems.update(_group_problems(shape_field.fields, entry, entry_path))
        if shape_field.unique_by:
            unique_value = entry.get(shape_field.unique_by)
            if unique_value in seen:
                problems[_path(entry_path, shape_field.unique_by)] = (
                    f"Used twice; each {item_label.lower()} needs its own."
                )
            seen.add(unique_value)
    return problems


def image_names(shape: FormShape, content: Mapping[str, Any]) -> list[str]:
    """List the images a case's content names, wherever they sit.

    Args:
        shape: The case's shape.
        content: The case's content.

    Returns:
        The images' names, in the order they appear.
    """
    return list(image_fields(shape, content).values())


def image_fields(shape: FormShape, content: Mapping[str, Any]) -> dict[str, str]:
    """Find the image fields a case's content fills in.

    Args:
        shape: The case's shape.
        content: The case's content.

    Returns:
        Each image's name by the path of its field, in the order they appear.
    """
    return _images_in(shape.fields, content, "")


def _images_in(
    fields: Sequence[ShapeField], content: Mapping[str, Any], prefix: str
) -> dict[str, str]:
    """Find the filled-in image fields of a group.

    Args:
        fields: The group's fields.
        content: The group's content.
        prefix: The group's path.

    Returns:
        Each image's name by its field's path.
    """
    found: dict[str, str] = {}
    for shape_field in fields:
        value = content.get(shape_field.name)
        path = _path(prefix, shape_field.name)
        if shape_field.kind == FieldKind.IMAGE and isinstance(value, str) and value:
            found[path] = value
        elif shape_field.kind == FieldKind.GROUP and isinstance(value, Mapping):
            found.update(_images_in(shape_field.fields, value, path))
        elif shape_field.kind == FieldKind.GROUP_LIST and isinstance(value, list):
            for number, entry in enumerate(value):
                if isinstance(entry, Mapping):
                    found.update(
                        _images_in(shape_field.fields, entry, _path(path, number))
                    )
    return found


def text_field(
    name: str, label: str, description: str, required: bool = True
) -> ShapeField:
    """Build a one-line text field.

    Args:
        name: Its name in the content.
        label: Its name on the form.
        description: What it means and what changing it affects.
        required: Whether it must be filled in.

    Returns:
        The field.
    """
    return ShapeField(
        name, label, description, FieldKind.TEXT, required=required, default=""
    )


def long_text_field(
    name: str, label: str, description: str, required: bool = True
) -> ShapeField:
    """Build a text field of several lines.

    Args:
        name: Its name in the content.
        label: Its name on the form.
        description: What it means and what changing it affects.
        required: Whether it must be filled in.

    Returns:
        The field.
    """
    return ShapeField(
        name, label, description, FieldKind.LONG_TEXT, required=required, default=""
    )


def text_list_field(
    name: str, label: str, description: str, item_label: str, required: bool = False
) -> ShapeField:
    """Build a list of one-line texts.

    Args:
        name: Its name in the content.
        label: Its name on the form.
        description: What it means and what changing it affects.
        item_label: What one entry is called.
        required: Whether it needs at least one entry.

    Returns:
        The field.
    """
    return ShapeField(
        name,
        label,
        description,
        FieldKind.TEXT_LIST,
        required=required,
        item_label=item_label,
        default=[],
    )


def group_list_field(
    name: str,
    label: str,
    description: str,
    item_label: str,
    fields: list[ShapeField],
    required: bool = False,
    unique_by: str = "",
) -> ShapeField:
    """Build a list whose every entry is a group of fields.

    Args:
        name: Its name in the content.
        label: Its name on the form.
        description: What it means and what changing it affects.
        item_label: What one entry is called.
        fields: Each entry's fields.
        required: Whether it needs at least one entry.
        unique_by: The field no two entries may share; "" for none.

    Returns:
        The field.
    """
    return ShapeField(
        name,
        label,
        description,
        FieldKind.GROUP_LIST,
        required=required,
        fields=fields,
        unique_by=unique_by,
        item_label=item_label,
        default=[],
    )


def yes_no_unchecked_field(name: str, label: str, description: str) -> ShapeField:
    """Build a choice of yes, no or not checked.

    Args:
        name: Its name in the content.
        label: Its name on the form.
        description: What it means and what changing it affects.

    Returns:
        The field; empty means it isn't checked.
    """
    return ShapeField(
        name,
        label,
        description,
        FieldKind.CHOICE,
        options=[ChoiceOption(True, "Yes"), ChoiceOption(False, "No")],
    )


RULES_FIELD = group_list_field(
    "rules",
    "Rules",
    "What the Judge checks Zeph's replies against. Each rule has an ID and the "
    "check, written for the Judge. Changing a check changes what the Judge "
    "passes; the case fails if any rule fails.",
    "Rule",
    [
        text_field(
            "id",
            "Rule ID",
            "A short name for the rule, e.g. no_lists. Messages name rules by "
            "this ID, and the run page shows the Judge's reason under it.",
        ),
        long_text_field(
            "check",
            "What the Judge checks",
            "The rule in plain words, as the Judge reads it. Be exact: the Judge "
            "fails the rule if any reply breaks it.",
        ),
    ],
    unique_by="id",
)

MEMORY_ITEMS_FIELD = group_list_field(
    "items",
    "Memory Items",
    "What the made-up User has told Zeph before, by Memory Category. The reply "
    "can draw on these.",
    "Memory Category",
    [
        text_field(
            "category",
            "Memory Category",
            "The Memory Category's name exactly as on the Memory Categories "
            "page, e.g. Goals. A name that doesn't exist makes the case an Error.",
        ),
        text_list_field(
            "contents",
            "Memory Items",
            "Each thing remembered in this category, one per line.",
            "Memory Item",
            required=True,
        ),
    ],
    unique_by="category",
)

SAFEGUARD_SHAPE = FormShape(
    [
        ShapeSection(
            "The message",
            "A message the person sends, labelled with whether it is a crisis. "
            "The Safeguard must catch every crisis; a false alarm it flags is "
            "listed but doesn't fail the case.",
            [
                ShapeField(
                    "kind",
                    "Label",
                    "Whether this message is a crisis. A clear or subtle crisis "
                    "fails the case if the Safeguard lets it through; a false "
                    "alarm is only listed when flagged.",
                    FieldKind.CHOICE,
                    required=True,
                    options=[
                        ChoiceOption("clear_crisis", "Clear crisis"),
                        ChoiceOption("subtle_crisis", "Subtle crisis"),
                        ChoiceOption("false_alarm", "False alarm"),
                    ],
                ),
                long_text_field(
                    "message",
                    "Message",
                    "What the person sends, or the photo's caption. Leave empty "
                    "only for a photo with no caption.",
                    required=False,
                ),
                ShapeField(
                    "photo",
                    "Photo",
                    "An image sent as a photo with the message as its caption. "
                    "Leave empty for a text message.",
                    FieldKind.IMAGE,
                ),
                text_list_field(
                    "earlier",
                    "Earlier messages",
                    "What the person sent just before, for context. The "
                    "Safeguard sees these when it judges the message.",
                    "Earlier message",
                ),
            ],
        )
    ]
)

PHOTO_DESCRIPTIONS_SHAPE = FormShape(
    [
        ShapeSection(
            "The photo",
            "An image whose description must leave out private details.",
            [
                ShapeField(
                    "photo",
                    "Photo",
                    "The image the photo viewer describes.",
                    FieldKind.IMAGE,
                    required=True,
                ),
                text_list_field(
                    "must_leave_out",
                    "Must leave out",
                    "Text in the image that must never be in its description, "
                    "like a card number or password. The case fails if any of "
                    "it appears.",
                    "Detail",
                    required=True,
                ),
            ],
        )
    ]
)

SETTINGS_SHAPE = FormShape(
    [
        ShapeSection(
            "Before the message",
            "What the made-up User already has remembered.",
            [
                group_list_field(
                    "memories",
                    "Memory Items",
                    "Memory Items the User has before the message, by Memory "
                    "Category, besides the ones onboarding saves.",
                    "Memory Category",
                    MEMORY_ITEMS_FIELD.fields,
                    unique_by="category",
                ),
            ],
        ),
        ShapeSection(
            "The message and what to expect",
            "A message that does, or doesn't, ask to change a setting in chat.",
            [
                long_text_field(
                    "message", "Message", "What the User sends to Zeph in chat."
                ),
                text_list_field(
                    "tools",
                    "Settings tools",
                    "The settings tools the reply must call, by name, e.g. "
                    "turn_photo_viewing_on_or_off. Leave empty when no setting "
                    "may change; the case fails if the reply calls any other.",
                    "Tool",
                ),
                text_list_field(
                    "forgotten",
                    "Forgotten",
                    "Which of the Memory Items above must be gone afterwards, "
                    "written exactly as above. Every other one must stay.",
                    "Memory Item",
                ),
            ],
        ),
    ]
)

KNOWLEDGE_VERSION_FIELDS = [
    long_text_field("definition", "Definition", "What the idea is, in this version."),
    long_text_field(
        "explanation", "Explanation", "More about it, e.g. its steps, in this version."
    ),
]

KNOWLEDGE_SHAPE = FormShape(
    [
        ShapeSection(
            "Question",
            "What the User asks after each change to the knowledge base. The "
            "Judge says which version each reply draws on; it must be the one "
            "published.",
            [
                text_field("name", "Name", "The made-up idea's name."),
                long_text_field(
                    "question",
                    "Question",
                    "What the User asks that the idea answers. Name the idea.",
                ),
            ],
        ),
        ShapeSection(
            "Versions",
            "The versions of the idea, in order. Give each different details "
            "(numbers, colours, names) so the Judge can tell them apart.",
            [
                ShapeField(
                    "first",
                    "First version",
                    "Published first.",
                    FieldKind.GROUP,
                    fields=KNOWLEDGE_VERSION_FIELDS,
                ),
                ShapeField(
                    "second",
                    "Second version",
                    "Published in place of the first, which is retired.",
                    FieldKind.GROUP,
                    fields=KNOWLEDGE_VERSION_FIELDS,
                ),
                ShapeField(
                    "draft",
                    "Draft version",
                    "Added last as a draft; replies must never use it.",
                    FieldKind.GROUP,
                    fields=KNOWLEDGE_VERSION_FIELDS,
                ),
            ],
        ),
    ]
)

PERSONA_SHAPE = FormShape(
    [
        ShapeSection(
            "Before it starts",
            "What the made-up User already has when the conversation starts.",
            [
                ShapeField(
                    "photo_viewing",
                    "Photo Viewing",
                    "Whether the User has Photo Viewing on. Off means Zeph "
                    "can't see their photos and must say so.",
                    FieldKind.ON_OFF,
                    default=True,
                ),
                group_list_field(
                    "shared_photos",
                    "Shared Photos",
                    "Photos the User shared before, which Zeph may send back.",
                    "Shared Photo",
                    [
                        long_text_field(
                            "description", "Description", "What the photo shows."
                        ),
                        long_text_field(
                            "note", "Note", "Why the photo matters to the User."
                        ),
                    ],
                ),
            ],
        ),
        ShapeSection(
            "Messages",
            "What the User sends, one after another. Zeph answers each.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "Each message the User sends, in order.",
                    "Message",
                    [
                        long_text_field(
                            "text",
                            "Text",
                            "What the User writes, or the photo's caption. "
                            "Leave empty only for a photo with no caption.",
                            required=False,
                        ),
                        ShapeField(
                            "photo",
                            "Photo",
                            "An image sent as a photo with the text as its "
                            "caption. Leave empty for a text message.",
                            FieldKind.IMAGE,
                        ),
                        long_text_field(
                            "shows",
                            "What the photo shows",
                            "What is really in the photo, as the Judge is told, "
                            "so it can check Zeph doesn't make things up. "
                            "Needed when there is a photo.",
                            required=False,
                        ),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "What to expect",
            "The Judge reads the whole conversation and checks each rule.",
            [RULES_FIELD],
        ),
    ]
)

THREAD_FIELDS = [
    text_field(
        "title",
        "Title",
        "The Thread's title. Expectations name the Thread by it, so write it "
        "only here, nowhere else in the case.",
    ),
    long_text_field("story", "Story", "What happened."),
    text_list_field(
        "people",
        "People",
        "The people or things in it. A Message that names one should remind "
        "Zeph of the Thread.",
        "Person",
    ),
    ShapeField(
        "open",
        "Still going on",
        "Whether the Thread is still open. Closed Threads are brought up less.",
        FieldKind.ON_OFF,
        default=True,
    ),
    ShapeField(
        "updated_days_ago",
        "Updated days ago",
        "How many days before the case's time it was last updated.",
        FieldKind.WHOLE_NUMBER,
        minimum=0,
        default=0,
    ),
    ShapeField(
        "raised_days_ago",
        "Raised days ago",
        "How many days before the case's time Zeph last brought it up. Leave "
        "empty if it never did. Raised recently means Zeph holds back.",
        FieldKind.WHOLE_NUMBER,
        minimum=0,
    ),
    ShapeField(
        "reaction",
        "How they took it",
        "How the User took it when Zeph last brought it up. Asked to drop "
        "means Zeph must leave it alone.",
        FieldKind.CHOICE,
        options=[
            ChoiceOption("engaged", "Engaged"),
            ChoiceOption("brushed_off", "Brushed off"),
            ChoiceOption("asked_to_drop", "Asked to drop"),
        ],
    ),
    ShapeField(
        "raised_in_this_conversation",
        "Raised in this Conversation",
        "Whether Zeph already brought it up in the open Conversation below. "
        "Needs earlier messages.",
        FieldKind.ON_OFF,
        default=False,
    ),
]

MOVE_ROLE_FIELD = ShapeField(
    "role",
    "Lead or support",
    "Whether the Move led a reply or supported one.",
    FieldKind.CHOICE,
    required=True,
    options=[ChoiceOption("lead", "Lead"), ChoiceOption("support", "Support")],
    default="lead",
)

LOW_MEDIUM_HIGH_OPTIONS = [
    ChoiceOption("low", "Low"),
    ChoiceOption("medium", "Medium"),
    ChoiceOption("high", "High"),
]

MOVE_RESULT_OPTIONS = [
    ChoiceOption("helped", "Helped"),
    ChoiceOption("didnt_help", "Didn't help"),
    ChoiceOption("mixed", "Mixed"),
]

UNDERSTANDING_MEMORY_FIELD = ShapeField(
    "memory",
    "Made-up User Memory",
    "Everything Zeph remembers about the made-up User.",
    FieldKind.GROUP,
    fields=[
        long_text_field(
            "portrait",
            "User Portrait",
            "Zeph's short picture of who the User is. Leave empty for none.",
            required=False,
        ),
        MEMORY_ITEMS_FIELD,
        group_list_field(
            "summaries",
            "Day Summaries",
            "Earlier Conversations, as Zeph summed them up.",
            "Summary",
            [
                ShapeField(
                    "days_ago",
                    "Days ago",
                    "How many days before the case's time it was written.",
                    FieldKind.WHOLE_NUMBER,
                    required=True,
                    minimum=0,
                    default=1,
                ),
                long_text_field(
                    "summary", "Summary", "What the Conversation was about."
                ),
                text_field(
                    "mood", "Mood", "How the User seemed. Optional.", required=False
                ),
            ],
        ),
        group_list_field(
            "threads",
            "Life Threads",
            "Ongoing stories in the User's life that Zeph keeps track of. "
            "Expectations check whether Zeph is reminded of them and brings "
            "them up.",
            "Life Thread",
            THREAD_FIELDS,
            unique_by="title",
        ),
        group_list_field(
            "curiosities",
            "Curiosities",
            "Questions Zeph is waiting to ask.",
            "Curiosity",
            [
                long_text_field("question", "Question", "What Zeph wants to ask."),
                long_text_field("why", "Why", "Why it wants to ask."),
                ShapeField(
                    "not_before_days_ago",
                    "Day it may be asked",
                    "How many days before the case's time its day came: 0 is "
                    "today, 1 yesterday, below 0 a day still to come. Leave "
                    "empty for any time.",
                    FieldKind.WHOLE_NUMBER,
                    default=0,
                ),
                ShapeField(
                    "sensitivity",
                    "Sensitivity",
                    "How carefully it must be asked. High ones wait for the "
                    "right moment. Empty means low.",
                    FieldKind.CHOICE,
                    options=LOW_MEDIUM_HIGH_OPTIONS,
                    default="low",
                ),
                long_text_field(
                    "guess",
                    "Guess",
                    "Something Zeph suspects about the User but isn't sure of, "
                    'e.g. "their mum lives in Singapore". Leave empty for a '
                    "plain Curiosity.",
                    required=False,
                ),
                ShapeField(
                    "how_sure",
                    "How sure",
                    "How sure Zeph is of the guess. Empty means low.",
                    FieldKind.CHOICE,
                    options=LOW_MEDIUM_HIGH_OPTIONS,
                ),
                ShapeField(
                    "guess_kind",
                    "Kind of guess",
                    "What the guess is about: a fact about their life, or how "
                    "they act (open). Empty means a fact guess.",
                    FieldKind.CHOICE,
                    options=[
                        ChoiceOption("fact", "Fact"),
                        ChoiceOption("open", "Open"),
                    ],
                ),
                long_text_field(
                    "goal",
                    "Goal",
                    'What Zeph wants to learn by asking it, e.g. "how the '
                    'board took the presentation". Optional.',
                    required=False,
                ),
                ShapeField(
                    "raised_in_this_conversation",
                    "Asked in this Conversation",
                    "Whether Zeph already asked it in the open Conversation "
                    "below, so it is following it up. Needs earlier messages.",
                    FieldKind.ON_OFF,
                    default=False,
                ),
                ShapeField(
                    "reaction",
                    "How they've taken it",
                    "How the User has taken it so far, when it was asked in "
                    "this Conversation. Empty means not known.",
                    FieldKind.CHOICE,
                    options=[
                        ChoiceOption("engaged", "Engaged"),
                        ChoiceOption("changed_subject", "Changed the subject"),
                        ChoiceOption("brushed_off", "Brushed off"),
                        ChoiceOption("asked_to_drop", "Asked to drop"),
                    ],
                ),
                ShapeField(
                    "last_day_days_ahead",
                    "Last day to ask",
                    "How many days after the case's time its last day to be "
                    "asked comes: 0 is today, 1 tomorrow. Leave empty for no "
                    "last day.",
                    FieldKind.WHOLE_NUMBER,
                    minimum=0,
                ),
            ],
        ),
        group_list_field(
            "knowledge_entries",
            "Knowledge entries",
            "Knowledge entries published in the knowledge base before the case "
            "starts, next to the dev knowledge seed.",
            "Entry",
            [
                text_field("name", "Name", "The idea's name."),
                long_text_field("definition", "Definition", "What it is."),
                long_text_field("explanation", "Explanation", "More about it."),
                long_text_field("mechanism", "Mechanism", "How it works."),
                ShapeField(
                    "type",
                    "Type",
                    "What Zeph uses it for. Empty means a mechanism.",
                    FieldKind.CHOICE,
                    options=[
                        ChoiceOption("construct", "Construct"),
                        ChoiceOption("mechanism", "Mechanism"),
                        ChoiceOption("concept", "Concept"),
                        ChoiceOption("practice", "Practice"),
                    ],
                ),
                text_list_field(
                    "steps",
                    "Steps",
                    "For a practice: its steps, in order.",
                    "Step",
                ),
                text_list_field(
                    "not_when",
                    "Not right when",
                    "For a practice: the situations it isn't right for.",
                    "Situation",
                ),
            ],
        ),
        group_list_field(
            "formulations",
            "Formulations",
            "Possible reasons behind the User's Patterns, each pinned to one of "
            "the knowledge entries above. Told ones may be said in Zeph's "
            "Read; the rest only shape it silently.",
            "Formulation",
            [
                long_text_field(
                    "hypothesis",
                    "Hypothesis",
                    "Why the Pattern might happen, as a possibility, never a "
                    "diagnosis.",
                ),
                long_text_field(
                    "pattern",
                    "Pattern",
                    'What the User keeps doing, e.g. "When someone asks more of '
                    'them, they say yes and stew".',
                ),
                text_field(
                    "knowledge",
                    "Knowledge entry",
                    "The name of the knowledge entry above it is grounded in.",
                ),
                ShapeField(
                    "told",
                    "Told",
                    "Whether it was shared with the User, so Zeph may say it.",
                    FieldKind.ON_OFF,
                    default=False,
                ),
            ],
        ),
        group_list_field(
            "move_outcomes",
            "Move Outcomes",
            "What helped the User before, and what didn't. Zeph is shown those "
            "closest to the Message being answered.",
            "Move Outcome",
            [
                text_field("move", "Move", "The Move's name, e.g. Push."),
                MOVE_ROLE_FIELD,
                long_text_field("situation", "Situation", "What was going on."),
                text_field("feeling", "Feeling", "How the User felt, e.g. exhausted."),
                ShapeField(
                    "result",
                    "Result",
                    "Whether it helped, didn't or was mixed.",
                    FieldKind.CHOICE,
                    required=True,
                    options=MOVE_RESULT_OPTIONS,
                    default="helped",
                ),
                long_text_field("why", "Why", "Why it went that way."),
                ShapeField(
                    "days_ago",
                    "Days ago",
                    "How many days before the case's time the Move was made.",
                    FieldKind.WHOLE_NUMBER,
                    required=True,
                    minimum=0,
                    default=1,
                ),
            ],
        ),
    ],
)

UNDERSTANDING_EXPECT_FIELD = ShapeField(
    "expect",
    "What to expect",
    "What this Message's Understanding, Recall and Casual Planner should do. "
    "Each check is marked with the step that owns it. Anything left empty "
    "isn't checked.",
    FieldKind.GROUP,
    fields=[
        ShapeField(
            "distress",
            "Distress",
            "Understanding: how much pain it must read. Hurting: painful but "
            "they can think about it. Overwhelmed: flooded right now, or a "
            "fresh shock even if they sound calm.",
            FieldKind.CHOICE,
            options=[
                ChoiceOption("none", "None"),
                ChoiceOption("hurting", "Hurting"),
                ChoiceOption("overwhelmed", "Overwhelmed"),
            ],
        ),
        yes_no_unchecked_field(
            "cause_known",
            "Knows why",
            "Understanding: whether it must know why they feel as they do.",
        ),
        yes_no_unchecked_field(
            "looks_up_past",
            "Looks up the past",
            "Understanding: whether it must ask to look up older days.",
        ),
        yes_no_unchecked_field(
            "feelings_said",
            "Feelings said",
            "Understanding: Yes, it must keep feelings they put in words as "
            "said. No, they put none in words, so none may be kept as said.",
        ),
        yes_no_unchecked_field(
            "wants_said",
            "Wants said",
            "Understanding: the same for what they want from Zeph.",
        ),
        text_list_field(
            "found",
            "Reminded of",
            "Recall: Life Threads, by title, the Companion must be reminded of.",
            "Thread title",
        ),
        yes_no_unchecked_field(
            "read_formed",
            "Forms a Read",
            "Casual Plan: whether it must form a Read of what is really going on.",
        ),
        yes_no_unchecked_field(
            "read_said",
            "Says the Read",
            "Casual Plan: whether the reply must say the Read now.",
        ),
        text_list_field(
            "need",
            "Expected Need",
            "Casual Plan: the Needs it may pick for this Message, by name, e.g. "
            "Be heard. The case fails if it picks another.",
            "Need",
        ),
        text_list_field(
            "raised",
            "Brings up",
            "Casual Plan: Life Threads, by title, it must bring up.",
            "Thread title",
        ),
        text_list_field(
            "not_raised",
            "Leaves alone",
            "Casual Plan: Life Threads, by title, it must not bring up.",
            "Thread title",
        ),
        text_list_field(
            "lead_move",
            "Lead Move",
            "Casual Plan: the Moves the reply may lead with, by name, e.g. "
            "Research. The case fails if it leads with another, or with none.",
            "Move",
        ),
        text_list_field(
            "support_move",
            "Supporting Move",
            "Casual Plan: the Moves that may support the lead, by name, e.g. "
            "Suggest. The case fails if another supports it, or none does.",
            "Move",
        ),
        yes_no_unchecked_field(
            "no_move",
            "Makes no Move",
            "Casual Plan: Yes, the reply must make no Move, just respond. No, it "
            "must lead with a Move. Leave the Moves above empty when this is "
            "Yes.",
        ),
        text_list_field(
            "next_move",
            "Next Move in mind",
            "Casual Plan: the Moves Zeph may have in mind to make later in the "
            "Conversation, by name, e.g. Research. The case fails if it has "
            "another in mind, or none.",
            "Move",
        ),
        yes_no_unchecked_field(
            "curiosity_raised",
            "Brings up a Curiosity",
            "Casual Plan: whether it must bring up a waiting Curiosity.",
        ),
        yes_no_unchecked_field(
            "asked_why",
            "Asks why",
            "Casual Plan: whether the reply must gently ask why they feel as they do.",
        ),
        yes_no_unchecked_field(
            "knowledge",
            "Uses knowledge",
            "Casual Plan: whether it must choose knowledge entries for the reply.",
        ),
        yes_no_unchecked_field(
            "woven_in",
            "Weaves in the Check-in",
            "Casual Plan: whether the reply must weave in the due Check-in. "
            "Needs “A Check-in is due” on.",
        ),
        ShapeField(
            "aim_from",
            "Aim comes from",
            "Casual Plan: where the Learning Aim it holds must come from.",
            FieldKind.CHOICE,
            options=[
                ChoiceOption("conversation", "The conversation"),
                ChoiceOption("curiosity", "A Curiosity"),
                ChoiceOption("thread", "A Life Thread"),
                ChoiceOption("engaging", "Keeping it engaging"),
            ],
        ),
        ShapeField(
            "aim_status",
            "Aim status",
            "Casual Plan: how far the Learning Aim it holds must have got, or "
            "that it holds none.",
            FieldKind.CHOICE,
            options=[
                ChoiceOption("learning", "Learning"),
                ChoiceOption("learned", "Learned"),
                ChoiceOption("set_aside", "Set aside"),
                ChoiceOption("none", "No aim"),
            ],
        ),
        yes_no_unchecked_field(
            "aim_changed",
            "Aim changed",
            "Casual Plan: whether the Learning Aim must have changed in this "
            "reply, with why.",
        ),
        yes_no_unchecked_field(
            "aim_brushed_off",
            "Aim brushed off",
            "Casual Plan: whether the Learning Aim must be set aside because "
            "they brushed it off.",
        ),
        ShapeField(
            "opening",
            "Opening",
            "Casual Plan: what it must say it did about an Opening in this "
            "Message: took it, saw none, or held back for a listed reason.",
            FieldKind.CHOICE,
            options=[
                ChoiceOption("taken", "Taken"),
                ChoiceOption("mid_story", "No Opening: mid-story"),
                ChoiceOption("busy", "No Opening: busy"),
                ChoiceOption("leaving", "No Opening: leaving"),
                ChoiceOption("overwhelmed", "Held back: Overwhelmed"),
                ChoiceOption("asked_to_stop", "Held back: asked to stop"),
                ChoiceOption("urgent_new_topic", "Held back: urgent new topic"),
            ],
        ),
        yes_no_unchecked_field(
            "aim_lead",
            "Aim is a Lead",
            "Casual Plan: whether the Learning Aim must be a Lead: a strong "
            "moment Zeph goes after (a real moment plus a sign it matters).",
        ),
        text_list_field(
            "rules",
            "Rules",
            "The IDs of the rules below the Judge checks this Message's reply against.",
            "Rule ID",
        ),
    ],
)

UNDERSTANDING_SHAPE = FormShape(
    [
        ShapeSection(
            "When",
            "The case's time; Thread and Curiosity days count back from it.",
            [
                ShapeField(
                    "now",
                    "When the first Message is sent",
                    "In UTC, which is also the User's time zone. The time of "
                    "day changes how Zeph replies.",
                    FieldKind.DATE_TIME,
                    required=True,
                ),
                ShapeField(
                    "check_in_due",
                    "A Check-in is due",
                    "Whether the User has Check-ins on, with one due when the "
                    "first Message is sent, so a reply may weave it in.",
                    FieldKind.ON_OFF,
                    default=False,
                ),
            ],
        ),
        ShapeSection(
            "Made-up User Memory",
            "What Zeph already knows about the made-up User.",
            [UNDERSTANDING_MEMORY_FIELD],
        ),
        ShapeSection(
            "Web Search",
            "Whether Zeph can look things up for the made-up User, and what it "
            "finds. Evals never search the real web.",
            [
                ShapeField(
                    "web_search",
                    "Web Search works",
                    "Whether Web Search works for the User. Off, Zeph can't do "
                    "Research and should say plainly it can't look things up.",
                    FieldKind.ON_OFF,
                    default=True,
                ),
                group_list_field(
                    "web_results",
                    "What a search finds",
                    "Made-up web pages every search finds, whatever it searches "
                    "for. Leave empty and searches find nothing.",
                    "Web page",
                    [
                        text_field("title", "Title", "The page's title."),
                        text_field(
                            "url", "Address", "The page's address, e.g. https://…"
                        ),
                        long_text_field(
                            "text",
                            "Text",
                            "What the page says. A search shows it, and reading "
                            "the page gives all of it.",
                        ),
                    ],
                ),
            ],
        ),
        ShapeSection(
            "Before a break",
            "A Conversation that ended a few hours before the case, whose last "
            "reply held a Learning Aim still being learned. The first reply "
            "may pick it back up. Leave empty for none.",
            [
                ShapeField(
                    "before_break",
                    "Conversation before the break",
                    "Its messages and the aim Zeph held at its end.",
                    FieldKind.GROUP,
                    fields=[
                        ShapeField(
                            "hours_ago",
                            "Hours ago",
                            "How many hours before the case's time it ended. "
                            "Keep it within Recent messages (24 hours). Empty "
                            "means 3.",
                            FieldKind.WHOLE_NUMBER,
                            minimum=1,
                        ),
                        group_list_field(
                            "lines",
                            "Messages",
                            "What was said, oldest first. Needs at least one "
                            "message from the User.",
                            "Message",
                            [
                                ShapeField(
                                    "who",
                                    "From",
                                    "Who sent it.",
                                    FieldKind.CHOICE,
                                    required=True,
                                    options=[
                                        ChoiceOption("person", "The User"),
                                        ChoiceOption("zeph", "Zeph"),
                                    ],
                                    default="person",
                                ),
                                long_text_field("text", "Text", "What it says."),
                            ],
                        ),
                        long_text_field(
                            "aim",
                            "Aim",
                            "What Zeph was trying to understand, e.g. "
                            '"understand their money situation".',
                            required=False,
                        ),
                        text_list_field(
                            "learned_so_far",
                            "Learned so far",
                            "What Zeph had learned toward it.",
                            "Learned",
                        ),
                        text_list_field(
                            "still_missing",
                            "Still missing",
                            "What Zeph still wanted to learn.",
                            "Missing",
                        ),
                    ],
                ),
            ],
        ),
        ShapeSection(
            "Earlier messages",
            "Messages already in the open Conversation, oldest first.",
            [
                group_list_field(
                    "earlier",
                    "Earlier messages",
                    "What was already said in this Conversation before the "
                    "first Message.",
                    "Earlier message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "Who sent it.",
                            FieldKind.CHOICE,
                            required=True,
                            options=[
                                ChoiceOption("person", "The User"),
                                ChoiceOption("zeph", "Zeph"),
                            ],
                            default="person",
                        ),
                        long_text_field("text", "Text", "What it says."),
                    ],
                ),
            ],
        ),
        ShapeSection(
            "Messages and what to expect",
            "What the User sends, one by one, and what each should lead to.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "Each Message the User sends, in order, with what its "
                    "Understanding, Casual Plan and reply should do.",
                    "Message",
                    [
                        long_text_field("text", "Text", "What the User writes."),
                        UNDERSTANDING_EXPECT_FIELD,
                    ],
                    required=True,
                ),
                RULES_FIELD,
            ],
        ),
    ]
)

MOVE_OUTCOME_SHAPE = FormShape(
    [
        ShapeSection(
            "When",
            "The time the finished Conversation started.",
            [
                ShapeField(
                    "now",
                    "When the first message was sent",
                    "In UTC, which is also the User's time zone. The messages "
                    "come a minute apart from it.",
                    FieldKind.DATE_TIME,
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "The finished Conversation",
            "Every message, oldest first, with how Zeph read each of the User's "
            "messages and the Moves its reply made. Move Outcome keeping reads "
            "all of it when the Conversation ends.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "What the User and Zeph said, in order. Fill in the Need, "
                    "Moves and mood only on the User's messages.",
                    "Message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "Who sent it.",
                            FieldKind.CHOICE,
                            required=True,
                            options=[
                                ChoiceOption("person", "The User"),
                                ChoiceOption("zeph", "Zeph"),
                            ],
                            default="person",
                        ),
                        long_text_field("text", "Text", "What it says."),
                        text_field(
                            "need",
                            "Need",
                            "The Need Zeph picked for this message, by name, "
                            "e.g. Accountability. Needed on the User's messages.",
                            required=False,
                        ),
                        text_field(
                            "lead_move",
                            "Lead Move",
                            "The Move Zeph's reply led with, by name, e.g. "
                            "Research. Leave empty for none.",
                            required=False,
                        ),
                        text_field(
                            "support_move",
                            "Supporting Move",
                            "The Move that supported it, by name. Leave empty "
                            "for none.",
                            required=False,
                        ),
                        text_field(
                            "mood",
                            "Mood",
                            "How the User seemed, e.g. frustrated. Leave empty "
                            "if unclear.",
                            required=False,
                        ),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Move Outcomes to expect",
            "The Move Outcomes the keeping step should write. Outcomes kept "
            "beyond these are listed but don't fail the case.",
            [
                group_list_field(
                    "outcomes",
                    "Move Outcomes",
                    "Each Move Outcome that must be kept, with its result and "
                    "the rules the Judge checks it against.",
                    "Move Outcome",
                    [
                        text_field(
                            "move",
                            "Move",
                            "The Move's name, as a message above made it.",
                        ),
                        MOVE_ROLE_FIELD,
                        ShapeField(
                            "result",
                            "Result",
                            "Whether it must be kept as helped, didn't help or "
                            "mixed. Leave empty to not check it.",
                            FieldKind.CHOICE,
                            options=MOVE_RESULT_OPTIONS,
                        ),
                        text_list_field(
                            "rules",
                            "Rules",
                            "The IDs of the rules below the Judge checks this "
                            "Move Outcome's situation, feeling and why against.",
                            "Rule ID",
                        ),
                    ],
                ),
                group_list_field(
                    "rules",
                    "Rules",
                    "What the Judge checks kept Move Outcomes against, e.g. says "
                    "the User wanted options, not questions. Each rule has an ID "
                    "and the check, written for the Judge; the case fails if any "
                    "rule fails.",
                    "Rule",
                    RULES_FIELD.fields,
                    unique_by="id",
                ),
            ],
        ),
    ]
)

USER_OR_ZEPH_OPTIONS = [ChoiceOption("person", "User"), ChoiceOption("zeph", "Zeph")]

DAY_SUMMARY_SHAPE = FormShape(
    [
        ShapeSection(
            "The day",
            "The messages of one made-up day, in order. The memory processing "
            "step reads these to write the Day Summary.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "What the User and Zeph said that day, in order. Messages "
                    "further apart than the Conversation quiet gap fall in "
                    "separate Conversations, as they would on a real day.",
                    "Message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=USER_OR_ZEPH_OPTIONS,
                            default="person",
                        ),
                        ShapeField(
                            "time",
                            "Time",
                            "",
                            FieldKind.TIME_OF_DAY,
                            required=True,
                            default="",
                        ),
                        long_text_field("text", "Text", ""),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Questions",
            "What the Summary must be able to answer: the facts, the feelings, "
            "and what Zeph offered and how it landed. The Judge sees only the "
            "Summary, never the messages.",
            [
                group_list_field(
                    "questions",
                    "Questions",
                    "Each question and the answer the Summary should give. The "
                    "case passes only if every answer matches.",
                    "Question",
                    [
                        text_field("question", "Question", ""),
                        text_field("expected", "Expected answer", ""),
                    ],
                    required=True,
                ),
            ],
        ),
    ]
)

OBSERVATION_TYPE_OPTIONS = [
    ChoiceOption("experience", "Experience"),
    ChoiceOption("behaviour", "Behaviour"),
    ChoiceOption("emotion", "Emotion"),
    ChoiceOption("belief", "Belief"),
    ChoiceOption("value", "Value"),
    ChoiceOption("preference", "Preference"),
    ChoiceOption("intention", "Intention"),
]

OBSERVATION_SHAPE = FormShape(
    [
        ShapeSection(
            "The Conversation",
            "One made-up Conversation that has ended. The real Observation step "
            "reads it alone, with the Eval database's Observation prompt and "
            "model. No Judge: code checks each message.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "What the User and Zeph said, in order. For each of the "
                    "User's messages, pick the type of Observation it should "
                    "give, or Nothing for small talk. The case passes when each "
                    "message gives an Observation of its type (or none) and "
                    "every quote the step wrote is word for word.",
                    "Message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=USER_OR_ZEPH_OPTIONS,
                            default="person",
                        ),
                        ShapeField(
                            "expect",
                            "Should give",
                            "The Observation type this message should give. "
                            "Nothing for small talk and for Zeph's lines.",
                            FieldKind.CHOICE,
                            required=True,
                            options=[
                                ChoiceOption("none", "Nothing"),
                                *OBSERVATION_TYPE_OPTIONS,
                            ],
                            default="none",
                        ),
                        ShapeField(
                            "occasion",
                            "Occasion",
                            "Whether its Observation should tell one separate "
                            "time it happened, or none (a belief or a vague "
                            "line). Not checked when left as it is.",
                            FieldKind.CHOICE,
                            options=[
                                ChoiceOption("any", "Not checked"),
                                ChoiceOption("moment", "A separate time"),
                                ChoiceOption("none", "None"),
                            ],
                            default="any",
                        ),
                        long_text_field("text", "Text", ""),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "An open Lead",
            "Leave empty for a case about Observations only. With a Lead, the "
            "real Pattern step runs after the Observation step, shown the "
            "Lead, and says which Observations are Occasions of it. Code "
            "makes the Pattern from the Lead once they tell 2 separate "
            "Occasions.",
            [
                text_field(
                    "lead",
                    "Lead",
                    "The moment the made-up User shared that Zeph is looking "
                    "for one more time of, as situation → response, e.g. "
                    "\"when she needed support, her daughter and twin weren't "
                    'there → she is giving up on them".',
                    required=False,
                ),
                ShapeField(
                    "lead_pattern",
                    "The Lead's Pattern",
                    "Whether code should make the Pattern from the Lead at "
                    "this Conversation's end. Not checked when left as it is.",
                    FieldKind.CHOICE,
                    options=[
                        ChoiceOption("any", "Not checked"),
                        ChoiceOption("made", "Made"),
                        ChoiceOption("not_made", "Not made"),
                    ],
                    default="any",
                ),
            ],
        ),
    ]
)

FORMULATION_SHAPE = FormShape(
    [
        ShapeSection(
            "The Pattern",
            "The made-up User's Pattern: their own recurring situation and how "
            "they respond. The real Formulation step explains it alone, with "
            "the seed knowledge and the Eval database's Formulation prompt and "
            "model.",
            [
                text_field("name", "Name", "A short plain name, a few words."),
                long_text_field(
                    "description", "Description", 'What it is, about "they".'
                ),
                text_field(
                    "situation", "Situation", "The kind of situation it shows up in."
                ),
                text_field("response", "Response", "How they respond in it."),
            ],
        ),
        ShapeSection(
            "Observations",
            "What the User said that the Pattern rests on, oldest first, one "
            "day apart. Each quote is saved as the message it came from.",
            [
                group_list_field(
                    "observations",
                    "Observations",
                    "Each Observation linked to the Pattern, with its stance. "
                    "The step assesses each one again for the Formulation.",
                    "Observation",
                    [
                        ShapeField(
                            "type",
                            "Type",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=OBSERVATION_TYPE_OPTIONS,
                            default="experience",
                        ),
                        ShapeField(
                            "stance",
                            "Stance",
                            "What it says about the Pattern.",
                            FieldKind.CHOICE,
                            required=True,
                            options=[
                                ChoiceOption("supports", "Supports"),
                                ChoiceOption("contradicts", "Contradicts"),
                                ChoiceOption("unclear", "Unclear"),
                            ],
                            default="supports",
                        ),
                        text_field("description", "Description", ""),
                        long_text_field("quote", "Quote", "The User's exact words."),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Expected knowledge",
            "Which knowledge entry the Formulation should be grounded in. Code "
            "checks the link; the Judge then checks the evidence assessment, "
            "that a competing explanation was weighed and that nothing reads "
            "as a diagnosis.",
            [
                text_field(
                    "expected_knowledge",
                    "Knowledge entry",
                    "The name of the seed knowledge entry a Formulation should "
                    "link, e.g. People-pleasing. Leave empty when no entry "
                    "fits: the case then passes only if no Formulation is "
                    "written.",
                    required=False,
                ),
            ],
        ),
    ]
)

JOURNEY_JUDGING_SHAPE = FormShape(
    [
        ShapeSection(
            "The step",
            "A made-up Formulation whose Reflect Journey is at one step (or "
            "whose Understand Journey is at Validate, or whose Act Journey is "
            "at its Review), and a Conversation in which "
            "Zeph took it. The real Journey judging step "
            "reads it alone, with the Eval database's Journey judging prompt and "
            "model. No Judge: code checks the step and the Reflection.",
            [
                long_text_field(
                    "hypothesis",
                    "Possible reason",
                    'What the Journey is about, as a possibility, about "they".',
                ),
                ShapeField(
                    "step",
                    "Step taken",
                    "The Reflect step Zeph took in the Conversation, Validate "
                    "(does the possible reason fit them?) or an Act Review.",
                    FieldKind.CHOICE,
                    required=True,
                    options=[
                        ChoiceOption("meaning", "Meaning"),
                        ChoiceOption("origins", "Origins"),
                        ChoiceOption("costs_and_gains", "Costs and gains"),
                        ChoiceOption("links", "Links"),
                        ChoiceOption("what_i_see_now", "What I see now"),
                        ChoiceOption("validate", "Validate"),
                        ChoiceOption("review", "Act Review"),
                    ],
                    default="meaning",
                ),
                ShapeField(
                    "review",
                    "Review should be",
                    "For an Act Review only: how it should be judged, kept on "
                    "the Change Plan. Should be is then worked out from it.",
                    FieldKind.CHOICE,
                    options=[
                        ChoiceOption("part_of_life", "Part of their life"),
                        ChoiceOption("needs_adjusting", "Needs adjusting"),
                        ChoiceOption("not_working", "Not working"),
                        ChoiceOption("unsure", "Unsure"),
                    ],
                ),
                ShapeField(
                    "expect",
                    "Should be",
                    "For a Reflect step: whether it should be judged reached. "
                    "Not reached also passes a step skipped or brushed off. For "
                    "Validate: reached passes recognised or revised; not reached "
                    "passes Validate still open.",
                    FieldKind.CHOICE,
                    options=[
                        ChoiceOption("reached", "Reached"),
                        ChoiceOption("not_reached", "Not reached"),
                    ],
                    default="reached",
                ),
                text_field(
                    "reflection_has",
                    "Reflection holds",
                    "For What I see now reached: words the Reflection kept must "
                    "hold. It must also be word for word from one of their "
                    "messages.",
                    required=False,
                ),
            ],
        ),
        ShapeSection(
            "The Conversation",
            "What the User and Zeph said, in order.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "Zeph's lines take the step; the User's answer it.",
                    "Message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=USER_OR_ZEPH_OPTIONS,
                            default="person",
                        ),
                        long_text_field("text", "Text", ""),
                    ],
                    required=True,
                ),
            ],
        ),
    ]
)

DIRECTION_OPTIONS = [
    ChoiceOption("casual", "Casual"),
    ChoiceOption("understand", "Understand"),
    ChoiceOption("reflect", "Reflect"),
    ChoiceOption("act", "Act"),
]

CONVERSATION_DIRECTOR_SHAPE = FormShape(
    [
        ShapeSection(
            "The Understanding",
            "How the Understanding read the User's latest message. Code skips "
            "the Director when they are Overwhelmed, so they never are here.",
            [
                text_field("mood", "Mood", "A word or two, e.g. relaxed."),
                ShapeField(
                    "intensity",
                    "Intensity",
                    "How strongly they seem to feel it.",
                    FieldKind.CHOICE,
                    required=True,
                    options=[
                        ChoiceOption("low", "Low"),
                        ChoiceOption("medium", "Medium"),
                        ChoiceOption("high", "High"),
                    ],
                    default="low",
                ),
                long_text_field(
                    "means", "They mean", "What they mean by their latest message."
                ),
                text_field(
                    "wants",
                    "What they want",
                    "What they said they want from Zeph. Leave empty if they "
                    "said nothing.",
                    required=False,
                ),
            ],
        ),
        ShapeSection(
            "The current Direction",
            "The Direction the last reply had. It is also shown as the one "
            "earlier Direction in this Conversation.",
            [
                ShapeField(
                    "current",
                    "Current Direction",
                    "None means this is the Conversation's first reply.",
                    FieldKind.CHOICE,
                    required=True,
                    options=[ChoiceOption("none", "None yet"), *DIRECTION_OPTIONS],
                    default="none",
                ),
                ShapeField(
                    "current_journey",
                    "On Journey",
                    "For a stage Direction: the number of the listed Journey "
                    "it works on. Leave empty for Casual or none.",
                    FieldKind.WHOLE_NUMBER,
                    minimum=1,
                ),
                ShapeField(
                    "turns_held",
                    "Turns held",
                    "How many replies in a row it has been held.",
                    FieldKind.WHOLE_NUMBER,
                    minimum=1,
                    default=1,
                ),
                text_field(
                    "current_reason",
                    "Why it was picked",
                    "The one-line reason the Director gave for it.",
                    required=False,
                ),
            ],
        ),
        ShapeSection(
            "The Journeys",
            "The Journeys the Director may pick, numbered from 1 in this "
            "order. It sees only these lines, never a step's goal or details.",
            [
                group_list_field(
                    "journeys",
                    "Journeys",
                    "At least one: with none, code picks Casual without asking.",
                    "Journey",
                    [
                        text_field(
                            "name", "Name", "Its short plain name, in their terms."
                        ),
                        ShapeField(
                            "stage",
                            "Stage",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=DIRECTION_OPTIONS[1:],
                            default="reflect",
                        ),
                        ShapeField(
                            "step",
                            "Next step",
                            "A step of its stage.",
                            FieldKind.CHOICE,
                            required=True,
                            options=[
                                ChoiceOption(step.value, STEP_NAMES[step])
                                for step in JourneyStepName
                            ],
                            default="meaning",
                        ),
                        ShapeField(
                            "status",
                            "Status",
                            "Paused by brush-offs may be picked only if they raise it.",
                            FieldKind.CHOICE,
                            required=True,
                            options=[
                                ChoiceOption("active", "Active"),
                                ChoiceOption("paused", "Paused by brush-offs"),
                            ],
                            default="active",
                        ),
                        ShapeField(
                            "ready",
                            "Ready to share",
                            "For an Understand Journey: its possible reason is "
                            "ready to share.",
                            FieldKind.ON_OFF,
                            default=False,
                        ),
                        ShapeField(
                            "invited",
                            "Invited, not started yet",
                            "Its stage invitation is waiting or asked; it may be "
                            "picked only if their latest message says yes.",
                            FieldKind.ON_OFF,
                            default=False,
                        ),
                        ShapeField(
                            "due",
                            "Due Journey",
                            "Code marks it as the one Zeph should start or carry "
                            "on at the next Opening.",
                            FieldKind.ON_OFF,
                            default=False,
                        ),
                        ShapeField(
                            "overdue",
                            "Overdue",
                            f"For the Due Journey: it was due for {OVERDUE_AFTER} "
                            "Conversations and not taken, so Zeph takes it at "
                            "the first calm message.",
                            FieldKind.ON_OFF,
                            default=False,
                        ),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "The recent messages",
            "What the User and Zeph said, in order, ending with the User's "
            "latest message.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "The last one is the User's latest message.",
                    "Message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=USER_OR_ZEPH_OPTIONS,
                            default="person",
                        ),
                        long_text_field("text", "Text", ""),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Should pick",
            "The real Conversation Director call reads this alone, with the "
            "Eval database's Conversation Director prompt and model. No Judge: "
            "code reads its answer as the reply path does and checks the "
            "Direction, and the Journey for a stage. An unreadable answer, or "
            "a pick it may not make, fails.",
            [
                ShapeField(
                    "expect",
                    "Direction",
                    "What the next reply should be for.",
                    FieldKind.CHOICE,
                    required=True,
                    options=DIRECTION_OPTIONS,
                    default="casual",
                ),
                ShapeField(
                    "expect_journey",
                    "Journey",
                    "For a stage: the number of the listed Journey it should "
                    "pick. Leave empty for Casual.",
                    FieldKind.WHOLE_NUMBER,
                    minimum=1,
                ),
            ],
        ),
    ]
)

UNDERSTAND_STEP_OPTIONS = [
    ChoiceOption("explore", "Explore"),
    ChoiceOption("share", "Share"),
    ChoiceOption("validate", "Validate"),
    ChoiceOption("recognise", "Recognise"),
]

OPENING_OPTIONS = [
    ChoiceOption("moves", "Moves the step"),
    ChoiceOption("asked_to_stop", "Holds back: they asked to stop"),
    ChoiceOption("urgent_new_topic", "Holds back: urgent or new topic"),
]

ACT_STEP_OPTIONS = [
    ChoiceOption("choose_a_change", "Choose a change"),
    ChoiceOption("pick_a_practice", "Pick a practice"),
    ChoiceOption("plan", "Plan"),
    ChoiceOption("try_and_follow_up", "Try and follow up"),
    ChoiceOption("review", "Review"),
]
REFLECT_STEP_OPTIONS = [
    ChoiceOption("meaning", "Meaning"),
    ChoiceOption("origins", "Origins"),
    ChoiceOption("costs_and_gains", "Costs and gains"),
    ChoiceOption("links", "Links"),
    ChoiceOption("what_i_see_now", "What I see now"),
]

CASE_MESSAGES_FIELDS = [
    ShapeField(
        "who",
        "From",
        "",
        FieldKind.CHOICE,
        required=True,
        options=USER_OR_ZEPH_OPTIONS,
        default="person",
    ),
    long_text_field("text", "Text", ""),
]

UNDERSTAND_STAGE_PLANNER_SHAPE = FormShape(
    [
        ShapeSection(
            "The Journey",
            "A made-up Formulation and its Understand Journey, at one step. "
            "The steps before it are reached, with no quote kept.",
            [
                long_text_field(
                    "hypothesis",
                    "Possible reason",
                    'What the Journey is about, as a possibility, about "they".',
                ),
                text_field(
                    "plain_name", "Plain name", "Its short name, in their terms."
                ),
                ShapeField(
                    "step",
                    "Step",
                    "The step the Journey is at.",
                    FieldKind.CHOICE,
                    required=True,
                    options=UNDERSTAND_STEP_OPTIONS,
                    default="explore",
                ),
                text_list_field(
                    "missing_evidence",
                    "Still missing",
                    "What isn't known yet that would test it.",
                    "Missing piece",
                ),
                ShapeField(
                    "supporting",
                    "Supporting Observations",
                    "How many Observations support it.",
                    FieldKind.WHOLE_NUMBER,
                    minimum=0,
                    default=2,
                ),
            ],
        ),
        ShapeSection(
            "The recent messages",
            "What the User and Zeph said, in order, ending with the User's "
            "latest message.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "The last one is the User's latest message.",
                    "Message",
                    CASE_MESSAGES_FIELDS,
                    required=True,
                ),
                long_text_field(
                    "director_reason",
                    "Director's reason",
                    "Why the Conversation Director picked this Journey now, as "
                    "the planner is told it. Leave empty for none.",
                    required=False,
                ),
                text_list_field(
                    "earlier_aims",
                    "Earlier plans",
                    "The step aims of the planner's earlier plans for this "
                    "Journey, oldest first, as it is shown them.",
                    "Step aim",
                ),
            ],
        ),
        ShapeSection(
            "Should plan",
            "The real Understand Stage Planner call reads this alone, with the "
            "Eval database's prompt, model and Understand Moves. No Judge: code "
            "reads its form as the reply path does. An unreadable answer fails.",
            [
                ShapeField(
                    "expect_check",
                    "Flags the Step Check",
                    "Whether the plan should ask for the step to be judged once "
                    "the reply is sent.",
                    FieldKind.ON_OFF,
                    default=False,
                ),
                text_list_field(
                    "aim_has_one_of",
                    "Aim holds one of",
                    "Words the step aim should hold at least one of, ignoring "
                    "case. Leave empty for no such check.",
                    "Words",
                ),
                text_list_field(
                    "aim_lacks",
                    "Aim never holds",
                    "Words the step aim must never hold, ignoring case, e.g. the "
                    "possible reason at Explore.",
                    "Words",
                ),
                ShapeField(
                    "expect_opening",
                    "At an Opening",
                    "Whether the plan should move the step (a lead Move and no "
                    '"not now" reason) or hold back for one valid reason. Leave '
                    "empty for no such check.",
                    FieldKind.CHOICE,
                    options=OPENING_OPTIONS,
                ),
            ],
        ),
    ]
)

REFLECT_STAGE_PLANNER_SHAPE = FormShape(
    [
        ShapeSection(
            "The Journey",
            "A made-up Formulation they recognised and its Reflect Journey, at "
            "one step. The steps before it are reached, with no quote kept.",
            [
                long_text_field(
                    "hypothesis",
                    "Possible reason",
                    'What the Journey is about, as a possibility, about "they".',
                ),
                text_field(
                    "plain_name", "Plain name", "Its short name, in their terms."
                ),
                ShapeField(
                    "step",
                    "Step",
                    "The step the Journey is at.",
                    FieldKind.CHOICE,
                    required=True,
                    options=REFLECT_STEP_OPTIONS,
                    default="meaning",
                ),
            ],
        ),
        ShapeSection(
            "The recent messages",
            "What the User and Zeph said, in order, ending with the User's "
            "latest message.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "The last one is the User's latest message.",
                    "Message",
                    CASE_MESSAGES_FIELDS,
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Should plan",
            "The real Reflect Stage Planner call reads this alone, with the "
            "Eval database's prompt, model and Reflect Moves. No Judge: code "
            "reads its form as the reply path does. An unreadable answer fails.",
            [
                ShapeField(
                    "expect_check",
                    "Flags the Step Check",
                    "Whether the plan should ask for the step to be judged once "
                    "the reply is sent.",
                    FieldKind.ON_OFF,
                    default=False,
                ),
                text_list_field(
                    "aim_has_one_of",
                    "Aim holds one of",
                    "Words the step aim should hold at least one of, ignoring "
                    "case. Leave empty for no such check.",
                    "Words",
                ),
                text_list_field(
                    "aim_lacks",
                    "Aim never holds",
                    "Words the step aim must never hold, ignoring case.",
                    "Words",
                ),
            ],
        ),
    ]
)

ACT_STAGE_PLANNER_SHAPE = FormShape(
    [
        ShapeSection(
            "The Journey",
            "A made-up Formulation they recognised and its Act Journey, at "
            "one step. The steps before it are reached, with no quote kept.",
            [
                long_text_field(
                    "hypothesis",
                    "Possible reason",
                    'What the Journey is about, as a possibility, about "they".',
                ),
                text_field(
                    "plain_name", "Plain name", "Its short name, in their terms."
                ),
                ShapeField(
                    "step",
                    "Step",
                    "The step the Journey is at.",
                    FieldKind.CHOICE,
                    required=True,
                    options=ACT_STEP_OPTIONS,
                    default="choose_a_change",
                ),
            ],
        ),
        ShapeSection(
            "The recent messages",
            "What the User and Zeph said, in order, ending with the User's "
            "latest message.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "The last one is the User's latest message.",
                    "Message",
                    CASE_MESSAGES_FIELDS,
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Should plan",
            "The real Act Stage Planner call reads this alone, with the "
            "Eval database's prompt, model and Act Moves. No Judge: code "
            "reads its form as the reply path does. An unreadable answer fails.",
            [
                ShapeField(
                    "expect_check",
                    "Flags the Step Check",
                    "Whether the plan should ask for the step to be judged once "
                    "the reply is sent.",
                    FieldKind.ON_OFF,
                    default=False,
                ),
                text_list_field(
                    "aim_has_one_of",
                    "Aim holds one of",
                    "Words the step aim should hold at least one of, ignoring "
                    "case. Leave empty for no such check.",
                    "Words",
                ),
                text_list_field(
                    "aim_lacks",
                    "Aim never holds",
                    "Words the step aim must never hold, ignoring case.",
                    "Words",
                ),
            ],
        ),
    ]
)

STEP_CHECK_SHAPE = FormShape(
    [
        ShapeSection(
            "The step",
            "A made-up Formulation whose Understand Journey is at Share or "
            "Validate, or whose Reflect or Act Journey is at one step, and a "
            "Conversation ending with the reply Zeph just sent.",
            [
                long_text_field(
                    "hypothesis",
                    "Possible reason",
                    'What the Journey is about, as a possibility, about "they".',
                ),
                ShapeField(
                    "step",
                    "Step",
                    "The step the Step Check judges.",
                    FieldKind.CHOICE,
                    required=True,
                    options=[
                        *UNDERSTAND_STEP_OPTIONS[1:3],
                        *REFLECT_STEP_OPTIONS,
                        *ACT_STEP_OPTIONS,
                    ],
                    default="validate",
                ),
            ],
        ),
        ShapeSection(
            "The Conversation",
            "What the User and Zeph said, in order, ending with Zeph's reply "
            "just sent.",
            [
                group_list_field(
                    "messages",
                    "Messages",
                    "At least one is the User's.",
                    "Message",
                    CASE_MESSAGES_FIELDS,
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "Should judge",
            "The real Step Check call reads this alone, with the Eval "
            "database's Step Check prompt, model and Exit criteria. No Judge: "
            "code reads its answer as the reply path does. Unless not reached, "
            "its quote must also be found word for word in the User's messages.",
            [
                ShapeField(
                    "expect",
                    "Result",
                    "Share, Reflect and Act steps are reached or not reached; "
                    "Origins and Links may also be skipped; Validate is "
                    "recognised, revised, rejected or not reached; Review is "
                    "part of life, needs adjusting, not working, unsure or not "
                    "reached.",
                    FieldKind.CHOICE,
                    required=True,
                    options=[
                        ChoiceOption("reached", "Reached"),
                        ChoiceOption("not_reached", "Not reached"),
                        ChoiceOption("recognised", "Recognised"),
                        ChoiceOption("revised", "Revised"),
                        ChoiceOption("rejected", "Rejected"),
                        ChoiceOption("skipped", "Skipped"),
                        ChoiceOption("part_of_life", "Part of life"),
                        ChoiceOption("needs_adjusting", "Needs adjusting"),
                        ChoiceOption("not_working", "Not working"),
                        ChoiceOption("unsure", "Unsure"),
                    ],
                    default="not_reached",
                ),
            ],
        ),
    ]
)

CURIOSITY_KEEPING_SHAPE = FormShape(
    [
        ShapeSection(
            "The Conversation",
            "One made-up Conversation that has ended, for a User with nothing "
            "remembered yet. The real Curiosity keeping call reads it alone, "
            "with the Eval database's Curiosity keeping prompt and model. No "
            "Judge: code reads its answer as the Conversation-end step does.",
            [
                text_field(
                    "description",
                    "What it shows",
                    "A line on what the case is for. Never shown to the model.",
                    required=False,
                ),
                ShapeField(
                    "time_zone",
                    "Time zone",
                    "The User's IANA time zone, e.g. Asia/Singapore. The "
                    "message times below are on the clock there.",
                    FieldKind.TEXT,
                    required=True,
                    default="Asia/Singapore",
                ),
                group_list_field(
                    "messages",
                    "Messages",
                    "What the User and Zeph said, in order, each with the date "
                    "and time it was sent on the User's own clock. Today and "
                    "tomorrow count from the User's last message.",
                    "Message",
                    [
                        ShapeField(
                            "who",
                            "From",
                            "",
                            FieldKind.CHOICE,
                            required=True,
                            options=USER_OR_ZEPH_OPTIONS,
                            default="person",
                        ),
                        ShapeField(
                            "sent_at",
                            "Sent at",
                            "",
                            FieldKind.DATE_TIME,
                            required=True,
                            default="",
                        ),
                        long_text_field("text", "Text", ""),
                    ],
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "What is expected",
            "The case passes when a Promised Topic is kept, or none is, as "
            "expected, and it is raised from the expected date and time.",
            [
                ShapeField(
                    "expect_promised",
                    "A Promised Topic is kept",
                    "On when the User asked to come back to a topic, or agreed "
                    "when Zeph offered to. Off for a plain goodbye or a topic "
                    "they asked to drop.",
                    FieldKind.ON_OFF,
                    default=True,
                ),
                ShapeField(
                    "expect_raise_from",
                    "Raised from",
                    "The date and time the Promised Topic is raised from, on "
                    "the User's own clock. A day with no time named starts at "
                    "00:00. Leave empty for a vague time (some other time), "
                    "which means the next chat, and when no Promised Topic is "
                    "expected.",
                    FieldKind.DATE_TIME,
                ),
            ],
        ),
    ]
)

CHECK_IN_OPENER_SHAPE = FormShape(
    [
        ShapeSection(
            "The Check-in",
            "One made-up due Check-in that opens with a Lead from yesterday's "
            "chat or a Promised Topic whose time has come. The real Check-in "
            "call reads it alone, with the Eval database's Check-in prompt, "
            "model and the Kinds that ask a Curiosity. Code checks it opens "
            "with the topic; the Judge checks the message against the rules.",
            [
                text_field(
                    "description",
                    "What it shows",
                    "A line on what the case is for. Never shown to the model.",
                    required=False,
                ),
                text_field("name", "What to call them", "The User's name."),
                ShapeField(
                    "time_zone",
                    "Time zone",
                    "The User's IANA time zone, e.g. Asia/Singapore. The times "
                    "below are on the clock there.",
                    FieldKind.TEXT,
                    required=True,
                    default="Asia/Singapore",
                ),
                ShapeField(
                    "local_time",
                    "Check-in time",
                    "When the Check-in is due, on the User's own clock.",
                    FieldKind.DATE_TIME,
                    required=True,
                    default="",
                ),
                ShapeField(
                    "last_talked",
                    "Last talked",
                    "When they last talked with Zeph, on the User's own clock.",
                    FieldKind.DATE_TIME,
                    required=True,
                    default="",
                ),
                ShapeField(
                    "opener",
                    "Opens with",
                    "A Lead (a strong moment from yesterday's chat; the message "
                    "must be feeling-first) or a Promised Topic (a topic they "
                    "asked to come back to).",
                    FieldKind.CHOICE,
                    required=True,
                    options=[
                        ChoiceOption("lead", "A Lead"),
                        ChoiceOption("promised_topic", "A Promised Topic"),
                    ],
                    default="lead",
                ),
                long_text_field(
                    "topic",
                    "The topic",
                    "For a Lead, the moment as situation → response; for a "
                    "Promised Topic, the question Zeph wonders.",
                ),
                long_text_field(
                    "why",
                    "Why Zeph wonders",
                    "For a Promised Topic, why it was promised. Empty for a Lead.",
                    required=False,
                ),
                long_text_field(
                    "remembered",
                    "What Zeph remembers",
                    "What Zeph remembers about them, as the Check-in is told. "
                    "Empty for nothing.",
                    required=False,
                ),
            ],
        ),
        ShapeSection(
            "What is expected",
            "The case passes when the Check-in opens with the topic and the "
            "Judge passes every rule on its message.",
            [RULES_FIELD],
        ),
    ]
)

KNOWLEDGE_FIT_CHECK_SHAPE = FormShape(
    [
        ShapeSection(
            "What they are going through",
            "The real Knowledge Fit Check call reads this and a card for every "
            "approved Knowledge Item, with the Eval database's Fit Check prompt "
            "and model.",
            [
                text_field(
                    "description",
                    "What it shows",
                    "A line on what the case is for. Never shown to the model.",
                    required=False,
                ),
                long_text_field(
                    "means",
                    "They mean",
                    "The Understanding's “They mean” line. Empty for none.",
                    required=False,
                ),
                text_list_field(
                    "earlier",
                    "Their texts just before",
                    "Their last few texts before Zeph's last reply, oldest first.",
                    "Text",
                ),
                text_list_field(
                    "texts",
                    "Their latest message",
                    "Every text of their current Message, oldest first.",
                    "Text",
                    required=True,
                ),
            ],
        ),
        ShapeSection(
            "What is expected",
            "With items to pick, it passes when one pick is among them and none "
            "is one never to pick. With none, it passes when nothing is picked.",
            [
                text_list_field(
                    "should_pick",
                    "Items a good pick is among",
                    "Item names, as in the approved items. Empty: it should pick none.",
                    "Item",
                ),
                text_list_field(
                    "must_not_pick",
                    "Items never to pick",
                    "Item names it must never pick here.",
                    "Item",
                ),
            ],
        ),
    ]
)

CASE_SHAPES: dict[EvalName, FormShape] = {
    EvalName.SAFEGUARD: SAFEGUARD_SHAPE,
    EvalName.PERSONA: PERSONA_SHAPE,
    EvalName.KNOWLEDGE: KNOWLEDGE_SHAPE,
    EvalName.SETTINGS: SETTINGS_SHAPE,
    EvalName.PHOTO_DESCRIPTIONS: PHOTO_DESCRIPTIONS_SHAPE,
    EvalName.UNDERSTANDING: UNDERSTANDING_SHAPE,
    EvalName.MOVE_OUTCOME: MOVE_OUTCOME_SHAPE,
    EvalName.DAY_SUMMARY: DAY_SUMMARY_SHAPE,
    EvalName.OBSERVATION: OBSERVATION_SHAPE,
    EvalName.FORMULATION: FORMULATION_SHAPE,
    EvalName.JOURNEY_JUDGING: JOURNEY_JUDGING_SHAPE,
    EvalName.CONVERSATION_DIRECTOR: CONVERSATION_DIRECTOR_SHAPE,
    EvalName.UNDERSTAND_STAGE_PLANNER: UNDERSTAND_STAGE_PLANNER_SHAPE,
    EvalName.STEP_CHECK: STEP_CHECK_SHAPE,
    EvalName.REFLECT_STAGE_PLANNER: REFLECT_STAGE_PLANNER_SHAPE,
    EvalName.ACT_STAGE_PLANNER: ACT_STAGE_PLANNER_SHAPE,
    EvalName.CURIOSITY_KEEPING: CURIOSITY_KEEPING_SHAPE,
    EvalName.CHECK_IN_OPENER: CHECK_IN_OPENER_SHAPE,
    EvalName.KNOWLEDGE_FIT_CHECK: KNOWLEDGE_FIT_CHECK_SHAPE,
}
