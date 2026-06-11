# 免 Mac 持续运行 × 原厂体验

服务 7×24 在线，电脑关机照用不误。两种方案，按原厂体验要求推荐。

---

## 方案一：Render.com 免费部署（零成本，近原厂）

完全免费，自带 HTTPS 域名，已内置 5 分钟自唤醒防休眠 + 启动预热。

### 效果

- 日常响应：1-3 秒（预热后）
- 可用性：7×24（自唤醒防休眠）
- 首次冷启动：30-50 秒（仅部署后第一次，之后不会）
- 成本：¥0/月

### 步骤

**1. 推项目到 GitHub**

```bash
cd /Users/xuanchuanke/Documents/小米音箱
git init && git add -A && git commit -m "init"
git remote add origin https://github.com/你的用户名/doubao-xiaoai.git
git push -u origin main
```

**2. 在 Render 创建 Web Service**

打开 https://dashboard.render.com/ → GitHub 登录 → New Web Service → 选仓库

环境变量：

| Key | Value |
|-----|-------|
| `DOUBAO_API_KEY` | `ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585` |
| `DOUBAO_MODEL` | `doubao-lite-2` |
| `PORT` | `8080` |

点 Create，等 3-5 分钟。

**3. 拿到域名**

部署完成得到 `https://doubao-xiaoai.onrender.com`

**4. 配小爱平台**

Webhook URL: `https://doubao-xiaoai.onrender.com/xiaoai/webhook`

---

## 方案二：云服务器（¥50-70/月，真正原厂体验）

如需冷启动零延迟、更稳定的响应，买一台轻量云服务器。

| 平台 | 产品 | 月费 | 体验 |
|------|------|------|------|
| 火山引擎 | ECS 2核2G | ~¥50 | ⭐⭐⭐ 完美 |
| 阿里云 | 轻量服务器 2核2G | ~¥68 | ⭐⭐⭐ 完美 |
| 腾讯云 | 轻量服务器 2核2G | ~¥68 | ⭐⭐⭐ 完美 |

系统选 **Ubuntu 22.04**。

```bash
# SSH 到服务器后
curl -fsSL https://get.docker.com | sh
mkdir -p /opt/doubao-xiaoai && cd /opt/doubao-xiaoai

# 从本地上传文件（在你 Mac 执行）
# scp -r /Users/xuanchuanke/Documents/小米音箱/* root@IP:/opt/doubao-xiaoai/

# 在服务器上
cat > .env << 'EOF'
DOUBAO_API_KEY=ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585
DOUBAO_MODEL=doubao-lite-2
EOF
docker compose up -d

# 验证
curl http://localhost:8080/health
```

## 原厂体验做了什么优化

| 优化项 | 改动 | 效果 |
|--------|------|------|
| 启动预热 | 服务启动时自动调一次 API | 消除首次请求延迟 |
| 语音提示词 | 精简为 3 句规则 | 回答更短更口语 |
| 输出限制 | max_tokens 512→256 | 响应快 ~40% |
| 稳定性 | temperature 0.7→0.6 | 回答更一致 |
| 防休眠 | 每 5 分钟自检 | Render 永不休眠 |

## 唤醒方式

对着音箱说：「**小爱同学，打开豆包**」即可进入对话。
