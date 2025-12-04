import asyncio
import json
import logging
import os
import time
from typing import Any

import aiohttp
from aiohttp import web

from mazavka.config import settings

logger = logging.getLogger(__name__)

AUTH_BASE = "https://webexapis.com"
TOKEN_URL = f"{AUTH_BASE}/v1/access_token"
AUTHORIZE_URL = f"{AUTH_BASE}/v1/authorize"

SCOPES = [
	"spark-compliance:events_read",
	"spark-compliance:memberships_read",
	"spark-compliance:memberships_write",
	"spark-compliance:messages_read",
	"spark-compliance:messages_write",
	"spark-compliance:rooms_read",
	"spark-compliance:rooms_write",
	"spark-compliance:team_memberships_read",
	"spark-compliance:team_memberships_write",
	"spark-compliance:teams_read",
	"spark:people_read",
	"spark:kms",
]


def _load_tokens() -> dict[str, Any]:
	try:
		with open(settings.token_store_path, "r") as f:
			return json.load(f)
	except Exception:
		return {}


def _save_tokens(data: dict[str, Any]) -> None:
	path = settings.token_store_path
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w") as f:
		json.dump(data, f, indent=2)
	# Restrict file permissions to owner only (readable/writable)
	os.chmod(path, 0o600)


async def start_auth(request: web.Request) -> web.Response:
	if not settings.webex_client_id or not settings.webex_redirect_uri:
		return web.Response(text="Missing client_id or redirect_uri in settings", status=500)

	state = str(int(time.time()))
	scope_str = " ".join(SCOPES)
	params = {
		"client_id": settings.webex_client_id,
		"response_type": "code",
		"redirect_uri": settings.webex_redirect_uri,
		"scope": scope_str,
		"state": state,
	}
	# Build query string safely
	query = aiohttp.client_reqrep.URL.build(query=params).query_string
	url = AUTHORIZE_URL + "?" + query
	raise web.HTTPFound(url)


async def callback(request: web.Request) -> web.Response:
	code = request.query.get("code")
	state = request.query.get("state")
	if not code:
		return web.Response(text="Missing authorization code", status=400)

	if not settings.webex_client_id or not settings.webex_client_secret or not settings.webex_redirect_uri:
		return web.Response(text="OAuth settings incomplete", status=500)

	async with aiohttp.ClientSession() as session:
		data = {
			"grant_type": "authorization_code",
			"client_id": settings.webex_client_id,
			"client_secret": settings.webex_client_secret,
			"code": code,
			"redirect_uri": settings.webex_redirect_uri,
		}
		async with session.post(TOKEN_URL, data=data) as resp:
			if resp.status != 200:
				logger.error("Token exchange failed with status %s", resp.status)
				return web.Response(text="Token exchange failed. Please try again.", status=500)
			tokens = await resp.json()

	access_token = tokens.get("access_token")
	refresh_token = tokens.get("refresh_token")
	expires_in = int(tokens.get("expires_in") or 0)
	obtained_at = int(time.time())
	expires_at = obtained_at + expires_in

	headers = {"Authorization": f"Bearer {access_token}"}
	async with aiohttp.ClientSession(headers=headers) as session2:
		async with session2.get(f"{settings.webex_api_base}/people/me") as resp2:
			if resp2.status != 200:
				logger.error("Failed to fetch /people/me with status %s", resp2.status)
				return web.Response(text="Failed to fetch profile. Please try again.", status=500)
			me = await resp2.json()
			org_id = me.get("orgId")
			if not org_id:
				return web.Response(text="Missing orgId in profile", status=500)

	store = _load_tokens()
	store[org_id] = {
		"access_token": access_token,
		"refresh_token": refresh_token,
		"expires_at": expires_at,
		"obtained_at": obtained_at,
		"scope": SCOPES,
		"state": state,
	}
	_save_tokens(store)

	return web.Response(text=f"Authorized for orgId {org_id}. Tokens saved.")


def build_app() -> web.Application:
	app = web.Application()
	app.add_routes([
		web.get("/auth/start", start_auth),
		web.get("/auth/callback", callback),
	])
	return app


async def run_oauth_server():
	app = build_app()
	runner = web.AppRunner(app)
	await runner.setup()
	site = web.TCPSite(runner, settings.oauth_host, settings.oauth_port)
	logger.info("Starting OAuth server at http://%s:%s", settings.oauth_host, settings.oauth_port)
	await site.start()
	try:
		while True:
			await asyncio.sleep(3600)
	except asyncio.CancelledError:
		pass
	finally:
		await runner.cleanup()


def get_token_store() -> dict[str, Any]:
	"""Load the token store keyed by orgId."""
	return _load_tokens()


def save_token_store(store: dict[str, Any]) -> None:
	_save_tokens(store)


def get_tokens_for_org(org_id: str) -> dict[str, Any] | None:
	store = _load_tokens()
	return store.get(org_id)


async def refresh_access_token(org_id: str) -> dict[str, Any] | None:
	"""Refresh access token for org using its refresh_token."""
	store = _load_tokens()
	entry = store.get(org_id)
	if not entry:
		return None
	refresh_token = entry.get("refresh_token")
	if not refresh_token:
		return None
	async with aiohttp.ClientSession() as session:
		data = {
			"grant_type": "refresh_token",
			"client_id": settings.webex_client_id,
			"client_secret": settings.webex_client_secret,
			"refresh_token": refresh_token,
		}
		async with session.post(TOKEN_URL, data=data) as resp:
			if resp.status != 200:
				return None
			tokens = await resp.json()
	obtained_at = int(time.time())
	expires_in = int(tokens.get("expires_in") or 0)
	entry.update({
		"access_token": tokens.get("access_token"),
		"refresh_token": tokens.get("refresh_token", refresh_token),
		"obtained_at": obtained_at,
		"expires_at": obtained_at + expires_in,
	})
	store[org_id] = entry
	_save_tokens(store)
	return entry
