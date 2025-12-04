"""Webex Bot with async websocket support."""

import asyncio
import json
import logging
import ssl
import uuid
from typing import Any, Callable

import aiohttp
import certifi
import websockets
from websockets.client import WebSocketClientProtocol
from websockets.exceptions import InvalidStatusCode

from mazavka.config import settings

logger = logging.getLogger(__name__)

# Webex device catalog URL
DEFAULT_U2C_URL = "https://u2c.wbx2.com/u2c/api/v1/catalog"

# Device registration data
DEVICE_DATA = {
    "deviceName": "mazavka-client",
    "deviceType": "DESKTOP",
    "localizedModel": "python",
    "model": "python",
    "name": "mazavka-bot",
    "systemName": "mazavka-bot",
    "systemVersion": "0.1",
}

# SSL context for secure websocket
ssl_context = ssl.create_default_context()
ssl_context.load_verify_locations(certifi.where())


class WebexBot:
    """Async Webex Bot with websocket support."""

    def __init__(self):
        self.token = settings.webex_bot_token
        self.bot_email = settings.webex_bot_email
        self.api_base = settings.webex_api_base
        self.tracking_id = f"mazavka_{uuid.uuid4()}"
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "trackingid": self.tracking_id,
        }
        self.ws: WebSocketClientProtocol | None = None
        self.session: aiohttp.ClientSession | None = None
        self.handlers: dict[str, Callable] = {}
        self.command_handlers: dict[str, Callable] = {}
        self.action_handlers: dict[str, Callable] = {}
        self.bot_id: str | None = None
        self.bot_name: str | None = None
        self.device_info: dict[str, Any] | None = None
        self.device_url: str | None = None
        self.running = False

    async def start(self):
        """Start the bot and connect to Webex."""
        logger.info("Starting Webex Bot...")
        self.running = True
        
        # Create HTTP session
        self.session = aiohttp.ClientSession(headers=self.headers)
        
        # Get bot info
        await self._get_bot_info()
        
        # Register webhooks for websocket device
        await self._register_device()
        
        logger.info(f"Bot {self.bot_email} is ready!")

    async def stop(self):
        """Stop the bot and cleanup resources."""
        logger.info("Stopping bot...")
        self.running = False
        
        if self.ws:
            await self.ws.close()
        
        if self.session:
            await self.session.close()
        
        logger.info("Bot stopped.")

    async def _get_bot_info(self):
        """Fetch bot's own information."""
        if not self.session:
            return
            
        async with self.session.get(f"{self.api_base}/people/me") as response:
            if response.status == 200:
                data = await response.json()
                self.bot_id = data["id"]
                self.bot_name = data.get("displayName") or data.get("nickName")
                logger.info(f"Bot ID: {self.bot_id}, Name: {self.bot_name}")
            else:
                logger.error(f"Failed to get bot info: {response.status}")

    async def _register_device(self):
        """Register websocket device for real-time events."""
        if not self.session:
            return
        
        # Get device URL from Webex catalog
        self.device_url = await self._get_device_url()
        
        # Register or get existing device
        self.device_info = await self._get_device_info()
        
        if self.device_info:
            logger.info(f"Device registered: {self.device_info.get('name')}")
        else:
            logger.error("Failed to register device")
            raise Exception("Could not register/get device info")
        
    async def _get_device_url(self) -> str:
        """Get device management URL from Webex catalog."""
        if not self.session:
            raise Exception("Session not initialized")
        
        params = {"format": "hostmap"}
        async with self.session.get(DEFAULT_U2C_URL, params=params) as response:
            if response.status == 401:
                logger.error("Unauthorized access. Check your bot token.")
                raise Exception("Unauthorized access")
            
            data = await response.json()
            wdm_url = data["serviceLinks"].get("wdm")
            logger.info(f"Device management URL: {wdm_url}")
            return wdm_url
    
    async def _get_device_info(self, check_existing: bool = True) -> dict[str, Any] | None:
        """Get or create device info from Webex."""
        if not self.session or not self.device_url:
            return None
        
        # Check for existing device
        if check_existing:
            logger.debug("Checking for existing device")
            try:
                async with self.session.get(f"{self.device_url}/devices") as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for device in data.get("devices", []):
                            if device["name"] == DEVICE_DATA["name"]:
                                logger.debug(f"Found existing device: {device['name']}")
                                return device
            except Exception as e:
                logger.warning(f"Error checking existing devices: {e}")
        
        # Create new device
        logger.info("Creating new device registration")
        async with self.session.post(
            f"{self.device_url}/devices", json=DEVICE_DATA
        ) as resp:
            if resp.status in (200, 201):
                device_info = await resp.json()
                logger.debug(f"Device created: {device_info}")
                return device_info
            else:
                logger.error(f"Failed to create device: {resp.status}")
                return None
    
    async def connect_websocket(self):
        """Connect to Webex websocket with retry logic."""
        if not self.device_info:
            raise Exception("Device info not available")
        
        ws_url = self.device_info.get("webSocketUrl")
        if not ws_url:
            raise Exception("No websocket URL in device info")
        
        logger.info(f"Connecting to websocket: {ws_url}")
        
        try:
            async with websockets.connect(
                ws_url,
                ssl=ssl_context,
                extra_headers=self.headers,
            ) as websocket:
                self.ws = websocket
                logger.info("Websocket connected")
                
                # Send authorization message
                auth_msg = {
                    "id": str(uuid.uuid4()),
                    "type": "authorization",
                    "data": {"token": f"Bearer {self.token}"},
                }
                await self.ws.send(json.dumps(auth_msg))
                logger.debug("Authorization sent")
                
                # Listen for messages
                await self._listen_websocket()
                
        except InvalidStatusCode as e:
            logger.error(f"Websocket handshake failed: {e.status_code}")
            if e.status_code == 404:
                logger.info("Device may be stale, refreshing...")
                self.device_info = await self._get_device_info(check_existing=False)
            raise
        except Exception as e:
            logger.error(f"Websocket connection error: {e}")
            raise

    async def _listen_websocket(self):
        """Listen for incoming websocket messages."""
        if not self.ws:
            return
            
        try:
            async for message in self.ws:
                try:
                    data = json.loads(message)
                    await self._handle_websocket_message(data)
                except json.JSONDecodeError:
                    logger.error(f"Invalid JSON received: {message}")
                except Exception as e:
                    logger.error(f"Error handling message: {e}")
                    
        except websockets.exceptions.ConnectionClosed:
            logger.warning("Websocket connection closed")

    async def _handle_websocket_message(self, data: dict[str, Any]):
        """Handle incoming websocket message."""
        logger.debug(f"Websocket message: {data}")
        
        # Handle different message types
        msg_type = data.get("type")
        if msg_type == "ack":
            logger.debug("Received ack from server")
            return
        
        event_type = data.get("data", {}).get("eventType")
        
        if event_type == "conversation.activity":
            activity = data.get("data", {}).get("activity")
            if activity:
                # Acknowledge the message
                await self._ack_message(data.get("id"))
                await self._process_activity(activity)

    async def _ack_message(self, message_id: str | None):
        """Acknowledge receipt of a websocket message."""
        if not message_id or not self.ws:
            return
        
        ack_msg = {
            "type": "ack",
            "messageId": message_id,
        }
        await self.ws.send(json.dumps(ack_msg))
        logger.debug(f"Acknowledged message: {message_id}")
    
    async def _get_base64_message_id(self, activity: dict[str, Any]) -> str | None:
        """Extract base64 message ID from activity for API calls."""
        if not self.session:
            return None
        
        activity_id = activity.get("id")
        verb = activity.get("verb")
        target = activity.get("target", {})
        
        conversation_url = target.get("url")
        conv_target_id = target.get("id")
        
        if not conversation_url or not conv_target_id:
            return None
        
        # Determine the resource type based on verb
        resource = "messages" if verb in ["post", "update"] else "attachment/actions"
        
        # Build the conversation message URL
        message_url = conversation_url.replace(
            f"conversations/{conv_target_id}",
            f"{resource}/{activity_id}",
        )
        
        # Fetch the conversation message
        async with self.session.get(message_url) as response:
            if response.status == 200:
                data = await response.json()
                return data.get("id")
            else:
                logger.error(f"Failed to get message ID: {response.status}")
                return None
    
    async def _process_activity(self, activity: dict[str, Any]):
        """Process a conversation activity."""
        verb = activity.get("verb")
        logger.debug(f"Processing activity with verb: {verb}")
        
        if verb == "post":
            # This is a new message
            await self._handle_message(activity)
        elif verb == "cardAction":
            # This is a card action submission
            await self._handle_card_action(activity)
        elif verb == "update":
            # This is a message update (e.g., file upload)
            await self._handle_message(activity)
        elif verb == "acknowledge":
            # A user acknowledged content (read receipts, etc.)
            await self._handle_acknowledge(activity)
        elif verb == "share":
            # File or content share updates
            await self._handle_share(activity)
        else:
            logger.debug(f"Unhandled activity verb: {verb}")

    async def _handle_message(self, activity: dict[str, Any]):
        """Handle incoming message."""
        # Get the base64 message ID for API calls
        message_id = await self._get_base64_message_id(activity)
        
        if not message_id:
            logger.warning("Could not extract message ID from activity")
            return
        
        # Fetch full message details
        message = await self.get_message(message_id)
        
        if not message:
            return
        
        logger.info(f"Received message: {message}")
        logger.info(f"Bot name: '{self.bot_name}', Bot email: '{self.bot_email}'")
            
        # Ignore messages from the bot itself
        if message.get("personEmail") == self.bot_email:
            return
            
        # Only respond to messages that mention the bot (in group rooms)
        mentioned_people = message.get("mentionedPeople", [])
        if self.bot_id and self.bot_id not in mentioned_people:
            # Check if it's a 1:1 room
            room_type = message.get("roomType")
            if room_type != "direct":
                return
        
        # Extract text and remove bot mention
        text = message.get("text", "").strip()
        room_type = message.get("roomType")
        
        logger.debug(f"Processing message text: '{text}', room_type: {room_type}, bot_name: '{self.bot_name}'")
        
        # In group rooms, strip leading @mention (appears as "@Bot Name" or "Bot Name" in text)
        if room_type == "group":
            # Try stripping display name mention (case-insensitive)
            # Webex may use full displayName or just firstName in text
            if self.bot_name:
                # Try full name first
                if text.lower().startswith(self.bot_name.lower()):
                    text = text[len(self.bot_name):].strip()
                    logger.debug(f"Stripped bot name, remaining text: '{text}'")
                elif text.lower().startswith(f"@{self.bot_name.lower()}"):
                    text = text[len(self.bot_name) + 1:].strip()
                    logger.debug(f"Stripped @bot name, remaining text: '{text}'")
                else:
                    # Try first name only (Webex shows first word if no conflict)
                    first_name = self.bot_name.split()[0] if " " in self.bot_name else self.bot_name
                    if text.lower().startswith(first_name.lower()):
                        text = text[len(first_name):].strip()
                        logger.debug(f"Stripped first name '{first_name}', remaining text: '{text}'")
                    elif text.lower().startswith(f"@{first_name.lower()}"):
                        text = text[len(first_name) + 1:].strip()
                        logger.debug(f"Stripped @first name '{first_name}', remaining text: '{text}'")
            # Try stripping email mention
            if self.bot_email and text.lower().startswith(self.bot_email.lower()):
                text = text[len(self.bot_email):].strip()
                logger.debug(f"Stripped email, remaining text: '{text}'")
            # Generic fallback: strip first word if it looks like a mention
            if text.startswith("@"):
                parts = text.split(maxsplit=1)
                if len(parts) > 1:
                    text = parts[1].strip()
                else:
                    text = ""
                logger.debug(f"Stripped @ mention, remaining text: '{text}'")
        
        # Process command
        await self._process_command(message, text)

    async def _handle_card_action(self, activity: dict[str, Any]):
        """Handle card action submission."""
        # Get the base64 attachment action ID
        attachment_action_id = await self._get_base64_message_id(activity)
        
        if not attachment_action_id:
            logger.warning("Could not extract attachment action ID")
            return
        
        # Fetch full attachment action details
        if not self.session:
            return
        
        async with self.session.get(
            f"{self.api_base}/attachment/actions/{attachment_action_id}"
        ) as response:
            if response.status != 200:
                logger.error(f"Failed to get attachment action: {response.status}")
                return
            
            attachment_action = await response.json()
        
        inputs = attachment_action.get("inputs", {})
        message_id = attachment_action.get("messageId")
        person_id = attachment_action.get("personId")
        
        logger.info(f"Card action from {person_id}: {inputs}")
        
        # Call registered card action handlers
        action_id = inputs.get("action_id")
        if action_id and action_id in self.action_handlers:
            await self.action_handlers[action_id](inputs, message_id, person_id)

        # Delete the original card message to avoid duplicates
        if message_id:
            await self.delete_message(message_id)

    async def _handle_acknowledge(self, activity: dict[str, Any]):
        """Handle acknowledge events (read receipts)."""
        # Currently, we only log acknowledge events for observability.
        actor = activity.get("actor", {}).get("emailAddress")
        obj_id = activity.get("object", {}).get("id")
        logger.debug(f"Acknowledge by {actor} for object {obj_id}")

    async def _handle_share(self, activity: dict[str, Any]):
        """Handle share events (file uploads or card references)."""
        # Track share id so subsequent update events can reference it
        self.share_id = activity.get("id")
        logger.debug(f"Recorded share_id: {self.share_id}")

        obj = activity.get("object", {})
        if obj.get("objectType") == "content" and obj.get("contentCategory") == "documents":
            files = obj.get("files", {}).get("items", [])
            for item in files:
                quarantine = item.get("malwareQuarantineState")
                if quarantine and quarantine != "safe":
                    logger.info("Shared file not safe; ignoring.")
                    return
        # No further action for share; subsequent update will be handled.

    async def _process_command(self, message: dict[str, Any], text: str):
        """Process text command."""
        room_id = message["roomId"]
        
        # Parse command
        parts = text.split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        args = parts[1] if len(parts) > 1 else ""
        
        # Call handler if registered
        if command in self.command_handlers:
            await self.command_handlers[command](message, args)
        else:
            # Default response
            await self.send_message(
                room_id,
                f"Unknown command: {command}. Try 'help' to see available commands.",
            )

    def register_command(self, name: str, handler: Callable):
        """Register a command handler."""
        self.command_handlers[name] = handler
        logger.info(f"Registered command: {name}")

    def register_action(self, name: str, handler: Callable):
        """Register a card action handler."""
        self.action_handlers[name] = handler
        logger.info(f"Registered action: {name}")

    async def get_message(self, message_id: str) -> dict[str, Any] | None:
        """Fetch message details by ID."""
        if not self.session:
            return None
            
        async with self.session.get(f"{self.api_base}/messages/{message_id}") as response:
            if response.status == 200:
                return await response.json()
            else:
                logger.error(f"Failed to get message {message_id}: {response.status}")
                return None

    async def send_message(
        self,
        room_id: str,
        text: str | None = None,
        markdown: str | None = None,
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        """Send a message to a room."""
        if not self.session:
            return None
            
        payload: dict[str, Any] = {"roomId": room_id}
        
        if text:
            payload["text"] = text
        if markdown:
            payload["markdown"] = markdown
        if attachments:
            payload["attachments"] = attachments
        
        async with self.session.post(
            f"{self.api_base}/messages",
            json=payload,
        ) as response:
            if response.status == 200:
                return await response.json()
            else:
                error = await response.text()
                logger.error(f"Failed to send message: {response.status} - {error}")
                return None

    async def send_card(
        self,
        room_id: str,
        card_content: dict[str, Any],
        fallback_text: str = "Card message",
    ) -> dict[str, Any] | None:
        """Send an Adaptive Card to a room."""
        attachment = {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": card_content,
        }
        
        return await self.send_message(
            room_id=room_id,
            text=fallback_text,
            attachments=[attachment],
        )

    async def delete_message(self, message_id: str) -> bool:
        """Delete a message by ID to remove old cards."""
        if not self.session:
            return False
        async with self.session.delete(f"{self.api_base}/messages/{message_id}") as response:
            if response.status == 204:
                logger.debug(f"Deleted message {message_id}")
                return True
            else:
                error = await response.text()
                logger.warning(
                    f"Failed to delete message {message_id}: {response.status} - {error}"
                )
                return False

    async def run_forever(self):
        """Run the bot indefinitely with automatic reconnection."""
        await self.start()
        
        try:
            while self.running:
                try:
                    # Connect to websocket and listen
                    await self.connect_websocket()
                except KeyboardInterrupt:
                    logger.info("Received keyboard interrupt")
                    break
                except Exception as e:
                    logger.error(f"Websocket error: {e}")
                    logger.info("Reconnecting in 5 seconds...")
                    await asyncio.sleep(5)
                    # Refresh device info before reconnecting
                    if self.device_url:
                        self.device_info = await self._get_device_info(check_existing=False)
        finally:
            await self.stop()
