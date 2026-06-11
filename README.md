# 豆包 × 小米智能音箱 Pro

将字节跳动的**豆包大模型**接入**小米智能音箱 Pro**。

## 两种用法

### 🆓 免费云端部署（推荐）

把服务部署到 Render.com，完全免费，电脑关机也能用。

👉 详见 **[deploy/no-mac-deploy.md](deploy/no-mac-deploy.md)**

### 💻 本地测试

```bash
cd backend
export DOUBAO_API_KEY="ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585"
python server.py
# 浏览器打开 http://localhost:8080/
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 网页聊天界面 |
| POST | `/xiaoai/webhook` | 小爱开放平台回调 |
| GET | `/health` | 健康检查 |

## 项目结构

```
├── backend/
│   ├── server.py           # Webhook 服务 + 聊天界面
│   ├── doubao_client.py    # 豆包 API
│   ├── tts_client.py       # 语音合成
│   ├── keepalive.py        # 自唤醒（防云平台休眠）
│   └── validate.py         # API 验证
├── deploy/
│   ├── no-mac-deploy.md    # 免 Mac 部署指南
│   ├── xiaoai-skill-guide.md
│   └── nginx.conf
├── render.yaml             # Render 部署配置
├── tunnel.sh               # 本地隧道脚本
├── Dockerfile
└── docker-compose.yml
```
