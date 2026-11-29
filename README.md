# Discord Todo Bot (not recommended for use :P)

Dum (no intelligence, no vibes) Discord bot for managing to-do lists with slash commands. Tasks are stored per channel; daily reminders post incomplete tasks to a configured channel and move completed ones to a "done" channel. `/timed_reminder` stores a date and time on the task and notifies in that same channel when the timeout for that task fires.
Main motiviation: wanted bot to selfhost

## Commands

| Command | Description |
|--------|-------------|
| `/add task` | Add a task (use `\|` for details, e.g. `Buy milk \| 2% gallon`) |
| `/timed_reminder` | Add a task that notifies at a date and time (`YYYY-MM-DD` and `HH:MM`, 24-hour) |
| `/list` | List tasks in this channel |
| `/listall` | List tasks from all channels |
| `/done` | Mark a task as completed |
| `/edit` | Edit a task's name, details, or reminder date and time |
| `/remove` | Delete task(s) |
| `/help` | Show help |

## Setup

### 1. Create a Discord application and bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications) → New Application.
2. Under **Bot**, create a bot and copy the **Token**.
3. Under **OAuth2 → URL Generator**, select scopes `bot` and `applications.commands`, then copy the generated URL and open it to invite the bot to your server.

### 2. Environment variables

Create a `.env` file in the project root:

```env
DISCORD_TOKEN=your_bot_token_here
```

Optional:

- `DISCORD_USERNAME_ID` – User or role ID to mention in daily reminders (default: `@everyone`).
- `DATA_DIR` – Directory for the todo JSON file (default: current directory; used by Docker as `/data`).

### 3. Run the bot

**Option A – Local (Python 3.11+)**

```bash
pip install -r docker/requirements.txt
python bot.py
```

**Option B – Docker**

```bash
chmod +x docker_startup.sh
./docker_startup.sh
```

This builds the image, runs the container, and mounts `.env` and a data directory. By default the todo file is `discord_bot_list.json` in the project directory. To use another path:

```bash
./docker_startup.sh /path/to/your_todos.json
```

- Logs: `docker logs -f discord-todo-bot`
- Stop: `docker stop discord-todo-bot`

**Cluster (Docker Swarm).** The service runs on `orion1`. `swarm_startup.sh` lives on the manager, `orion0`, and creates that service from `lilgangus/discord-todo-bot:latest`. To ship a new build, push the image, then update the service from `orion0` (`--force` makes Swarm pull `:latest` again; the env file and todo JSON stay mounted):

```bash
docker build -t discord-todo-bot -f docker/Dockerfile .
docker tag discord-todo-bot lilgangus/discord-todo-bot:latest
docker push lilgangus/discord-todo-bot:latest
```

```bash
docker service update --image lilgangus/discord-todo-bot:latest --force discord-todo-bot
```

### 4. Discord channels

Create these text channels (or adjust names in `utility/storage.py`):

- **to-do** – receives the daily 9:00 AM reminder of incomplete tasks (America/Los_Angeles).
- **done-tasks** – completed tasks are posted here when marked done or removed.

`/timed_reminder` can be used in any channel. The task is saved in that channel and notifies there once, at the chosen time (America/Los_Angeles). It is left out of the daily 9:00 AM list. On startup, and whenever a timed task is added or edited, the bot sets a timeout for that exact date and time.

No changes are needed in the [Discord Developer Portal](https://discord.com/developers/applications) if the bot is already invited with `bot` and `applications.commands` scopes. Slash commands work in any channel the bot can read. Ensure the bot has permission to send messages in channels where you want timed reminders.

## Requirements

- Python 3.11+ (local) or Docker
- `discord.py>=2.0.0`, `python-dotenv>=1.0.0`
