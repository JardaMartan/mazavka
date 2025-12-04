# Mazavka Webex Bot

Mazavka is an async Python Webex bot with websocket support and Adaptive Cards UI. It supports multi-tenant OAuth, message cleaning, and space management.

## Features
- Real-time Webex events via Mercury websocket
- Adaptive Cards UI (buttons, forms)
- Multi-tenant OAuth code grant flow
- Message cleaning and space exodus commands
- Docker and docker-compose support

## Usage

### Local
```sh
poetry install
cp .env.example .env
poetry run python -m mazavka
```

### Docker Compose
```sh
docker-compose up --build
```

## Environment
- Configure `.env` with Webex credentials and settings
- Tokens are stored in `data/tokens.json`

## OAuth
- OAuth server runs on port 8080
- Use `/auth/start` to begin authorization

## Commands
- `help`, `hello`, `card`, `menu`, `form`, `info`, `clean`, `exodus`

## License
MIT
