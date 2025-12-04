"""Example Adaptive Card templates for Webex Bot."""


def create_welcome_card() -> dict:
    """Create a welcome card with buttons."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {
                "type": "TextBlock",
                "text": "Welcome to Mazavka Bot! 🤖",
                "weight": "Bolder",
                "size": "Large",
            },
            {
                "type": "TextBlock",
                "text": "I'm here to help you with various tasks. Choose an option below:",
                "wrap": True,
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Get Help",
                "data": {"action_id": "help", "action": "show_help"},
            },
            {
                "type": "Action.Submit",
                "title": "Show Example",
                "data": {"action_id": "example", "action": "show_example"},
            },
        ],
    }


def create_form_card() -> dict:
    """Create a form card with input fields."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {
                "type": "TextBlock",
                "text": "Feedback Form",
                "weight": "Bolder",
                "size": "Large",
            },
            {
                "type": "Input.Text",
                "id": "name",
                "placeholder": "Your name",
                "label": "Name",
            },
            {
                "type": "Input.Text",
                "id": "email",
                "placeholder": "your.email@example.com",
                "label": "Email",
                "style": "Email",
            },
            {
                "type": "Input.Text",
                "id": "feedback",
                "placeholder": "Enter your feedback here...",
                "label": "Feedback",
                "isMultiline": True,
            },
            {
                "type": "Input.ChoiceSet",
                "id": "rating",
                "label": "Rating",
                "style": "compact",
                "choices": [
                    {"title": "⭐ Poor", "value": "1"},
                    {"title": "⭐⭐ Fair", "value": "2"},
                    {"title": "⭐⭐⭐ Good", "value": "3"},
                    {"title": "⭐⭐⭐⭐ Very Good", "value": "4"},
                    {"title": "⭐⭐⭐⭐⭐ Excellent", "value": "5"},
                ],
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Submit Feedback",
                "data": {"action_id": "submit_feedback", "action": "submit"},
            }
        ],
    }


def create_info_card(title: str, message: str, color: str = "Accent") -> dict:
    """Create a simple information card."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {
                "type": "ColumnSet",
                "columns": [
                    {
                        "type": "Column",
                        "width": "auto",
                        "items": [
                            {
                                "type": "Image",
                                "url": "https://adaptivecards.io/content/info.png",
                                "size": "Small",
                            }
                        ],
                    },
                    {
                        "type": "Column",
                        "width": "stretch",
                        "items": [
                            {
                                "type": "TextBlock",
                                "text": title,
                                "weight": "Bolder",
                                "color": color,
                            },
                            {
                                "type": "TextBlock",
                                "text": message,
                                "wrap": True,
                            },
                        ],
                    },
                ],
            }
        ],
    }


def create_menu_card(options: list[dict[str, str]]) -> dict:
    """Create a menu card with multiple action buttons.
    
    Args:
        options: List of dicts with 'title', 'action_id', and optional 'data'
    """
    actions = []
    for option in options:
        action = {
            "type": "Action.Submit",
            "title": option["title"],
            "data": {
                "action_id": option["action_id"],
                **option.get("data", {}),
            },
        }
        actions.append(action)
    
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {
                "type": "TextBlock",
                "text": "Select an Action",
                "weight": "Bolder",
                "size": "Medium",
            }
        ],
        "actions": actions,
    }


def create_clean_range_card() -> dict:
    """Card to select start/end date and time for cleaning."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {"type": "TextBlock", "text": "Select date & time range", "weight": "Bolder", "size": "Medium"},
            {"type": "TextBlock", "text": "You may leave the start date empty to delete everything up to the end date.", "wrap": True, "color": "Accent"},
            {"type": "Input.Date", "id": "start_date", "label": "Start date (optional)"},
            {"type": "Input.Time", "id": "start_time", "label": "Start time (optional)"},
            {"type": "Input.Date", "id": "end_date", "label": "End date"},
            {"type": "Input.Time", "id": "end_time", "label": "End time"},
        ],
        "actions": [
            {"type": "Action.Submit", "title": "Cancel", "data": {"action_id": "clean_cancel"}},
            {"type": "Action.Submit", "title": "Select", "data": {"action_id": "clean_select"}},
        ],
    }


def create_clean_confirm_card(summary: str) -> dict:
    """Confirmation card displaying range and number of messages."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {"type": "TextBlock", "text": "Confirm deletion", "weight": "Bolder", "size": "Medium"},
            {"type": "TextBlock", "text": summary, "wrap": True},
            {"type": "TextBlock", "text": "Warning: messages in range will be deleted.", "color": "Warning", "wrap": True},
        ],
        "actions": [
            {"type": "Action.Submit", "title": "Cancel", "data": {"action_id": "clean_cancel"}},
            {"type": "Action.Submit", "title": "Confirm", "data": {"action_id": "clean_confirm"}},
        ],
    }

def create_exodus_confirm_card(member_count: int) -> dict:
    """Confirmation card for exodus command."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.3",
        "body": [
            {"type": "TextBlock", "text": "Exodus: Remove All Members", "weight": "Bolder", "size": "Medium"},
            {"type": "TextBlock", "text": f"This will remove **all {member_count} members** from this space, including the bot itself. This action is irreversible.", "wrap": True},
            {"type": "TextBlock", "text": "Are you sure you want to proceed?", "color": "Warning", "wrap": True},
        ],
        "actions": [
            {"type": "Action.Submit", "title": "Cancel", "data": {"action_id": "exodus_cancel"}},
            {"type": "Action.Submit", "title": "Confirm Exodus", "data": {"action_id": "exodus_confirm"}},
        ],
    }
