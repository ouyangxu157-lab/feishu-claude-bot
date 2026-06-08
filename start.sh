#!/bin/bash

# Feishu Claude Bot 启动脚本

set -e

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# 打印带颜色的信息
print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查命令是否存在
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# 检查 Python 版本
check_python() {
    print_info "检查 Python 版本..."
    if command_exists python3; then
        PYTHON_CMD="python3"
    elif command_exists python; then
        PYTHON_CMD="python"
    else
        print_error "未找到 Python，请安装 Python 3.8+"
        exit 1
    fi

    PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | cut -d' ' -f2)
    print_info "Python 版本: $PYTHON_VERSION"

    # 检查版本是否 >= 3.8
    MAJOR=$(echo $PYTHON_VERSION | cut -d'.' -f1)
    MINOR=$(echo $PYTHON_VERSION | cut -d'.' -f2)

    if [ "$MAJOR" -lt 3 ] || ([ "$MAJOR" -eq 3 ] && [ "$MINOR" -lt 8 ]); then
        print_error "Python 版本过低，需要 3.8+"
        exit 1
    fi

    print_info "Python 版本检查通过"
}

# 检查 Redis
check_redis() {
    print_info "检查 Redis 连接..."

    # 从 .env 文件中读取 Redis 配置
    if [ -f .env ]; then
        source .env
        REDIS_HOST=${REDIS_HOST:-localhost}
        REDIS_PORT=${REDIS_PORT:-6379}
    else
        print_warning "未找到 .env 文件，使用默认 Redis 配置"
        REDIS_HOST="localhost"
        REDIS_PORT=6379
    fi

    if command_exists redis-cli; then
        if redis-cli -h $REDIS_HOST -p $REDIS_PORT ping >/dev/null 2>&1; then
            print_info "Redis 连接正常"
        else
            print_error "无法连接到 Redis ($REDIS_HOST:$REDIS_PORT)"
            print_info "请确保 Redis 已启动:"
            print_info "  Mac: brew services start redis"
            print_info "  Linux: redis-server"
            print_info "  Docker: docker run -d -p 6379:6379 redis:7-alpine"
            exit 1
        fi
    else
        print_warning "未安装 redis-cli，跳过 Redis 连接检查"
        print_info "请确保 Redis 正在运行"
    fi
}

# 检查环境变量
check_env() {
    print_info "检查环境变量配置..."

    if [ ! -f .env ]; then
        print_error "未找到 .env 文件"
        print_info "请复制 .env.example 并填写配置:"
        print_info "  cp .env.example .env"
        print_info "  vim .env"
        exit 1
    fi

    # 检查关键配置
    source .env

    if [ -z "$FEISHU_APP_ID" ] || [ "$FEISHU_APP_ID" = "cli_xxxxxxxxxxxxxxxxx" ]; then
        print_error "FEISHU_APP_ID 未配置"
        exit 1
    fi

    if [ -z "$FEISHU_APP_SECRET" ] || [ "$FEISHU_APP_SECRET" = "your_app_secret_here" ]; then
        print_error "FEISHU_APP_SECRET 未配置"
        exit 1
    fi

    if [ -z "$ANTHROPIC_API_KEY" ] || [ "$ANTHROPIC_API_KEY" = "sk-ant-api03-your-api-key-here" ]; then
        print_error "ANTHROPIC_API_KEY 未配置"
        exit 1
    fi

    print_info "环境变量配置检查通过"
}

# 安装依赖
install_deps() {
    print_info "安装 Python 依赖..."

    if [ -f requirements.txt ]; then
        $PYTHON_CMD -m pip install -r requirements.txt
        print_info "依赖安装完成"
    else
        print_error "未找到 requirements.txt 文件"
        exit 1
    fi
}

# 创建日志目录
setup_logs() {
    print_info "创建日志目录..."
    mkdir -p logs
    print_info "日志目录创建完成"
}

# 启动应用
start_app() {
    print_info "启动 Feishu Claude Bot..."
    print_info "访问 http://localhost:8000/ 查看服务状态"
    print_info "访问 http://localhost:8000/health 查看健康检查"
    print_info "按 Ctrl+C 停止服务"
    echo ""

    PYTHONPATH=. $PYTHON_CMD src/main.py
}

# 显示帮助
show_help() {
    echo "飞书 Claude Bot 启动脚本"
    echo ""
    echo "用法: $0 [选项]"
    echo ""
    echo "选项:"
    echo "  install    安装依赖"
    echo "  check      检查环境和配置"
    echo "  start      启动应用 (默认)"
    echo "  help       显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0              # 启动应用"
    echo "  $0 check        # 检查环境"
    echo "  $0 install      # 安装依赖"
}

# 主流程
main() {
    case "${1:-start}" in
        install)
            check_python
            install_deps
            ;;
        check)
            check_python
            check_env
            check_redis
            print_info "✅ 所有检查通过！"
            ;;
        start)
            check_python
            check_env
            check_redis
            setup_logs
            start_app
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_error "未知选项: $1"
            show_help
            exit 1
            ;;
    esac
}

# 执行主函数
main "$@"
