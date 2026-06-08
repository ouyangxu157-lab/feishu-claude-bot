#!/usr/bin/env python3
"""
Simple reverse proxy for exposing local FastAPI server
类似 ngrok 的功能，无需安装
"""
import asyncio
import json
import logging
import urllib.request
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_public_url():
    """Get public IP address for webhook configuration"""
    try:
        # Try to get public IP using ipify API
        with urllib.request.urlopen('https://api.ipify.org') as response:
            public_ip = response.read().decode('utf-8')
            return public_ip
    except Exception as e:
        logger.warning(f"Could not get public IP: {e}")
        return None


async def setup_tunnel(port: int = 8000) -> Optional[str]:
    """
    Setup tunnel using localtunnel or similar service
    Returns public URL if successful
    """
    try:
        # Start local tunnel using asyncio subprocess
        process = await asyncio.create_subprocess_exec(
            'lt', '--port', str(port),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        # Wait a moment for tunnel to establish
        await asyncio.sleep(3)

        # Try to read the URL from output
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=5)
            output = stdout.decode() if stdout else ""
            logger.info(f"Tunnel output: {output}")

            # Extract URL if present
            if 'https://' in output:
                lines = output.split('\n')
                for line in lines:
                    if 'https://' in line and 'localhost' not in line:
                        url = line.strip()
                        logger.info(f"Tunnel established: {url}")
                        return url
        except asyncio.TimeoutError:
            pass

        return None

    except FileNotFoundError:
        logger.error("lt (localtunnel) not found. Install with: npm install -g localtunnel")
        return None
    except Exception as e:
        logger.error(f"Failed to setup tunnel: {e}")
        return None


if __name__ == "__main__":
    import sys

    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000

    print("=" * 60)
    print("飞书机器人本地隧道工具")
    print("=" * 60)
    print()

    # Get public IP
    public_ip = get_public_url()
    if public_ip:
        print(f"本机公网 IP: {public_ip}")
        print()
        print("如果您的公网 IP 可以直接访问（已配置端口转发）：")
        print(f"  Webhook URL: http://{public_ip}:8000/webhook/event")
    else:
        print("❌ 无法获取公网 IP")

    print()
    print("正在尝试启动 localtunnel（类似 ngrok）...")
    print()

    try:
        url = asyncio.run(setup_tunnel(port))
        if url:
            print(f"✅ 隧道已建立： {url}")
            print()
            print("在飞书开放平台配置 webhook URL:")
            print(f"  {url}/webhook/event")
            print()
            print("按 Ctrl+C 停止隧道")
            # Keep running
            while True:
                asyncio.run(asyncio.sleep(1))
        else:
            print("❌ 隧道建立失败")
            print()
            print("替代方案：")
            print("1. 使用其他机器（云服务器）运行此服务")
            print("2. 使用 Cloudflare Tunnel: https://try.cloudflare.com")
            print("3. 等待 Homebrew 完成 ngrok 安装")
    except KeyboardInterrupt:
        print()
        print("隧道已停止")
