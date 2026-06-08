#!/usr/bin/env python3
"""
Simple ngrok tunnel setup using pyngrok
"""
from pyngrok import ngrok
import time

def start_tunnel(port=8000):
    """Start ngrok tunnel for the specified port"""
    print("=" * 60)
    print("启动 ngrok 隧道...")
    print("=" * 60)
    print()

    try:
        # Start tunnel
        public_url = ngrok.connect(port, bind_tls=True)

        print(f"✅ 隧道已建立！")
        print()
        print(f"公网 URL: {public_url.public_url}")
        print()
        print("在飞书开放平台配置 webhook URL:")
        print(f"  {public_url.public_url}/webhook/event")
        print()
        print("按 Ctrl+C 停止隧道")
        print()

        # Keep running
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print()
            print("正在关闭隧道...")
            ngrok.kill()
            print("隧道已关闭")

    except Exception as e:
        print(f"❌ 启动隧道失败: {e}")
        print()
        print("请确保：")
        print("1. 服务正在运行 (python3 src/main.py)")
        print("2. 端口 8000 未被占用")
        print("3. 网络连接正常")

if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    start_tunnel(port)
