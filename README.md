# 飞书 Claude 机器人 🤖

将 Anthropic Claude 大语言模型集成到飞书的智能聊天机器人，支持对话上下文管理和多种实用功能。

## 功能特性

### ✅ 核心功能
- **智能对话** - 基于 Claude 的自然语言理解和生成
- **上下文记忆** - 支持多轮对话，记住聊天上下文
- **会话隔离** - 每个用户有独立的对话历史
- **命令系统** - 内置 /清空、/状态、/帮助 等命令

### 🔧 管理功能
- **使用统计** - 查看每日调用次数和会话状态
- **速率限制** - 防止 API 滥用，保护系统资源
- **日志记录** - 完整的请求和错误日志
- **会话过期** - 自动清理过期会话数据

## 技术架构

```
飞书用户消息
    ↓
飞书开放平台 (Webhook)
    ↓
FastAPI 服务器
    ↓
Feishu Handler (路由处理)
    ↓
├─ Session Manager (Redis)  ←→  会话管理/上下文
└─ Claude Client          ←→  Anthropic Claude API
```

## 安装部署

### 环境要求

- Python 3.8+
- Redis 5.0+
- 飞书开放平台账号
- Anthropic API Key

### 安装步骤

#### 1. 克隆项目

```bash
cd feishu-claude-bot
```

#### 2. 安装依赖

```bash
pip install -r requirements.txt
```

#### 3. 配置环境变量

复制环境变量模板：

```bash
cp .env.example .env
```

编辑 `.env` 文件，填入必要信息：

```env
# 飞书应用凭证 (从飞书开放平台获取)
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=your_app_secret_here
FEISHU_VERIFICATION_TOKEN=your_verification_token_here

# Anthropic Claude API Key
ANTHROPIC_API_KEY=sk-ant-api03-your-api-key-here

# 其他配置保持默认或根据需要修改
```

#### 4. 启动 Redis

```bash
# Mac (使用 Homebrew)
brew services start redis

# Linux
redis-server

# Docker
docker run -d -p 6379:6379 redis:7-alpine
```

#### 5. 启动应用

```bash
# 开发模式 (自动重启)
python src/main.py

# 或使用 uvicorn
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

#### 6. 配置飞书开放平台

1. 访问 [飞书开放平台](https://open.feishu.cn/)
2. 创建企业自建应用
3. 在"凭证与基础信息"中获取 App ID 和 App Secret
4. 在"事件订阅"中配置请求网址：`http://your-server-ip:8000/webhook/event`
5. 添加订阅事件：
   - `im.message.receive_v1` (接收消息)
6. 在"权限管理"中添加权限：
   - `im:message` (获取与发送单聊、群组消息)
   - `im:message.group_at_msg` (获取与发送群组消息)
7. 发布版本并启用应用

#### 7. 验证部署

访问 `http://localhost:8000/health` 查看服务状态：

```json
{
  "status": "healthy",
  "claude_model": "claude-sonnet-4-6",
  "bot_name": "Claude助手"
}
```

## 使用方法

### 基本对话

1. 在飞书中打开与机器人的聊天窗口
2. 直接发送消息开始对话
3. 机器人会自动记住上下文

### 可用命令

- `/清空` 或 `/clear` - 清空当前会话，重新开始对话
- `/状态` 或 `/status` - 查看使用统计和会话状态
- `/帮助` 或 `/help` - 显示帮助信息

### 示例对话

```
用户: 你好，介绍一下你自己
Claude: 你好！我是 Claude，一个由 Anthropic 开发的 AI 助手...

用户: 我刚才问了你什么？
Claude: 你刚才问我"介绍一下你自己"。我记住我们的对话上下文。

用户: /清空
Claude: ✅ 会话已清空。新的对话即将开始。

用户: /状态
Claude: 📊 会话统计
• 今日调用: 5/100
• 历史消息: 12 条
• 会话创建: 2024-01-15 14:30:22
```

## 配置文件说明

主要配置项在 `.env` 文件中：

### 飞书配置
- `FEISHU_APP_ID` - 飞书应用 ID
- `FEISHU_APP_SECRET` - 飞书应用密钥
- `FEISHU_VERIFICATION_TOKEN` - 事件验证 Token

### Claude 配置
- `ANTHROPIC_API_KEY` - Anthropic API Key
- `CLAUDE_MODEL` - 使用模型 (默认: claude-sonnet-4-6)
- `MAX_TOKENS` - 最大输出 Token 数
- `TEMPERATURE` - 生成随机性 (0.0-1.0)

### Redis 配置
- `REDIS_HOST` - Redis 服务器地址
- `REDIS_PORT` - Redis 端口
- `REDIS_SESSION_TTL` - 会话过期时间（秒）

### 机器人行为
- `BOT_NAME` - 机器人名称
- `SYSTEM_PROMPT` - 系统提示词
- `MAX_MESSAGE_LENGTH` - 最大消息长度
- `DAILY_MAX_CALLS_PER_USER` - 用户每日调用上限

## 日志管理

应用日志保存在 `logs/app.log`，包括：
- 所有接收到的飞书事件
- Claude API 调用记录
- 错误和异常信息
- 会话管理日志

查看日志：

```bash
tail -f logs/app.log
```

## 故障排除

### 问题：机器人无响应

**排查步骤：**
1. 检查应用日志：`tail -f logs/app.log`
2. 验证服务状态：`curl http://localhost:8000/health`
3. 检查 Redis 连接：`redis-cli ping`
4. 确认飞书 webhook URL 配置正确
5. 检查端口 8000 是否被占用

### 问题：Claude API 调用失败

**解决方案：**
1. 检查 `.env` 文件中的 `ANTHROPIC_API_KEY` 是否正确
2. 验证 API Key 是否有足够的配额
3. 检查网络是否能访问 Anthropic API
4. 查看日志中的具体错误信息

### 问题：会话不保存上下文

**解决方案：**
1. 确认 Redis 正常运行
2. 检查 `REDIS_SESSION_TTL` 配置
3. 使用 `/状态` 命令查看会话信息
4. 检查 `logs/app.log` 中 Redis 相关错误

### 问题：速率限制异常

**解决方案：**
1. 检查 `DAILY_MAX_CALLS_PER_USER` 配置
2. 使用 `/状态` 查看当前使用量
3. 等待次日重置或调整限制
4. 检查 Redis 中 usage 键值

## 安全配置建议

### 生产环境部署

1. **使用 HTTPS**
   - 配置 Nginx 反向代理
   - 申请 SSL 证书（Let's Encrypt）

2. **环境变量保护**
   ```bash
   chmod 600 .env  # 限制文件访问权限
   ```

3. **Redis 安全**
   - 启用 Redis 密码认证
   - 配置防火墙限制访问
   - 避免使用默认端口

4. **日志安全**
   - 定期清理旧日志
   - 避免在日志中记录敏感信息
   - 配置日志轮转 (`logrotate`)

### 使用 Docker 部署

#### 构建镜像

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY config/ ./config/
COPY .env .

CMD ["python", "src/main.py"]
```

#### 运行容器

```bash
docker build -t feishu-claude-bot .

docker run -d \
  --name feishu-claude-bot \
  -p 8000:8000 \
  --env-file .env \
  --restart unless-stopped \
  feishu-claude-bot
```

#### Docker Compose

```yaml
version: '3.8'

services:
  redis:
    image: redis:7-alpine
    restart: unless-stopped
    ports:
      - "6379:6379"

  feishu-claude-bot:
    build: .
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      - REDIS_HOST=redis
    env_file:
      - .env
    depends_on:
      - redis
```

## 开发指南

### 项目结构

```
feishu-claude-bot/
├── src/
│   ├── main.py              # FastAPI 应用入口
│   ├── feishu_handler.py    # 飞书事件处理
│   ├── claude_client.py     # Claude API 封装
│   └── session_manager.py   # 会话管理
├── config/
│   └── settings.py          # 配置加载
├── logs/                    # 日志目录
├── requirements.txt         # Python 依赖
├── .env.example            # 环境变量模板
└── README.md               # 本文档
```

### 添加新功能

1. **新命令**：在 `feishu_handler.py` 的 `handle_command` 方法中添加
2. **新事件类型**：在 `handle_message_event` 中添加处理逻辑
3. **修改 Claude 参数**：编辑 `config/settings.py`

### 测试

```bash
# 安装测试依赖
pip install pytest pytest-asyncio

# 运行测试
pytest tests/
```

## 注意事项

⚠️ **重要提醒：**

1. **API 费用**：使用 Anthropic Claude API 会产生费用，请监控使用量
2. **速率限制**：根据需求调整 `DAILY_MAX_CALLS_PER_USER`
3. **会话过期**：对话历史存储在 Redis，过期后自动清除
4. **安全保护**：不要在公开仓库提交 `.env` 文件
5. **网络要求**：确保服务器能访问飞书和 Anthropic API

## 常见问题

**Q: 如何获取 Anthropic API Key？**
A: 访问 https://console.anthropic.com/ 注册账号并申请 API Key。

**Q: 支持哪些 Claude 模型？**
A: 支持 claude-opus-4-6、claude-sonnet-4-6、claude-haiku-4-5-20251001 等模型。

**Q: 对话历史能保存多久？**
A: 默认 1 小时（可在 `REDIS_SESSION_TTL` 中配置）。

**Q: 支持群组聊天吗？**
A: 当前版本主要支持单聊，群组功能可在此基础上扩展。

**Q: 如何限制特定用户的使用？**
A: 修改 `DAILY_MAX_CALLS_PER_USER` 配置，或扩展用户认证模块。

## 更新日志

### v1.0.0 (2024-01-15)
- ✅ 基础对话功能
- ✅ 会话管理（Redis）
- ✅ 速率限制
- ✅ 命令系统
- ✅ 日志记录
- ✅ 飞书 webhook 集成

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可证

MIT License

## 技术支持

如有问题，请：
1. 查看本 README 的故障排除章节
2. 检查 `logs/app.log` 日志文件
3. 提交 Issue 到项目仓库

---

**Enjoy your AI-powered Feishu Bot!** 🎉
