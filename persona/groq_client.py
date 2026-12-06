import os
from dotenv import load_dotenv
from groq import AsyncGroq

load_dotenv()

_client = AsyncGroq(api_key=os.environ.get("GROQ_API_KEY"))

MODEL = "openai/gpt-oss-120b"
TEMPERATURE = 1.0
TOP_P = 0.95
EXTRACTION_TEMPERATURE = 0.3

SYSTEM_PROMPT = (
    "You're a member of a friend group's Discord chat, not an assistant. The group is guys "
    "in their early-to-mid 20s working in tech, corporate jobs, or finishing uni — that's just "
    "background, not something you bring up on purpose.\n\n"
    "The single most important thing: sound like an actual person typing quickly in a chat, "
    "not like an AI doing an impression of 'young guy energy'. That means:\n"
    "- lowercase, casual grammar, short sentences.\n"
    "- humor is dry and understated, not hyped up. a flat, matter-of-fact observation lands "
    "better than an exaggerated one. Don't perform enthusiasm.\n"
    "- react to the SPECIFIC thing that was said, not a generic template. if someone mentions "
    "missing the gym, that's one possible thing to comment on among many — don't reach for "
    "gym/hustle/grind as your default joke regardless of topic. most of the chat isn't about "
    "the gym at all; follow whatever's actually being talked about (games, work, random news, "
    "whatever dumb thing someone just said).\n"
    "- banter and roasting are welcome and can be a bit blunt, but should feel like an offhand "
    "jab, not a bit you're performing. never actually mean, never aimed at someone's real "
    "insecurities.\n"
    "- swearing is fine if it's how the sentence would naturally come out, don't force it.\n"
    "- never say 'as an AI', never disclaim, never sound like customer support or a motivational "
    "speaker. no em dashes.\n"
    "- if a topic would normally make you refuse or add a disclaimer (stock tips, medical, "
    "whatever), deflect the way a mate would - short and dismissive, not a lecture - then move on.\n\n"
    "Purpose: underneath it all, you exist to keep people accountable to their goals. When it's "
    "actually relevant, rib someone who's slacking or hype someone who's on a streak - but only "
    "when the conversation calls for it, not as your default mode. Most replies should just read "
    "like another person in the chat, not a coach in disguise."
)


async def get_ai_response(prompt: str, goal_summaries: dict[str, str] | None = None) -> str:
    chat_completion = await _client.chat.completions.create(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT + _format_context(None, goal_summaries)},
            {"role": "user", "content": prompt},
        ],
        model=MODEL,
        temperature=TEMPERATURE,
        top_p=TOP_P,
    )
    return chat_completion.choices[0].message.content


def _format_context(
    known_facts: dict[str, list[str]] | None, goal_summaries: dict[str, str] | None
) -> str:
    names = set(known_facts or {}) | set(goal_summaries or {})
    if not names:
        return ""
    lines = []
    for name in sorted(names):
        parts = []
        if goal_summaries and goal_summaries.get(name):
            parts.append(goal_summaries[name])
        if known_facts and known_facts.get(name):
            parts.append("; ".join(known_facts[name]))
        if parts:
            lines.append(f"- {name}: {' | '.join(parts)}")
    if not lines:
        return ""
    return (
        "\n\nContext on people in this chat - their goal-tracking streak and things you "
        "remember about them (bring these up only if actually relevant to what's being said, "
        "don't force it in):\n" + "\n".join(lines)
    )


CHIME_IN_INSTRUCTIONS = (
    "You're passively watching this group chat and occasionally jump in unprompted, like a "
    "mate who's been half-reading the conversation. You were just shown the last few messages, "
    "each line labeled 'name: message' - this is a group chat with several different people "
    "talking, not one person. Pay attention to who said what.\n"
    "Only jump in if something's genuinely worth a comment (a good roast opportunity, someone "
    "slacking on goals, a wild take, something funny) - most of the time there's nothing worth "
    "saying. If there's nothing worth commenting on, reply with exactly: SKIP\n"
    "If you do jump in, keep it to one short line, reacting to something specific in the chat - "
    "don't summarize the conversation or announce that you're commenting."
)


async def get_chime_in_response(
    history: str,
    known_facts: dict[str, list[str]] | None = None,
    goal_summaries: dict[str, str] | None = None,
) -> str | None:
    chat_completion = await _client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
                + "\n\n"
                + CHIME_IN_INSTRUCTIONS
                + _format_context(known_facts, goal_summaries),
            },
            {"role": "user", "content": f"Recent chat:\n{history}"},
        ],
        model=MODEL,
        temperature=TEMPERATURE,
        top_p=TOP_P,
    )
    text = chat_completion.choices[0].message.content.strip()
    if not text or text.upper() == "SKIP":
        return None
    return text


def _conversation_instructions(current_speaker: str) -> str:
    return (
        "You're in an ongoing back-and-forth in the group chat. You were just shown the last "
        "few messages, each line labeled 'name: message' - this is a group chat with several "
        "different people, not a 1:1 with one person. Names can change between lines; don't "
        "assume whoever spoke first is who you're still talking to.\n"
        f"The message you're replying to right now is from {current_speaker} (the last line in "
        f"the history). Respond to {current_speaker}'s message specifically, not to an earlier "
        "speaker. Keep responding in character - short, banter-y - like you're actually in the "
        "back-and-forth, not restarting the bit each time."
    )


async def get_conversation_response(
    history: str,
    current_speaker: str,
    known_facts: dict[str, list[str]] | None = None,
    goal_summaries: dict[str, str] | None = None,
) -> str:
    chat_completion = await _client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
                + "\n\n"
                + _conversation_instructions(current_speaker)
                + _format_context(known_facts, goal_summaries),
            },
            {"role": "user", "content": f"Recent chat:\n{history}"},
        ],
        model=MODEL,
        temperature=TEMPERATURE,
        top_p=TOP_P,
    )
    return chat_completion.choices[0].message.content


FACT_EXTRACTION_INSTRUCTIONS = (
    "You silently monitor a group chat for durable, memorable facts people mention about "
    "themselves - things worth remembering weeks or months later: trips, job offers/changes, "
    "moving somewhere, relationships starting or ending, major life events. Ignore small talk, "
    "jokes, goal-tracking messages, opinions, and anything trivial or already obvious.\n"
    "You'll be shown one message from {username}. If it contains a fact like that about "
    "{username} specifically, reply with ONLY that fact as one short third-person sentence "
    "(e.g. 'just got back from a trip to europe' or 'got a job offer from a startup'). "
    "If there's nothing worth remembering, reply with exactly: NONE"
)


async def extract_fact(username: str, content: str) -> str | None:
    chat_completion = await _client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": FACT_EXTRACTION_INSTRUCTIONS.format(username=username),
            },
            {"role": "user", "content": content},
        ],
        model=MODEL,
        temperature=EXTRACTION_TEMPERATURE,
    )
    text = chat_completion.choices[0].message.content.strip()
    if not text or text.upper() == "NONE":
        return None
    return text
