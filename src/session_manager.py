"""
Session Manager for Feishu Claude Bot
Manages conversation history and user sessions using Redis or in-memory storage
"""
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

try:
    from redis import Redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from config.settings import settings

logger = logging.getLogger(__name__)


class ConversationSession:
    """Represents a conversation session for a user"""

    def __init__(self, user_id: str):
        self.user_id = user_id
        self.messages: List[Dict[str, Any]] = []
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.call_count_today = 0  # Track daily usage

    def add_message(self, role: str, content: str, message_type: str = "text") -> None:
        """Add a message to the conversation"""
        message = {
            "role": role,
            "content": content,
            "type": message_type,
            "timestamp": datetime.now().isoformat()
        }
        self.messages.append(message)
        self.updated_at = datetime.now()

        # Keep only last N messages to avoid token limit
        if len(self.messages) > 20:
            self.messages = self.messages[-20:]

    def get_claude_format(self) -> List[Dict[str, str]]:
        """Get messages in Claude API format"""
        return [
            {"role": msg["role"], "content": msg["content"]}
            for msg in self.messages
        ]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "user_id": self.user_id,
            "messages": self.messages,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "call_count_today": self.call_count_today
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationSession":
        """Create session from dictionary"""
        session = cls(data["user_id"])
        session.messages = data.get("messages", [])
        session.created_at = datetime.fromisoformat(data.get("created_at", datetime.now().isoformat()))
        session.updated_at = datetime.fromisoformat(data.get("updated_at", datetime.now().isoformat()))
        session.call_count_today = data.get("call_count_today", 0)
        return session


class SessionManager:
    """Manages conversation sessions using Redis or in-memory storage"""

    def __init__(self):
        """Initialize session manager (Redis or in-memory)"""
        self.redis_enabled = getattr(settings, 'redis_enabled', False) and REDIS_AVAILABLE
        self.redis_client = None
        self.in_memory_sessions = {}
        self.in_memory_usage = {}

        if self.redis_enabled:
            try:
                self.redis_client = Redis(
                    host=settings.redis_host,
                    port=settings.redis_port,
                    db=settings.redis_db,
                    password=settings.redis_password,
                    decode_responses=True
                )
                # Test connection
                self.redis_client.ping()
                logger.info("Redis connection established successfully")
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {e}")
                logger.warning("Falling back to in-memory session manager")
                self.redis_enabled = False
        else:
            if not getattr(settings, 'redis_enabled', True):
                logger.warning("Redis disabled by configuration, using in-memory storage")
            elif not REDIS_AVAILABLE:
                logger.warning("Redis not available, using in-memory storage")
            logger.info("In-memory sessions initialized (single-instance only)")

    def _get_session_key(self, user_id: str) -> str:
        """Generate Redis key for user session"""
        return f"feishu_claude:session:{user_id}"

    def _get_usage_key(self, user_id: str, date: str) -> str:
        """Generate Redis key for daily usage tracking"""
        return f"feishu_claude:usage:{user_id}:{date}"

    def get_session(self, user_id: str) -> Optional[ConversationSession]:
        """Get or create a conversation session for user"""
        if self.redis_enabled:
            return self._get_session_redis(user_id)
        else:
            return self._get_session_memory(user_id)

    def _get_session_redis(self, user_id: str) -> Optional[ConversationSession]:
        """Get session from Redis"""
        try:
            session_key = self._get_session_key(user_id)
            session_data = self.redis_client.get(session_key)

            if session_data:
                session = ConversationSession.from_dict(json.loads(session_data))

                # Check if we need to reset daily call count
                today = datetime.now().strftime("%Y-%m-%d")
                if session.updated_at.strftime("%Y-%m-%d") != today:
                    session.call_count_today = 0

                return session
            else:
                # Create new session
                return ConversationSession(user_id)

        except Exception as e:
            logger.error(f"Error getting session for user {user_id}: {e}")
            return ConversationSession(user_id)  # Return new session as fallback

    def _get_session_memory(self, user_id: str) -> Optional[ConversationSession]:
        """Get session from in-memory storage"""
        session_data = self.in_memory_sessions.get(user_id)

        if session_data:
            if isinstance(session_data, dict):
                session = ConversationSession.from_dict(session_data)
            else:
                session = session_data

            # Check if we need to reset daily call count
            today = datetime.now().strftime("%Y-%m-%d")
            if session.updated_at.strftime("%Y-%m-%d") != today:
                session.call_count_today = 0

            return session
        else:
            # Create new session
            return ConversationSession(user_id)

    def save_session(self, session: ConversationSession) -> bool:
        """Save conversation session"""
        if self.redis_enabled:
            return self._save_session_redis(session)
        else:
            return self._save_session_memory(session)

    def _save_session_redis(self, session: ConversationSession) -> bool:
        """Save session to Redis"""
        try:
            session_key = self._get_session_key(session.user_id)
            session_data = json.dumps(session.to_dict())

            self.redis_client.setex(
                session_key,
                settings.redis_session_ttl,
                session_data
            )
            return True
        except Exception as e:
            logger.error(f"Error saving session for user {session.user_id}: {e}")
            return False

    def _save_session_memory(self, session: ConversationSession) -> bool:
        """Save session to in-memory storage"""
        try:
            self.in_memory_sessions[session.user_id] = session.to_dict()
            return True
        except Exception as e:
            logger.error(f"Error saving session in memory for user {session.user_id}: {e}")
            return False

    def check_rate_limit(self, user_id: str) -> tuple[bool, str]:
        """Check if user has exceeded daily rate limit"""
        if self.redis_enabled:
            return self._check_rate_limit_redis(user_id)
        else:
            return self._check_rate_limit_memory(user_id)

    def _check_rate_limit_redis(self, user_id: str) -> tuple[bool, str]:
        """Check rate limit using Redis"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            usage_key = self._get_usage_key(user_id, today)

            # Get or create usage counter
            current_usage = self.redis_client.get(usage_key)
            if current_usage is None:
                # Set with 24-hour expiration
                self.redis_client.setex(usage_key, 86400, "0")
                current_usage = 0
            else:
                current_usage = int(current_usage)

            if current_usage >= settings.daily_max_calls_per_user:
                remaining_hours = 24 - datetime.now().hour
                return False, f"您已达到今日使用上限 ({settings.daily_max_calls_per_user} 次)。请 {remaining_hours} 小时后再试。"

            return True, "OK"

        except Exception as e:
            logger.error(f"Error checking rate limit for user {user_id}: {e}")
            # Allow request to proceed if rate limit check fails
            return True, "OK"

    def _check_rate_limit_memory(self, user_id: str) -> tuple[bool, str]:
        """Check rate limit using in-memory storage"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            usage_key = f"{user_id}:{today}"

            current_usage = self.in_memory_usage.get(usage_key, 0)

            if current_usage >= settings.daily_max_calls_per_user:
                remaining_hours = 24 - datetime.now().hour
                return False, f"您已达到今日使用上限 ({settings.daily_max_calls_per_user} 次)。请 {remaining_hours} 小时后再试。"

            return True, "OK"

        except Exception as e:
            logger.error(f"Error checking rate limit for user {user_id}: {e}")
            return True, "OK"

    def increment_usage(self, user_id: str) -> bool:
        """Increment user's usage counter"""
        if self.redis_enabled:
            return self._increment_usage_redis(user_id)
        else:
            return self._increment_usage_memory(user_id)

    def _increment_usage_redis(self, user_id: str) -> bool:
        """Increment usage counter in Redis"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            usage_key = self._get_usage_key(user_id, today)

            # Increment counter
            self.redis_client.incr(usage_key)

            # Set expiration if it's a new key
            self.redis_client.expire(usage_key, 86400)

            return True
        except Exception as e:
            logger.error(f"Error incrementing usage for user {user_id}: {e}")
            return False

    def _increment_usage_memory(self, user_id: str) -> bool:
        """Increment usage counter in memory"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            usage_key = f"{user_id}:{today}"

            current_usage = self.in_memory_usage.get(usage_key, 0)
            self.in_memory_usage[usage_key] = current_usage + 1

            return True
        except Exception as e:
            logger.error(f"Error incrementing usage in memory for user {user_id}: {e}")
            return False

    def clear_session(self, user_id: str) -> bool:
        """Clear user's conversation session"""
        if self.redis_enabled:
            return self._clear_session_redis(user_id)
        else:
            return self._clear_session_memory(user_id)

    def _clear_session_redis(self, user_id: str) -> bool:
        """Clear session from Redis"""
        try:
            session_key = self._get_session_key(user_id)
            self.redis_client.delete(session_key)
            logger.info(f"Cleared session for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error clearing session for user {user_id}: {e}")
            return False

    def _clear_session_memory(self, user_id: str) -> bool:
        """Clear session from memory"""
        try:
            if user_id in self.in_memory_sessions:
                del self.in_memory_sessions[user_id]
            logger.info(f"Cleared session in memory for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error clearing session in memory for user {user_id}: {e}")
            return False

    def get_session_stats(self, user_id: str) -> Dict[str, Any]:
        """Get session statistics for a user"""
        session = self.get_session(user_id)
        today = datetime.now().strftime("%Y-%m-%d")

        if self.redis_enabled:
            usage_key = self._get_usage_key(user_id, today)
            today_usage = 0
            try:
                current_usage = self.redis_client.get(usage_key)
                if current_usage:
                    today_usage = int(current_usage)
            except:
                pass
        else:
            usage_key = f"{user_id}:{today}"
            today_usage = self.in_memory_usage.get(usage_key, 0)

        return {
            "user_id": user_id,
            "message_count": len(session.messages),
            "today_usage": today_usage,
            "daily_limit": settings.daily_max_calls_per_user,
            "session_created": session.created_at.isoformat(),
            "session_updated": session.updated_at.isoformat()
        }


# Global session manager instance
session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get global session manager instance"""
    global session_manager
    if session_manager is None:
        session_manager = SessionManager()
    return session_manager
