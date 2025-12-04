"""Command handlers for the Webex bot."""

import logging
import time
from typing import Any
import aiohttp

from mazavka.bot import WebexBot
from mazavka.cards import (
    create_form_card,
    create_info_card,
    create_menu_card,
    create_welcome_card,
    create_clean_range_card,
    create_clean_confirm_card,
    create_exodus_confirm_card,
)

# Exodus command and handlers
import asyncio

async def handle_exodus(bot: WebexBot, message: dict[str, Any], args: str):
    """Start exodus workflow: confirm removal of all members."""
    room_id = message["roomId"]
    # Only allow in group spaces
    if message.get("roomType") != "group":
        await bot.send_message(room_id, markdown="The 'exodus' command can only be used in a group space.")
        return
    
    # Get room details to check if moderated
    async with bot.session.get(f"{bot.api_base}/rooms/{room_id}") as resp:
        if resp.status != 200:
            await bot.send_message(room_id, markdown="Unable to verify room details.")
            return
        room_info = await resp.json()
    
    is_moderated = room_info.get("type") == "group" and room_info.get("isLocked", False)
    
    # List all memberships using bot token
    async with bot.session.get(f"{bot.api_base}/memberships", params={"roomId": room_id}) as mresp:
        if mresp.status != 200:
            await bot.send_message(room_id, markdown="Unable to list room members.")
            return
        data = await mresp.json()
        members = data.get("items", [])
    
    # Check if bot is a moderator
    bot_membership = None
    moderator_ids = []
    for m in members:
        if m.get("personId") == bot.bot_id:
            bot_membership = m
        if m.get("isModerator", False):
            moderator_ids.append(m.get("personId"))
    
    # If space is moderated and bot is not a moderator, request moderator status
    if is_moderated and bot_membership and not bot_membership.get("isModerator", False):
        if moderator_ids:
            # Mention all moderators
            mentions = " ".join([f"<@personId:{mod_id}>" for mod_id in moderator_ids])
            await bot.send_message(
                room_id,
                markdown=f"⚠️ This space is moderated. {mentions} Please make me a moderator so I can perform the exodus operation."
            )
        else:
            await bot.send_message(room_id, markdown="⚠️ This space is moderated but has no moderators. Cannot proceed with exodus.")
        return
    
    member_count = len(members)
    # Show confirmation card
    await bot.send_card(room_id, create_exodus_confirm_card(member_count), "Confirm Exodus")

async def handle_exodus_cancel(bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str):
    # No action needed, card will be deleted
    return

async def handle_exodus_confirm(bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str):
    message = await bot.get_message(message_id)
    if not message:
        return
    room_id = message["roomId"]
    
    # Get sender info for completion message
    async with bot.session.get(f"{bot.api_base}/people/{person_id}") as resp:
        if resp.status != 200:
            return
        sender_info = await resp.json()
    
    # List all memberships using bot token
    async with bot.session.get(f"{bot.api_base}/memberships", params={"roomId": room_id}) as mresp:
        if mresp.status != 200:
            await bot.send_message(room_id, markdown="Unable to list room members.")
            return
        data = await mresp.json()
        members = data.get("items", [])
    
    # Identify bot and non-bot memberships
    bot_id = bot.bot_id
    bot_membership = None
    non_bot_memberships = []
    for m in members:
        if m.get("personId") == bot_id:
            bot_membership = m
        else:
            non_bot_memberships.append(m)

    # Get space name BEFORE removing members
    space_name = None
    async with bot.session.get(f"{bot.api_base}/rooms/{room_id}") as resp_room:
        if resp_room.status == 200:
            space_name = (await resp_room.json()).get("title")

    # Remove all non-bot members first (in parallel) using bot token
    async def remove_member(membership_id):
        async with bot.session.delete(f"{bot.api_base}/memberships/{membership_id}") as resp:
            if resp.status not in (204, 404):
                logger.warning(f"Failed to remove membership {membership_id}: {resp.status}")
    
    await asyncio.gather(*(remove_member(m["id"]) for m in non_bot_memberships), return_exceptions=True)
    
    # Remove bot last
    if bot_membership:
        await remove_member(bot_membership["id"])

    # Only send completion message in 1-1 to requestor
    total_removed = len(non_bot_memberships) + (1 if bot_membership else 0)
    completion_message = f"✅ Exodus complete. Removed {total_removed} members from the space '{space_name or '[unknown]'}'."
    sender_email = sender_info.get("emails", [None])[0]
    if not sender_email:
        return
    # Send direct message using toPersonEmail
    payload = {"toPersonEmail": sender_email, "markdown": completion_message}
    async with bot.session.post(f"{bot.api_base}/messages", json=payload) as resp:
        if resp.status != 200:
            logger.error(f"Failed to send exodus completion direct message: {resp.status}")
from mazavka.oauth import get_token_store, get_tokens_for_org, refresh_access_token

logger = logging.getLogger(__name__)


async def handle_help(bot: WebexBot, message: dict[str, Any], args: str):
    """Handle the help command."""
    room_id = message["roomId"]
    
    help_text = """
**Available Commands:**

- **help** - Show this help message
- **hello** - Get a friendly greeting
- **card** - Display an interactive card
- **menu** - Show a menu with multiple options
- **form** - Display a feedback form
- **info** - Show an info card with a message

**Card Actions:**
You can also interact with the bot using the buttons on cards!
"""
    
    await bot.send_message(room_id, markdown=help_text)


async def handle_hello(bot: WebexBot, message: dict[str, Any], args: str):
    """Handle the hello command."""
    room_id = message["roomId"]
    person_email = message.get("personEmail", "there")
    
    await bot.send_message(
        room_id,
        markdown=f"Hello **{person_email}**! 👋 How can I help you today?",
    )


async def handle_card(bot: WebexBot, message: dict[str, Any], args: str):
    """Handle the card command."""
    room_id = message["roomId"]
    
    card = create_welcome_card()
    await bot.send_card(room_id, card, "Welcome Card")


async def handle_menu(bot: WebexBot, message: dict[str, Any], args: str):
    """Handle the menu command."""
    room_id = message["roomId"]
    
    options = [
        {"title": "Option 1", "action_id": "menu_option_1", "data": {"value": "1"}},
        {"title": "Option 2", "action_id": "menu_option_2", "data": {"value": "2"}},
        {"title": "Option 3", "action_id": "menu_option_3", "data": {"value": "3"}},
    ]
    
    card = create_menu_card(options)
    await bot.send_card(room_id, card, "Menu Card")


async def handle_form(bot: WebexBot, message: dict[str, Any], args: str):
    """Handle the form command."""
    room_id = message["roomId"]
    
    card = create_form_card()
    await bot.send_card(room_id, card, "Feedback Form")


async def handle_info(bot: WebexBot, message: dict[str, Any], args: str):
    """Handle the info command."""
    room_id = message["roomId"]
    
    message_text = args if args else "This is an informational message!"
    card = create_info_card("Information", message_text)
    await bot.send_card(room_id, card, "Info Card")


async def handle_clean(bot: WebexBot, message: dict[str, Any], args: str):
    """Start clean workflow with org and room checks."""
    room_id = message["roomId"]
    # 1. Must be group space
    if message.get("roomType") != "group":
        await bot.send_message(room_id, markdown="The 'clean' command can only be used in a group space.")
        return
    # 2. Sender org must have tokens and room owned by same org
    # Fetch sender profile to get orgId
    sender_id = message.get("personId")
    sender_org_id = None
    async with bot.session.get(f"{bot.api_base}/people/{sender_id}") as resp:
        if resp.status == 200:
            sender_org_id = (await resp.json()).get("orgId")
    if not sender_org_id:
        await bot.send_message(room_id, markdown="Unable to determine your organization.")
        return
    tokens = get_tokens_for_org(sender_org_id)
    if not tokens:
        await bot.send_message(room_id, markdown="Insufficient permissions: no authorization for your organization.")
        return
    # Check room ownership org via rooms/{roomId}.ownerId (organization id)
    async with bot.session.get(f"{bot.api_base}/rooms/{room_id}") as resp2:
        if resp2.status != 200:
            await bot.send_message(room_id, markdown="Unable to verify room ownership.")
            return
        room_info = await resp2.json()
        owner_id = room_info.get("ownerId")
    if not owner_id:
        await bot.send_message(room_id, markdown="Unable to determine room owner.")
        return
    # ownerId is the organization id for the space; compare with sender's orgId
    room_org_id = owner_id
    if room_org_id != sender_org_id:
        await bot.send_message(room_id, markdown="Insufficient permissions: room belongs to a different organization.")
        return
    # Show range selection form
    await bot.send_card(room_id, create_clean_range_card(), "Select range to clean")


async def ensure_membership(bot: WebexBot, room_id: str, access_token: str) -> bool:
    """Ensure the authorized user (by access_token) is a member of the room."""
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    async with aiohttp.ClientSession(headers=headers) as session:
        # Get the authorized user's personId
        async with session.get(f"{bot.api_base}/people/me") as me_resp:
            if me_resp.status != 200:
                return False
            me = await me_resp.json()
            person_id = me.get("id")
            if not person_id:
                return False
        # Try to create membership (idempotent behavior handled by API)
        payload = {"roomId": room_id, "personId": person_id}
        async with session.post(f"{bot.api_base}/memberships", json=payload) as m_resp:
            if m_resp.status == 200:
                return True
            # If already a member, API may return 409 or 400; treat as success
            text = await m_resp.text()
            if m_resp.status in (400, 409) and "already" in text.lower():
                return True
            return False


async def remove_membership(bot: WebexBot, room_id: str, access_token: str) -> None:
    """Remove the authorized user's membership from the room after operations."""
    headers = {"Authorization": f"Bearer {access_token}"}
    async with aiohttp.ClientSession(headers=headers) as session:
        # Identify membership id for this user in the room
        async with session.get(f"{bot.api_base}/memberships", params={"roomId": room_id}) as list_resp:
            if list_resp.status != 200:
                return
            data = await list_resp.json()
            items = data.get("items", [])
            # Get current user id
            async with session.get(f"{bot.api_base}/people/me") as me_resp:
                if me_resp.status != 200:
                    return
                me = await me_resp.json()
                person_id = me.get("id")
            membership_id = None
            for m in items:
                if m.get("personId") == person_id and m.get("roomId") == room_id:
                    membership_id = m.get("id")
                    break
        if membership_id:
            await session.delete(f"{bot.api_base}/memberships/{membership_id}")


# Card Action Handlers

async def handle_help_action(
    bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str
):
    """Handle the help action from a card."""
    # Get the room ID from the message
    message = await bot.get_message(message_id)
    if not message:
        return
    
    room_id = message["roomId"]
    
    help_card = create_info_card(
        "Help",
        "Use @mention with commands like: help, hello, card, menu, form, info",
    )
    await bot.send_card(room_id, help_card, "Help")


async def handle_example_action(
    bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str
):
    """Handle the example action from a card."""
    message = await bot.get_message(message_id)
    if not message:
        return
    
    room_id = message["roomId"]
    
    example_card = create_info_card(
        "Example",
        "This is an example card! You can create various types of interactive cards.",
        "Good",
    )
    await bot.send_card(room_id, example_card, "Example")


async def handle_submit_feedback(
    bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str
):
    """Handle feedback form submission."""
    message = await bot.get_message(message_id)
    if not message:
        return
    
    room_id = message["roomId"]
    
    name = inputs.get("name", "Anonymous")
    email = inputs.get("email", "N/A")
    feedback = inputs.get("feedback", "No feedback provided")
    rating = inputs.get("rating", "N/A")
    
    logger.info(f"Feedback received: {name} ({email}) - Rating: {rating}")
    logger.info(f"Feedback text: {feedback}")
    
    response_card = create_info_card(
        "Thank You!",
        f"Thanks **{name}** for your feedback! We appreciate your {rating}⭐ rating.",
        "Good",
    )
    await bot.send_card(room_id, response_card, "Thank you for your feedback!")


async def handle_menu_option(
    bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str
):
    """Handle menu option selection."""
    message = await bot.get_message(message_id)
    if not message:
        return
    
    room_id = message["roomId"]
    option_value = inputs.get("value", "unknown")
    
    response_card = create_info_card(
        "Selection Confirmed",
        f"You selected option: **{option_value}**",
    )
    await bot.send_card(room_id, response_card, f"Selected option {option_value}")


async def handle_clean_cancel(bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str):
    # Card will be deleted by bot automatically after action
    return


def _combine_datetime(date_str: str, time_str: str) -> str | None:
    if not date_str or not time_str:
        return None
    # Compose ISO 8601 UTC naive; Webex returns created in UTC ISO
    # Ensure milliseconds are present as .000Z
    return f"{date_str}T{time_str}:00.000Z"


async def _count_messages_in_range(bot: WebexBot, room_id: str, start_iso: str, end_iso: str, access_token: str) -> int:
    headers = {"Authorization": f"Bearer {access_token}"}
    count = 0
    params = {"roomId": room_id, "max": 100, "before": end_iso}
    async with aiohttp.ClientSession(headers=headers) as session:
        while True:
            async with session.get(f"{bot.api_base}/messages", params=params) as resp:
                if resp.status != 200:
                    break
                data = await resp.json()
                items = data.get("items", [])
                if not items:
                    break
                # Count within range
                for m in items:
                    created = m.get("created")
                    if created and start_iso <= created <= end_iso:
                        count += 1
                # If oldest in page is before start, we're done
                oldest_created = items[-1].get("created")
                if oldest_created and oldest_created < start_iso:
                    break
                # Continue backwards using beforeMessage
                params = {"roomId": room_id, "max": 100, "beforeMessage": items[-1]["id"]}
    return count


async def handle_clean_select(bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str):
    message = await bot.get_message(message_id)
    if not message:
        return
    room_id = message["roomId"]
    start_date = inputs.get("start_date")
    start_time = inputs.get("start_time")
    end_date = inputs.get("end_date")
    end_time = inputs.get("end_time")
    end_iso = _combine_datetime(end_date, end_time)
    # If start date/time is missing, treat as 'from beginning'
    if start_date and start_time:
        start_iso = _combine_datetime(start_date, start_time)
    else:
        start_iso = "0000-01-01T00:00:00.000Z"  # earliest possible ISO
    if not end_iso:
        await bot.send_message(room_id, markdown="Please select end date & time.")
        return
    # Determine org and tokens
    async with bot.session.get(f"{bot.api_base}/people/{person_id}") as resp:
        if resp.status != 200:
            return
        sender_org_id = (await resp.json()).get("orgId")
    tokens = get_tokens_for_org(sender_org_id)
    if not tokens:
        await bot.send_message(room_id, markdown="Authorization missing for your organization.")
        return
    # Refresh if expired
    now = int(time.time())
    if int(tokens.get("expires_at", 0)) <= now:
        refreshed = await refresh_access_token(sender_org_id)
        tokens = refreshed or tokens
    access_token = tokens.get("access_token")
    # Ensure membership before listing/deleting with user token
    await ensure_membership(bot, room_id, access_token)
    # Count messages in range
    num = await _count_messages_in_range(bot, room_id, start_iso, end_iso, access_token)
    summary = f"Range: {start_iso} to {end_iso}. Messages to delete: {num}."
    # Pass range in action data so confirm can use it
    card = create_clean_confirm_card(summary)
    card.setdefault("actions", [])
    for act in card["actions"]:
        if act.get("data", {}).get("action_id") == "clean_confirm":
            act.setdefault("data", {})
            act["data"]["start_iso"] = start_iso
            act["data"]["end_iso"] = end_iso
    await bot.send_card(room_id, card, "Confirm deletion")


async def handle_clean_confirm(bot: WebexBot, inputs: dict[str, Any], message_id: str, person_id: str):
    message = await bot.get_message(message_id)
    if not message:
        return
    room_id = message["roomId"]
    # Determine org and tokens
    async with bot.session.get(f"{bot.api_base}/people/{person_id}") as resp:
        if resp.status != 200:
            return
        sender_org_id = (await resp.json()).get("orgId")
    tokens = get_tokens_for_org(sender_org_id)
    if not tokens:
        await bot.send_message(room_id, markdown="Authorization missing for your organization.")
        return
    now = int(time.time())
    if int(tokens.get("expires_at", 0)) <= now:
        refreshed = await refresh_access_token(sender_org_id)
        tokens = refreshed or tokens
    access_token = tokens.get("access_token")
    # Ensure membership before deletion with user token
    await ensure_membership(bot, room_id, access_token)
    start_iso = inputs.get("start_iso")
    end_iso = inputs.get("end_iso")
    if not start_iso or not end_iso:
        await bot.send_message(room_id, markdown="Missing date/time range.")
        return
    # Delete messages using user token by walking backwards with before/beforeMessage
    deleted = 0
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"roomId": room_id, "max": 100, "before": end_iso}
    async with aiohttp.ClientSession(headers=headers) as session:
        while True:
            async with session.get(f"{bot.api_base}/messages", params=params) as resp2:
                if resp2.status != 200:
                    break
                data = await resp2.json()
                items = data.get("items", [])
                if not items:
                    break
                ids_to_delete = [m["id"] for m in items if m.get("created") and start_iso <= m["created"] <= end_iso]
                for mid in ids_to_delete:
                    async with session.delete(f"{bot.api_base}/messages/{mid}") as dresp:
                        if dresp.status == 204:
                            deleted += 1
                oldest_created = items[-1].get("created")
                if oldest_created and oldest_created < start_iso:
                    break
                params = {"roomId": room_id, "max": 100, "beforeMessage": items[-1]["id"]}
    await bot.send_message(room_id, markdown=f"Deleted {deleted} messages in the selected range.")
    # Remove membership for the authorized user after completion
    await remove_membership(bot, room_id, access_token)


def register_handlers(bot: WebexBot):
    """Register all command and action handlers with the bot."""
    # Command handlers
    bot.register_command("help", lambda msg, args: handle_help(bot, msg, args))
    bot.register_command("hello", lambda msg, args: handle_hello(bot, msg, args))
    bot.register_command("card", lambda msg, args: handle_card(bot, msg, args))
    bot.register_command("menu", lambda msg, args: handle_menu(bot, msg, args))
    bot.register_command("form", lambda msg, args: handle_form(bot, msg, args))
    bot.register_command("info", lambda msg, args: handle_info(bot, msg, args))
    bot.register_command("clean", lambda msg, args: handle_clean(bot, msg, args))
    bot.register_command("exodus", lambda msg, args: handle_exodus(bot, msg, args))

    # Card action handlers
    bot.register_action("help", lambda i, m, p: handle_help_action(bot, i, m, p))
    bot.register_action("example", lambda i, m, p: handle_example_action(bot, i, m, p))
    bot.register_action("submit_feedback", lambda i, m, p: handle_submit_feedback(bot, i, m, p))
    bot.register_action("menu_option_1", lambda i, m, p: handle_menu_option(bot, i, m, p))
    bot.register_action("menu_option_2", lambda i, m, p: handle_menu_option(bot, i, m, p))
    bot.register_action("menu_option_3", lambda i, m, p: handle_menu_option(bot, i, m, p))
    bot.register_action("clean_cancel", lambda i, m, p: handle_clean_cancel(bot, i, m, p))
    bot.register_action("clean_select", lambda i, m, p: handle_clean_select(bot, i, m, p))
    bot.register_action("clean_confirm", lambda i, m, p: handle_clean_confirm(bot, i, m, p))
    bot.register_action("exodus_cancel", lambda i, m, p: handle_exodus_cancel(bot, i, m, p))
    bot.register_action("exodus_confirm", lambda i, m, p: handle_exodus_confirm(bot, i, m, p))

    logger.info("All handlers registered")
