import asyncio
from datetime import datetime

from utility.storage import LOCAL_TZ, REMINDER_MENTION, todos

# One timeout per timed task, aimed at that task's exact date and time.
_bot = None
_handles = []


def bind_bot(bot):
    """Keep the running bot so a timeout can post into Discord."""
    global _bot
    _bot = bot


def schedule_timed_tasks():
    """Arm one timeout for each unfinished task that has a specific date and time."""
    global _handles
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return

    for handle in _handles:
        handle.cancel()
    _handles = []

    now = datetime.now(LOCAL_TZ)

    for guild_id, channels in todos.items():
        for channel_id, tasks in channels.items():
            for task in tasks:
                if task.get("done"):
                    continue
                notify_date = task.get("notify_date")
                notify_time = task.get("notify_time")
                if not notify_date or not notify_time:
                    continue
                target = _parse_when(notify_date, notify_time)
                if target is None:
                    continue
                delay = (target - now).total_seconds()
                if delay < -2:
                    continue
                _handles.append(loop.call_later(
                    max(delay, 0),
                    _fire,
                    guild_id,
                    channel_id,
                    task["id"],
                    notify_date,
                    notify_time,
                ))


def _parse_when(notify_date: str, notify_time: str) -> datetime | None:
    try:
        day = datetime.strptime(notify_date, "%Y-%m-%d").date()
        clock = datetime.strptime(notify_time, "%H:%M").time()
    except (TypeError, ValueError):
        return None
    return datetime.combine(day, clock, tzinfo=LOCAL_TZ)


def _fire(guild_id, channel_id, task_id, notify_date, notify_time):
    asyncio.create_task(
        send_timed_reminder(guild_id, channel_id, task_id, notify_date, notify_time)
    )


async def send_timed_reminder(guild_id, channel_id, task_id, notify_date, notify_time):
    """Notify the channel for one timed task, if it is still due at this time."""
    if _bot is None:
        return
    try:
        guild = _bot.get_guild(guild_id)
        channel = guild.get_channel(channel_id) if guild else None
        if channel is None:
            return

        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        task = next((item for item in channel_tasks if item["id"] == task_id), None)
        if task is None or task.get("done"):
            return
        if task.get("notify_date") != notify_date:
            return
        if task.get("notify_time") != notify_time:
            return

        mention = f"<@{REMINDER_MENTION}>" if REMINDER_MENTION.isdigit() else REMINDER_MENTION
        details_text = f" - {task['details']}" if task["details"] else ""
        message = (
            f"{mention} #{task['id']} **{task['name']}**{details_text} "
            f"(due {notify_date} {notify_time})"
        )
        await channel.send(message)
    except Exception as exc:
        print(f"Timed reminder failed for task {task_id}: {exc}")
