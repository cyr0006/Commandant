import asyncio
import re
import discord
from bot.commands import (
    cmd_complete,
    cmd_incomplete,
    cmd_prev,
    cmd_mark,
    cmd_weekly,
    cmd_monthly,
    cmd_alltime,
    cmd_help,
    cmd_ai,
    cmd_profile,
    cmd_forget,
)
from bot.tasks import register_tasks
from bot.chatter import (
    record_message,
    should_chime_in,
    mark_chimed,
    get_history_text,
    get_history_usernames,
    start_conversation,
    matches_conversation,
    advance_conversation,
)
from db.database import (
    check_weekly_missed_goals,
    add_user_fact,
    get_facts_for_usernames,
    get_weekly_summaries_for_usernames,
)
from persona.groq_client import get_chime_in_response, get_conversation_response, extract_fact

async def _extract_and_store_fact(user_id, username, content):
    try:
        fact = await extract_fact(username, content)
        if fact:
            add_user_fact(user_id, username, fact)
    except Exception as e:
        print(f"Fact extraction error: {e}")


class Client(discord.Client):
    async def on_ready(self):
        print(f'Logged on as {self.user}!')
        register_tasks(self)

    async def on_message(self, message):
        if message.author == self.user:
            return

        content = message.content.lower()
        user_id = str(message.author.id)
        username = message.author.name

        in_evidence = message.channel.name == "evidence"

        record_message(message.channel.id, username, message.content)

        if not in_evidence and message.content.strip() and not content.startswith("!"):
            asyncio.create_task(_extract_and_store_fact(user_id, username, message.content))

        if content.startswith("!prev") and in_evidence:
            await cmd_prev(message, user_id, username)

        elif re.search(r"\b(cum|goals complete|goals completed)\b", content) and in_evidence:
            await cmd_complete(message, user_id, username)

        elif ("goals incomplete" in content or "goals failed" in content) and in_evidence:
            await cmd_incomplete(message, user_id, username)
            over, count = check_weekly_missed_goals(user_id)
            if over:
                await message.channel.send(
                    f"⚠️ {username}, you've missed {count} days this week. Let's get back on track!"
                )

        elif content.startswith("!weekly"):
            await cmd_weekly(message)

        elif content.startswith("!monthly"):
            await cmd_monthly(message)

        elif content.startswith("!alltime"):
            await cmd_alltime(message)

        elif content.startswith("!help"):
            await cmd_help(message)

        elif content.startswith("!ai"):
            prompt = message.content[len("!ai"):].strip()
            await cmd_ai(message, prompt)

        elif content.startswith("!mark") and in_evidence:
            await cmd_mark(message, user_id, username, content)

        elif content.startswith("!check-tasks"):
            leaderboard = discord.utils.get(self.get_all_channels(), name="leaderboard")
            if leaderboard:
                await message.channel.send("✅ Checked and ran any pending scheduled tasks!")

        elif content.startswith("!profile"):
            await cmd_profile(message)

        elif content.startswith("!forget"):
            await cmd_forget(message)

        is_mentioned = self.user in message.mentions

        if matches_conversation(message.channel.id, message, is_mentioned):
            history_usernames = get_history_usernames(message.channel.id)
            known_facts = get_facts_for_usernames(history_usernames)
            goal_summaries = get_weekly_summaries_for_usernames(history_usernames)
            reply = await get_conversation_response(
                get_history_text(message.channel.id), username, known_facts, goal_summaries
            )
            if reply:
                sent = await message.channel.send(reply[:2000])
                record_message(message.channel.id, self.user.name, reply)
                advance_conversation(message.channel.id, sent.id)

        elif should_chime_in(message.channel.id):
            history_usernames = get_history_usernames(message.channel.id)
            known_facts = get_facts_for_usernames(history_usernames)
            goal_summaries = get_weekly_summaries_for_usernames(history_usernames)
            reply = await get_chime_in_response(
                get_history_text(message.channel.id), known_facts, goal_summaries
            )
            if reply:
                mark_chimed(message.channel.id)
                sent = await message.channel.send(reply[:2000])
                record_message(message.channel.id, self.user.name, reply)
                start_conversation(message.channel.id, sent.id)