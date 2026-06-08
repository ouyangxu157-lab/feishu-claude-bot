"""
Claude API Client for Feishu Bot
Handles communication with Anthropic's Claude API
"""
import logging
from typing import List, Dict, Any, Optional
import anthropic
from anthropic import AsyncAnthropic

from config.settings import settings

logger = logging.getLogger(__name__)


class ClaudeClient:
    """Client for interacting with Claude API"""

    def __init__(self):
        """Initialize Claude client"""
        self.client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self.model = settings.claude_model
        self.max_tokens = settings.max_tokens
        self.temperature = settings.temperature

        logger.info(f"Claude client initialized with model: {self.model}")

    async def send_message(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None
    ) -> tuple[bool, str]:
        """
        Send messages to Claude and get response

        Args:
            messages: List of messages in format [{"role": "user"|"assistant", "content": "..."}]
            system_prompt: Optional system prompt

        Returns:
            tuple: (success, response_text)
        """
        try:
            # Use provided system prompt or default from settings
            system = system_prompt or settings.system_prompt

            logger.info(f"Sending {len(messages)} messages to Claude API")

            # Call Claude API
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=system,
                messages=messages
            )

            # Extract response text
            if response.content and len(response.content) > 0:
                response_text = response.content[0].text
                logger.info(f"Received response from Claude (length: {len(response_text)})")
                return True, response_text
            else:
                logger.warning("Empty response from Claude API")
                return False, "抱歉，我没有收到有效的回复。"

        except anthropic.APIError as e:
            logger.error(f"Claude API error: {e}")
            return False, self._format_api_error(e)

        except anthropic.RateLimitError as e:
            logger.error(f"Rate limit error: {e}")
            return False, "请求过于频繁，请稍后再试。"

        except Exception as e:
            logger.error(f"Unexpected error calling Claude API: {e}", exc_info=True)
            return False, "抱歉，处理您的请求时出现了错误。"

    def _format_api_error(self, error: anthropic.APIError) -> str:
        """Format API error message for user"""
        error_msg = str(error)

        if "context_length_exceeded" in error_msg:
            return "对话内容过长，请清空会话后重试。"

        if "invalid_api_key" in error_msg:
            return "API 密钥配置错误，请联系管理员。"

        if "insufficient_quota" in error_msg:
            return "API 配额不足，请联系管理员。"

        return "处理请求时出现错误，请稍后再试。"

    async def get_available_models(self) -> List[str]:
        """Get list of available models (for admin features)"""
        try:
            # List available models
            # Note: Actual implementation depends on Anthropic API capabilities
            return ["claude-sonnet-4-6", "claude-opus-4-6", "claude-haiku-4-5-20251001"]
        except Exception as e:
            logger.error(f"Error getting available models: {e}")
            return [self.model]


# Global Claude client instance
claude_client: Optional[ClaudeClient] = None


def get_claude_client() -> ClaudeClient:
    """Get global Claude client instance"""
    global claude_client
    if claude_client is None:
        claude_client = ClaudeClient()
    return claude_client
