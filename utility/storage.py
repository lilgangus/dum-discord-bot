import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Bot configuration
TOKEN = os.getenv("DISCORD_TOKEN")
DATA_DIR = os.getenv("DATA_DIR", ".")
TODO_FILE = os.path.join(DATA_DIR, (sys.argv[1] if len(sys.argv) > 1 else "discord_bot_list") + ".json")
REMINDER_HOUR = 9
REMINDER_MINUTE = 0
REMINDER_MENTION = os.getenv("DISCORD_USERNAME_ID", "@everyone")
REMINDER_CHANNELS = ["to-do"]  # List of channel names to send daily reminders to
DONE_CHANNEL = "done-tasks"  # Channel to post removed/completed tasks
LOCAL_TZ = ZoneInfo("America/Los_Angeles")

# In-memory storage for todos (per guild, per channel)
# Structure: todos[guild_id][channel_id] = [tasks...]
todos = {}


def load_todos():
    """Load todos from file."""
    global todos
    if os.path.exists(TODO_FILE):
        try:
            with open(TODO_FILE, "r") as f:
                content = f.read().strip()
                if not content:
                    # File is empty, use empty dict
                    todos = {}
                    return
                data = json.loads(content)
                # Convert string keys back to integers (JSON stores keys as strings)
                todos = {
                    int(guild_id): {
                        int(channel_id): tasks
                        for channel_id, tasks in channels.items()
                    }
                    for guild_id, channels in data.items()
                }
        except json.JSONDecodeError:
            # Invalid JSON, start with empty todos
            print(f"Warning: Could not parse {TODO_FILE}, starting with empty todos")
            todos = {}


def save_todos():
    """Save todos to file."""
    with open(TODO_FILE, "w") as f:
        json.dump(todos, f, indent=2)


def parse_notify_when(notify_date: str, notify_time: str) -> datetime | None:
    """Parse YYYY-MM-DD and HH:MM into a local datetime, or None if either is invalid."""
    try:
        day = datetime.strptime(notify_date.strip(), "%Y-%m-%d").date()
        clock = datetime.strptime(notify_time.strip(), "%H:%M").time()
    except (AttributeError, ValueError):
        return None
    return datetime.combine(day, clock, tzinfo=LOCAL_TZ)


def format_notify_date(notify_date: str | None, notify_time: str | None = None) -> str:
    """Format a stored date and optional time for display, or empty string if unset."""
    if not notify_date:
        return ""
    when = f"{notify_date} {notify_time}" if notify_time else notify_date
    return f" (due {when})"


# Load existing todos on startup
load_todos()
