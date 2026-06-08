"""
Secure Command Executor for Feishu Bot
Executes predefined safe commands with timeout and output limits
"""
import asyncio
import logging
import subprocess
import shlex
from typing import Dict, List, Tuple, Optional
from datetime import datetime

from config.settings import settings

logger = logging.getLogger(__name__)


class CommandExecutor:
    """Secure command executor with whitelist and safety controls"""

    # Authorized user (only this user can execute commands)
    AUTHORIZED_USER = "ou_12732dd79b7ccc32812d117b54f497af"

    # Command whitelist - mapping of safe commands
    COMMAND_WHITELIST = {
        "状态": "查看系统状态",
        "内存": "free -h",
        "磁盘": "df -h",
        "时间": "date",
        "进程": "ps aux | head -20",
        "负载": "uptime",
        "日志": "tail -n 50 /Users/oytx/feishu-claude-bot/logs/app.log",
        "网络": "netstat -an | head -20",
        "目录": "ls -lh /Users/oytx/feishu-claude-bot",
        "配置": "cat /Users/oytx/feishu-claude-bot/.env | grep -v 'SECRET\|API_KEY'",
        "温度": "sysctl -n machdep.xcpm.cpu_thermal_level 2>/dev/null || echo 'Temperature monitoring not available'",
    }

    # Admin commands (more sensitive, require additional confirmation)
    ADMIN_COMMANDS = {
        "重启": "echo 'Service restart required. Please run manually: cd /Users/oytx/feishu-claude-bot && pkill -f main.py && python3 src/main.py'",
        "更新": "cd /Users/oytx/feishu-claude-bot && git pull 2>/dev/null || echo 'Git not configured'",
    }

    def __init__(self):
        """Initialize command executor"""
        self.execution_history = []

    def check_permission(self, user_id: str) -> Tuple[bool, str]:
        """
        Check if user is authorized to execute commands

        Args:
            user_id: User's open_id

        Returns:
            Tuple[bool, str]: (is_allowed, message)
        """
        if user_id == self.AUTHORIZED_USER:
            return True, "OK"
        else:
            return False, "您没有权限执行系统命令。请联系管理员。"

    def parse_command(self, text: str) -> Tuple[str, List[str]]:
        """
        Parse command from text

        Args:
            text: Full command text (e.g., "/执行 磁盘" or "/exec df -h")

        Returns:
            Tuple[command_name, args]
        """
        # Remove command prefix
        text = text.strip()

        # Split into parts
        parts = text.split()
        if not parts:
            return "", []

        # First part is command name (remove /)
        command_name = parts[0].lstrip("/")
        args = parts[1:] if len(parts) > 1 else []

        return command_name, args

    def get_command(self, command_name: str) -> Optional[str]:
        """
        Get the actual shell command for a command name

        Args:
            command_name: Name of the command (e.g., "磁盘", "内存")

        Returns:
            Optional[str]: Shell command or None if not found
        """
        # Check whitelist first
        if command_name in self.COMMAND_WHITELIST:
            cmd = self.COMMAND_WHITELIST[command_name]
            # If it's a description (short), map to actual command
            if cmd in self.COMMAND_WHITELIST and len(cmd) < 50:
                # It's a description, find the actual command
                # For most commands, the key is the command name
                return command_name
            return cmd

        # Check admin commands
        if command_name in self.ADMIN_COMMANDS:
            return self.ADMIN_COMMANDS[command_name]

        return None

    async def execute_command(self, command: str, user_id: str) -> Tuple[bool, str]:
        """
        Execute a shell command with timeout and output limits

        Args:
            command: Shell command to execute
            user_id: User ID for audit logging

        Returns:
            Tuple[bool, str]: (success, output_or_error)
        """
        # Security check: sanitize command
        # Allow only safe characters
        if any(c in command for c in ['&', '|', ';', '`', '$', '>', '<']):
            # Check if it's a permitted pipeline
            if not self._is_safe_pipeline(command):
                return False, "命令包含不安全的特殊字符。请使用简单命令。"

        # Configure timeout
        timeout = 30  # seconds

        logger.info(f"Executing command: {command[:100]}... for user: {user_id}")

        try:
            # Execute command with timeout
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                limit=1024 * 1024  # 1MB buffer
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                return False, f"命令执行超时（{timeout}秒）。请检查命令或联系管理员。"

            # Check return code
            if process.returncode != 0:
                error_output = stderr.decode('utf-8', errors='replace')[:500]
                return False, f"命令执行失败（返回码: {process.returncode}）。错误: {error_output}"

            # Format output
            output = stdout.decode('utf-8', errors='replace')

            # Limit output size
            if len(output) > 2000:
                output = output[:1800] + f"\n\n... (输出过长，已截取，共 {len(output)} 字符)"

            # Log execution
            self._log_execution(user_id, command, True, len(output))

            return True, output

        except Exception as e:
            logger.error(f"Command execution error: {e}", exc_info=True)
            self._log_execution(user_id, command, False, 0, str(e))
            return False, f"执行命令时出错: {str(e)}"

    def _is_safe_pipeline(self, command: str) -> bool:
        """
        Check if a command pipeline is safe

        Args:
            command: Command string to check

        Returns:
            bool: Is safe
        """
        # Allow simple pipelines like "ps aux | head -20"
        if '|' in command:
            parts = command.split('|')
            for part in parts:
                part = part.strip()
                # Check for dangerous commands
                if any(dangerous in part for dangerous in ['rm ', 'dd ', 'mkfs', 'shutdown', 'reboot']):
                    return False
            return True
        return False

    def _log_execution(self, user_id: str, command: str, success: bool, output_length: int, error: str = ""):
        """
        Log command execution for audit

        Args:
            user_id: User who executed the command
            command: Command executed
            success: Whether it succeeded
            output_length: Length of output
            error: Error message if failed
        """
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "user_id": user_id,
            "command": command,
            "success": success,
            "output_length": output_length,
            "error": error
        }
        self.execution_history.append(log_entry)

        # Keep only last 100 entries
        if len(self.execution_history) > 100:
            self.execution_history.pop(0)

        logger.info(f"Command executed by {user_id}: {command[:50]}... Success: {success}")

    def get_execution_history(self, limit: int = 10) -> List[Dict]:
        """
        Get recent command execution history

        Args:
            limit: Number of entries to return

        Returns:
            List[Dict]: Execution history
        """
        return self.execution_history[-limit:]

    def help_text(self) -> str:
        """Generate help text for available commands"""
        lines = [
            "🖥️ 电脑操作命令",
            "",
            "可用命令：",
        ]

        for cmd, desc in self.COMMAND_WHITELIST.items():
            if not desc.startswith("/") and len(desc) > 3:
                # It's likely an actual description
                lines.append(f"• /电脑 {cmd} - {desc}")
            else:
                # It's the command itself
                lines.append(f"• /电脑 {cmd} - 执行 {cmd} 命令")

        lines.extend([
            "",
            "示例：",
            "  /电脑 状态",
            "  /电脑 内存",
            "  /电脑 磁盘",
            "",
            "⚠️ 说明：",
            "• 只有您有权限执行",
            "• 每个命令最多执行30秒",
            "• 输出最多显示2000字符",
            "• 所有操作都会被记录",
        ])

        return "\n".join(lines)
