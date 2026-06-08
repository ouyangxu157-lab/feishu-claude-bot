"""
Main application for Feishu Claude Bot
FastAPI server that handles Feishu events and webhooks
"""
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import uvicorn

from config.settings import settings
from src.feishu_handler import get_feishu_handler

# Configure logging
def setup_logging():
    """Setup application logging"""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('logs/app.log', encoding='utf-8')
        ]
    )


# Startup and shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("=" * 50)
    logger.info("Feishu Claude Bot 正在启动...")
    logger.info(f"环境: {settings.log_level}")
    logger.info(f"监听: {settings.host}:{settings.port}")
    logger.info(f"Claude 模型: {settings.claude_model}")
    logger.info("=" * 50)

    yield

    # Shutdown
    logger.info("Feishu Claude Bot 正在关闭...")


# Create FastAPI app
app = FastAPI(
    title="Feishu Claude Bot",
    description="飞书 Claude 聊天机器人 API",
    version="1.0.0",
    lifespan=lifespan
)

# Initialize handler
feishu_handler = get_feishu_handler()


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "Feishu Claude Bot",
        "version": "1.0.0"
    }


@app.get("/health")
async def health():
    """Detailed health check endpoint"""
    return {
        "status": "healthy",
        "claude_model": settings.claude_model,
        "bot_name": settings.bot_name
    }


@app.post("/webhook/event")
async def handle_feishu_event(request: Request):
    """
    Handle Feishu webhook events

    This endpoint receives all events from Feishu including:
    - Messages
    - Events
    - Callbacks
    """
    try:
        # Get raw request data
        raw_body = await request.body()
        logger = logging.getLogger(__name__)
        logger.info(f"=== Received raw webhook request ===")
        logger.info(f"Raw body: {raw_body.decode()[:500]}")  # Log first 500 chars

        event_data = await request.json()
        logger.info(f"Parsed JSON. Type: {event_data.get('type', 'unknown')}")
        logger.info(f"Full event keys: {list(event_data.keys())}")
        if 'token' in event_data:
            logger.info(f"Token present: {event_data['token'][:10]}...")
        else:
            logger.warning("No token field in event!")

        # Handle verification request (首次配置 webhook 时使用)
        if event_data.get("type") == "url_verification":
            challenge = event_data.get("challenge")
            logger.info(f"Handling URL verification request. Challenge: {challenge}")
            return JSONResponse(content={"challenge": challenge})

        # Verify event token
        if not feishu_handler.verify_event(event_data):
            logger.warning(f"Event verification failed for event type: {event_data.get('type', 'unknown')}")
            raise HTTPException(status_code=401, detail="Invalid verification token")

        # Handle message events
        # Check event_type in header (new format) or event.type (old format)
        header = event_data.get("header", {})
        event_type = header.get("event_type", "")

        if not event_type:
            event_type = event_data.get("event", {}).get("type", "")

        if event_type == "im.message.receive_v1":  # New format
            result = await feishu_handler.handle_message_event(event_data)
            return JSONResponse(content=result)
        elif event_type == "message":  # Old format
            result = await feishu_handler.handle_message_event(event_data)
            return JSONResponse(content=result)

        # Handle other event types as needed
        logger.info(f"Unhandled event type: {event_type}")
        return JSONResponse(content={"status": "success", "message": "Event received"})

    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Error handling Feishu event: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/webhook/card")
async def handle_feishu_card(request: Request):
    """Handle Feishu card events (for interactive cards)"""
    try:
        # TODO: Implement card event handling if needed
        event_data = await request.json()
        logger = logging.getLogger(__name__)
        logger.info(f"Received card event: {event_data}")
        return JSONResponse(content={"status": "success"})
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Error handling card event: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Global HTTP exception handler"""
    logger = logging.getLogger(__name__)
    logger.error(f"HTTP {exc.status_code}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "message": exc.detail,
            "path": request.url.path
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger = logging.getLogger(__name__)
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "Internal server error",
            "path": request.url.path
        }
    )


def main():
    """Main entry point"""
    # Run the server
    uvicorn.run(
        "src.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,  # Enable auto-reload for development
        log_level=settings.log_level.lower()
    )


if __name__ == "__main__":
    main()
