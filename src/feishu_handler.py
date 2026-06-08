"""
Feishu Message Handler
Handles incoming messages and events from Feishu
"""
import json
import logging
from typing import Dict, Any, Optional
import lark_oapi as lark
from lark_oapi.api.im.v1 import *
import httpx

from config.settings import settings
from src.session_manager import get_session_manager, ConversationSession
from src.claude_client import get_claude_client
from src.command_executor import CommandExecutor

logger = logging.getLogger(__name__)


class FeishuHandler:
    """Handles Feishu events and messages"""

    def __init__(self):
        """Initialize Feishu handler"""
        self.claude_client = get_claude_client()
        self.session_manager = get_session_manager()
        self.command_executor = CommandExecutor()

        # Initialize Feishu client
        self.client = lark.Client.builder() \
            .app_id(settings.feishu_app_id) \
            .app_secret(settings.feishu_app_secret) \
            .log_level(lark.LogLevel.INFO) \
            .build()

        logger.info("Feishu handler initialized")

    async def handle_message_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle incoming message event from Feishu

        Args:
            event: Feishu event data (new format with header + event)

        Returns:
            Dict with response data
        """
        try:
            # Extract message information
            # Support both new format (with header) and old format
            event_data = event.get("event", {})
            message = event_data.get("message", {})

            # Get sender information
            # New format: sender info is in event.message_properties.sender_id
            # Old format: sender info is in event.sender.sender_id.open_id
            sender = event_data.get("sender", {})
            sender_id = sender.get("sender_id", {})

            # If no sender_id, try to extract from message_properties (new format)
            if not sender_id:
                message_properties = event_data.get("message_properties", {})
                sender_id = {"open_id": message_properties.get("sender_id")}

            user_id = sender_id.get("open_id")

            # Get message content
            message_content = message.get("content", "")
            message_type = message.get("message_type", "")

            if not user_id:
                logger.error("No user_id found in event")
                return {"status": "error", "message": "Invalid user_id"}

            logger.info(f"Received message from user {user_id}: {message_type}")

            # Check rate limit
            allowed, error_msg = self.session_manager.check_rate_limit(user_id)
            if not allowed:
                await self.send_text_message(user_id, error_msg)
                return {"status": "success", "message": "Rate limit response sent"}

            # Handle different message types
            if message_type == "text":
                return await self.handle_text_message(user_id, message_content)

            elif message_type == "image":
                return await self.handle_image_message(user_id, message_content)

            else:
                await self.send_text_message(
                    user_id,
                    f"抱歉，暂不支持 {message_type} 类型的消息。请发送文本消息。"
                )
                return {"status": "success", "message": "Unsupported message type response sent"}

        except Exception as e:
            logger.error(f"Error handling message event: {e}", exc_info=True)
            return {"status": "error", "message": str(e)}

    async def handle_text_message(self, user_id: str, content: str) -> Dict[str, Any]:
        """Handle text message from user"""
        try:
            # Parse message content (Feishu wraps content in JSON)
            message_data = json.loads(content)
            text = message_data.get("text", "").strip()

            if not text:
                return {"status": "success", "message": "Empty message"}

            logger.info(f"Processing text message: {text}")

            # Check for commands
            if text.startswith("/"):
                return await self.handle_command(user_id, text)

            # Get or create session
            session = self.session_manager.get_session(user_id)

            # Add user message to session
            session.add_message("user", text)

            # Send "typing" indicator
            await self.send_text_message(user_id, "正在思考中...")

            # Get response from Claude
            messages = session.get_claude_format()
            success, response = await self.claude_client.send_message(
                messages,
                settings.system_prompt
            )

            if success:
                # Add assistant response to session
                session.add_message("assistant", response)

                # Send response to user
                await self.send_text_message(user_id, response)

                # Save session and increment usage
                self.session_manager.save_session(session)
                self.session_manager.increment_usage(user_id)

                logger.info(f"Successfully processed message for user {user_id}")
                return {"status": "success", "message": "Response sent"}
            else:
                await self.send_text_message(user_id, f"抱歉，处理您的请求时出错：{response}")
                return {"status": "error", "message": response}

        except json.JSONDecodeError:
            logger.error("Failed to parse message content JSON")
            await self.send_text_message(user_id, "消息格式错误，请重试。")
            return {"status": "error", "message": "Invalid message format"}
        except Exception as e:
            logger.error(f"Error processing text message: {e}", exc_info=True)
            await self.send_text_message(user_id, "处理消息时出现错误，请稍后再试。")
            return {"status": "error", "message": str(e)}

    async def handle_command(self, user_id: str, command: str) -> Dict[str, Any]:
        """Handle user commands"""
        command = command.lower().strip()

        if command == "/清空" or command == "/clear":
            # Clear conversation session
            if self.session_manager.clear_session(user_id):
                await self.send_text_message(user_id, "✅ 会话已清空。新的对话即将开始。")
            else:
                await self.send_text_message(user_id, "❌ 清空会话失败，请稍后再试。")
            return {"status": "success", "message": "Clear command handled"}

        elif command == "/状态" or command == "/status":
            # Show session statistics
            stats = self.session_manager.get_session_stats(user_id)
            message = f"📊 会话统计\n"
            message += f"• 今日调用: {stats['today_usage']}/{stats['daily_limit']}\n"
            message += f"• 历史消息: {stats['message_count']} 条\n"
            message += f"• 会话创建: {stats['session_updated'][:19]}"

            await self.send_text_message(user_id, message)
            return {"status": "success", "message": "Status command handled"}

        elif command == "/帮助" or command == "/help":
            # Show help message
            help_message = f"🤖 {settings.bot_name} 使用帮助\n\n"
            help_message += "可用命令:\n"
            help_message += "• /清空 或 /clear - 清空当前会话\n"
            help_message += "• /状态 或 /status - 查看使用统计\n"
            help_message += "• /帮助 或 /help - 显示此帮助信息\n"
            help_message += "• /电脑 - 显示可用的电脑操作命令\n\n"
            help_message += "使用方法:\n"
            help_message += "• 直接发送消息开始对话\n"
            help_message += "• 支持连续对话，自动保存上下文\n"
            help_message += "• 会话 {settings.redis_session_ttl // 3600} 小时后自动过期"

            await self.send_text_message(user_id, help_message)
            return {"status": "success", "message": "Help command handled"}

        elif command == "/电脑" or command == "/pc":
            # Show computer commands help
            help_text = self.command_executor.help_text()
            await self.send_text_message(user_id, help_text)
            return {"status": "success", "message": "Computer help shown"}

        elif command.startswith("/电脑 ") or command.startswith("/pc "):
            # Execute computer command
            return await self.handle_computer_command(user_id, command)

        else:
            await self.send_text_message(
                user_id,
                f"❌ 未知命令: {command}\n请使用 /帮助 查看可用命令。"
            )
            return {"status": "success", "message": "Unknown command handled"}

    async def handle_image_message(self, user_id: str, content: str) -> Dict[str, Any]:
        """Handle image message (placeholder for future implementation)"""
        await self.send_text_message(
            user_id,
            "🔍 图片识别功能开发中，敬请期待！"
        )
        return {"status": "success", "message": "Image handling not implemented"}

    async def send_text_message(self, user_id: str, text: str) -> bool:
        """
        Send text message to user

        Args:
            user_id: OpenID of the recipient
            text: Message content

        Returns:
            bool: Success status
        """
        try:
            # Truncate message if too long
            if len(text) > settings.max_message_length:
                text = text[:settings.max_message_length - 100] + "\n\n... (消息过长，已截断)"

            # Prepare message content
            content = json.dumps({"text": text})

            # Create request
            request_body = CreateMessageRequestBody.builder() \
                .receive_id(user_id) \
                .msg_type("text") \
                .content(content) \
                .build()

            request = CreateMessageRequest.builder() \
                .receive_id_type("open_id") \
                .request_body(request_body) \
                .build()

            # Send message
            logger.info(f"Sending message to user {user_id}. Content length: {len(text)}")
            response = self.client.im.v1.message.create(request)

            if not response.success():
                logger.error(f"Failed to send message: {response.msg}")
                return False

            logger.info(f"✓ Message successfully sent to user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Error sending message to user {user_id}: {e}", exc_info=True)
            return False

    def verify_event(self, event: Dict[str, Any]) -> bool:
        """
        Verify Feishu event signature

        Args:
            event: Feishu event data

        Returns:
            bool: Verification result
        """
        try:
            # Check for token in header (new format) or directly in event (old format)
            token = event.get("header", {}).get("token", "")
            if not token:
                token = event.get("token", "")

            is_valid = token == settings.feishu_verification_token
            if not is_valid:
                logger.warning(f"Token mismatch. Expected: {settings.feishu_verification_token[:10]}..., Got: {token[:10] if token else 'empty'}")
            return is_valid
        except Exception as e:
            logger.error(f"Error verifying event: {e}")
            return False


# Global handler instance
feishu_handler: Optional[FeishuHandler] = None


def get_feishu_handler() -> FeishuHandler:
    """Get global Feishu handler instance"""
    global feishu_handler
    if feishu_handler is None:
        feishu_handler = FeishuHandler()
    return feishu_handler

    async def handle_computer_command(self, user_id: str, command: str) -> Dict[str, Any]:
        """
        Handle computer operation commands

        Args:
            user_id: User ID
            command: Full command text (e.g., "/电脑 磁盘")

        Returns:
            Dict with response data
        """
        try:
            logger.info(f"Handling computer command from user {user_id}: {command}")

            # Parse command
            # Remove prefix (e.g., "/电脑 磁盘" -> "磁盘")
            command_text = command
            for prefix in ["/电脑 ", "/pc ", "/电脑", "/pc"]:
                if command.startswith(prefix):
                    command_text = command[len(prefix):].strip()
                    break

            logger.info(f"Parsed command text: '{command_text}'")

            # Check if user just typed "/电脑" without a specific command
            if not command_text or command_text == "/电脑" or command_text == "/pc":
                # Show help
                help_text = self.command_executor.help_text()
                await self.send_text_message(user_id, help_text)
                return {"status": "success", "message": "Computer help shown"}

            # Check permission
            allowed, error_msg = self.command_executor.check_permission(user_id)
            if not allowed:
                await self.send_text_message(user_id, f"❌ {error_msg}")
                return {"status": "error", "message": error_msg}

            # Parse command and args
            cmd_name, args = self.command_executor.parse_command(command_text)
            logger.info(f"Command: '{cmd_name}', Args: {args}")

            # Get the actual shell command
            shell_cmd = self.command_executor.get_command(cmd_name)

            if not shell_cmd:
                # Try to treat the whole text as a shell command (if it starts with common commands)
                first_word = command_text.split()[0] if command_text else ""
                if first_word in ['ls', 'pwd', 'whoami', 'date', 'echo', 'cat', 'which']:
                    # Allow simple commands
                    shell_cmd = command_text
                else:
                    await self.send_text_message(
                        user_id,
                        f"❌ 未知命令: {cmd_name}\n"
                        f"请使用 '/电脑' 查看可用的命令列表。\n"
                        f"或提供系统命令（如: ls, pwd, date）"
                    )
                    return {"status": "error", "message": f"Unknown command: {cmd_name}"}

            # Execute command
            await self.send_text_message(user_id, f"🖥️ 正在执行: {cmd_name}")

            success, output = await self.command_executor.execute_command(shell_cmd, user_id)

            if success:
                if output.strip():
                    # Format output for Feishu
                    formatted_output = f"✅ 命令 '{cmd_name}' 执行完成:\n\n```\n{output}\n```\n\n[⏱️ 输出长度: {len(output)} 字符]"
                    await self.send_text_message(user_id, formatted_output)
                else:
                    await self.send_text_message(user_id, f"✅ 命令 '{cmd_name}' 执行完成 (无输出)")
            else:
                await self.send_text_message(user_id, f"❌ 命令执行失败:\n\n{output}")

            return {"status": "success" if success else "error", "message": output}

        except Exception as e:
            logger.error(f"Error handling computer command: {e}", exc_info=True)
            await self.send_text_message(user_id, f"处理命令时出错: {str(e)}")
            return {"status": "error", "message": str(e)}

