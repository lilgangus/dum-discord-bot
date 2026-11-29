from datetime import datetime

import discord
from discord import ui

from utility.scheduler import schedule_timed_tasks
from utility.storage import (
    DONE_CHANNEL,
    LOCAL_TZ,
    format_notify_date,
    parse_notify_when,
    save_todos,
    todos,
)


class DoneTaskSelect(ui.Select):
    def __init__(self, guild_id, channel_id):
        self.guild_id = guild_id
        self.channel_id = channel_id
        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        # Only show incomplete tasks
        incomplete_tasks = [task for task in channel_tasks if not task["done"]]
        options = [
            discord.SelectOption(
                label=f"#{task['id']} {task['name'][:50]}",
                value=str(i),
                description=task["details"][:100] if task["details"] else None
            )
            for i, task in enumerate(incomplete_tasks)
        ]
        super().__init__(placeholder="Select a task to mark as done...", options=options)

    async def callback(self, interaction: discord.Interaction):
        idx = int(self.values[0])
        guild_id = self.guild_id
        channel_id = self.channel_id

        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        incomplete_tasks = [task for task in channel_tasks if not task["done"]]
        task = incomplete_tasks[idx]
        task_id = task["id"]
        task["done"] = True
        save_todos()
        await interaction.response.send_message(f"Task #{task_id} marked as done: **{task['name']}**")
        await interaction.message.delete()


class DoneTaskView(ui.View):
    def __init__(self, guild_id, channel_id):
        super().__init__(timeout=60)
        self.add_item(DoneTaskSelect(guild_id, channel_id))

    async def on_timeout(self):
        pass


class EditTaskModal(ui.Modal):
    def __init__(self, guild_id, channel_id, task_id, task_name, task_details, notify_date=None, notify_time=None):
        super().__init__(title="Edit Task")
        self.guild_id = guild_id
        self.channel_id = channel_id
        self.task_id = task_id
        self.has_schedule = bool(notify_date or notify_time)

        self.name_input = ui.TextInput(
            label="Task Name",
            default=task_name,
            max_length=100
        )
        self.details_input = ui.TextInput(
            label="Details",
            default=task_details,
            style=discord.TextStyle.paragraph,
            required=False,
            max_length=500
        )
        self.add_item(self.name_input)
        self.add_item(self.details_input)

        if self.has_schedule:
            self.date_input = ui.TextInput(
                label="Due Date (YYYY-MM-DD)",
                default=notify_date or "",
                placeholder="2026-07-15",
                max_length=10,
            )
            self.time_input = ui.TextInput(
                label="Due Time (HH:MM, 24-hour)",
                default=notify_time or "00:00",
                placeholder="09:30",
                max_length=5,
            )
            self.add_item(self.date_input)
            self.add_item(self.time_input)

    async def on_submit(self, interaction: discord.Interaction):
        channel_tasks = todos.get(self.guild_id, {}).get(self.channel_id, [])
        for task in channel_tasks:
            if task["id"] == self.task_id:
                date_str = None
                time_str = None
                if self.has_schedule:
                    when = parse_notify_when(self.date_input.value, self.time_input.value)
                    if when is None:
                        await interaction.response.send_message(
                            "Invalid date or time. Use YYYY-MM-DD and HH:MM (24-hour).",
                            ephemeral=True,
                        )
                        return
                    date_str = when.date().isoformat()
                    time_str = when.strftime("%H:%M")
                    schedule_changed = (
                        date_str != task.get("notify_date")
                        or time_str != task.get("notify_time")
                    )
                    if schedule_changed and when <= datetime.now(LOCAL_TZ):
                        await interaction.response.send_message(
                            "That date and time is already past. Pick a future time (America/Los_Angeles).",
                            ephemeral=True,
                        )
                        return
                task["name"] = self.name_input.value
                task["details"] = self.details_input.value
                if date_str is not None and time_str is not None:
                    task["notify_date"] = date_str
                    task["notify_time"] = time_str
                save_todos()
                if self.has_schedule:
                    schedule_timed_tasks()
                date_text = format_notify_date(task.get("notify_date"), task.get("notify_time"))
                await interaction.response.send_message(
                    f"Task #{self.task_id} updated: **{task['name']}**{date_text}"
                )
                return


class EditTaskSelect(ui.Select):
    def __init__(self, guild_id, channel_id):
        self.guild_id = guild_id
        self.channel_id = channel_id
        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        options = [
            discord.SelectOption(
                label=f"#{task['id']} {task['name'][:50]}",
                value=str(i),
                description=task["details"][:100] if task["details"] else None
            )
            for i, task in enumerate(channel_tasks)
        ]
        super().__init__(placeholder="Select a task to edit...", options=options)

    async def callback(self, interaction: discord.Interaction):
        idx = int(self.values[0])
        guild_id = self.guild_id
        channel_id = self.channel_id

        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        task = channel_tasks[idx]
        modal = EditTaskModal(
            guild_id, channel_id, task["id"],
            task["name"], task["details"],
            task.get("notify_date"), task.get("notify_time"),
        )
        await interaction.response.send_modal(modal)
        await interaction.message.delete()


class EditTaskView(ui.View):
    def __init__(self, guild_id, channel_id):
        super().__init__(timeout=60)
        self.add_item(EditTaskSelect(guild_id, channel_id))

    async def on_timeout(self):
        pass


class RemoveTaskSelect(ui.Select):
    def __init__(self, guild_id, channel_id):
        self.guild_id = guild_id
        self.channel_id = channel_id
        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        options = [
            discord.SelectOption(
                label=f"#{task['id']} {task['name'][:50]}",
                value=str(i),
                description=task["details"][:100] if task["details"] else None
            )
            for i, task in enumerate(channel_tasks)
        ]
        # Allow selecting multiple tasks (up to 25, Discord's limit)
        max_selections = min(len(options), 25)
        super().__init__(
            placeholder="Select task(s) to remove...",
            options=options,
            min_values=1,
            max_values=max_selections
        )

    async def callback(self, interaction: discord.Interaction):
        indices = sorted([int(v) for v in self.values], reverse=True)
        guild_id = self.guild_id
        channel_id = self.channel_id

        # Get source channel name
        source_channel = interaction.guild.get_channel(channel_id)
        source_channel_name = source_channel.name if source_channel else f"Unknown ({channel_id})"

        channel_tasks = todos.get(guild_id, {}).get(channel_id, [])
        removed_tasks = []

        # Remove by index in reverse order to avoid shifting issues
        for i in indices:
            removed_tasks.append(channel_tasks.pop(i))
        removed_tasks.reverse()

        if removed_tasks:
            save_todos()

            # Post to done channel
            done_channel = discord.utils.get(interaction.guild.channels, name=DONE_CHANNEL)
            if done_channel:
                message = f"**Tasks Removed from #{source_channel_name}:**\n"
                for removed in removed_tasks:
                    status = "[x]" if removed["done"] else "[ ]"
                    details_text = f" - {removed['details']}" if removed["details"] else ""
                    message += f"{status} {removed['name']}{details_text}\n"
                await done_channel.send(message)

            # Send confirmation
            task_names = ", ".join([f"**{t['name']}**" for t in removed_tasks])
            await interaction.response.send_message(f"Removed {len(removed_tasks)} task(s): {task_names}")
            await interaction.message.delete()


class RemoveTaskView(ui.View):
    def __init__(self, guild_id, channel_id):
        super().__init__(timeout=60)
        self.add_item(RemoveTaskSelect(guild_id, channel_id))

    @ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel_button(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer()
        await interaction.message.delete()

    async def on_timeout(self):
        pass
