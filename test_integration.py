#!/usr/bin/env python3
"""
Integration tests for Feishu Claude Bot
"""
import sys
sys.path.append(".")

def test_imports():
    """Test if all modules can be imported"""
    print("测试模块导入...")
    try:
        from config.settings import settings
        print("✓ config.settings 导入成功")
    except Exception as e:
        print(f"✗ config.settings 导入失败: {e}")
        return False

    try:
        from src.main import app
        print("✓ src.main 导入成功")
    except Exception as e:
        print(f"✗ src.main 导入成功: {e}")
        return False

    try:
        from src.claude_client import ClaudeClient
        print("✓ src.claude_client 导入成功")
    except Exception as e:
        print(f"✗ src.claude_client 导入失败: {e}")
        return False

    try:
        from src.session_manager import SessionManager
        print("✓ src.session_manager 导入成功")
    except Exception as e:
        print(f"✗ src.session_manager 导入失败: {e}")
        return False

    try:
        from src.feishu_handler import FeishuHandler
        print("✓ src.feishu_handler 导入成功")
    except Exception as e:
        print(f"✗ src.feishu_handler 导入失败: {e}")
        return False

    return True

def test_settings():
    """Test settings loading"""
    print("\n测试配置加载...")
    try:
        from config.settings import settings

        # 检查关键配置是否存在
        assert hasattr(settings, 'feishu_app_id'), "缺少 feishu_app_id"
        assert hasattr(settings, 'feishu_app_secret'), "缺少 feishu_app_secret"
        assert hasattr(settings, 'anthropic_api_key'), "缺少 anthropic_api_key"

        print(f"✓ Bot名称: {settings.bot_name}")
        print(f"✓ Claude模型: {settings.claude_model}")
        print(f"✓ Redis地址: {settings.redis_host}:{settings.redis_port}")
        print("✓ 配置加载成功")
        return True
    except Exception as e:
        print(f"✗ 配置加载失败: {e}")
        return False

def test_redis():
    """Test Redis connection"""
    print("\n测试 Redis 连接...")
    try:
        from src.session_manager import get_session_manager
        manager = get_session_manager()
        print("✓ Redis 连接成功")
        return True
    except Exception as e:
        print(f"✗ Redis 连接失败: {e}")
        print("请确保 Redis 正在运行")
        return False

def test_claude_client():
    """Test Claude client initialization"""
    print("\n测试 Claude 客户端初始化...")
    try:
        from src.claude_client import get_claude_client
        client = get_claude_client()
        print(f"✓ Claude 客户端初始化成功")
        print(f"✓ 使用模型: {client.model}")
        return True
    except Exception as e:
        print(f"✗ Claude 客户端初始化失败: {e}")
        return False

def test_feishu_handler():
    """Test Feishu handler initialization"""
    print("\n测试飞书处理器初始化...")
    try:
        from src.feishu_handler import get_feishu_handler
        handler = get_feishu_handler()
        print("✓ 飞书处理器初始化成功")
        return True
    except Exception as e:
        print(f"✗ 飞书处理器初始化失败: {e}")
        return False

def main():
    """Run all tests"""
    print("=" * 60)
    print("Feishu Claude Bot 集成测试")
    print("=" * 60)

    tests = [
        test_imports,
        test_settings,
        test_redis,
        test_claude_client,
        test_feishu_handler,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"\n✗ 测试异常: {e}")
            results.append(False)

    print("\n" + "=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"测试结果: {passed}/{total} 通过")

    if passed == total:
        print("✅ 所有集成测试通过！")
        sys.exit(0)
    else:
        print("❌ 部分测试失败，请检查配置和环境")
        sys.exit(1)

if __name__ == "__main__":
    main()
