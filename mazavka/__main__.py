"""Main entry point for the Webex bot."""

import asyncio
import logging
import argparse

from mazavka.bot import WebexBot
from mazavka.oauth import run_oauth_server
from mazavka.config import settings
from mazavka.handlers import register_handlers


def setup_logging():
    """Configure logging for the application."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper()),
        format=(
            "%(asctime)s "
            "- %(name)s "
            "- %(levelname)s "
            "- %(module)s "
            "- %(funcName)s:%(lineno)d "
            "- pid=%(process)d tid=%(thread)d "
            "- %(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def main():
    """Main function to run the bot."""
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("Initializing Webex Bot...")
    
    # Create bot instance
    parser = argparse.ArgumentParser(description="Mazavka Webex Bot")
    parser.add_argument("--oauth-only", action="store_true", help="Run only OAuth server")
    args = parser.parse_args()

    bot = WebexBot()
    register_handlers(bot)

    async def run_bot():
        try:
            await bot.run_forever()
        except KeyboardInterrupt:
            logger.info("Shutting down bot...")
        except Exception as e:
            logger.error(f"Fatal error in bot: {e}", exc_info=True)
        finally:
            await bot.stop()

    async def run_oauth():
        try:
            await run_oauth_server()
        except KeyboardInterrupt:
            logger.info("OAuth server stopped")
        except Exception as e:
            logger.error(f"Fatal error in OAuth server: {e}", exc_info=True)

    if args.oauth_only:
        await run_oauth()
    else:
        # Run both tasks concurrently with error isolation
        bot_task = asyncio.create_task(run_bot())
        oauth_task = asyncio.create_task(run_oauth())
        
        try:
            await asyncio.gather(bot_task, oauth_task, return_exceptions=True)
        except Exception as e:
            logger.error(f"Fatal error: {e}", exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())
