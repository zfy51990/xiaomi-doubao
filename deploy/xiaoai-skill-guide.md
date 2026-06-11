# 部署到小米音箱 — 完整指南

## 架构说明

代码不需要装到音箱上。音箱通过小米云端调用你的服务：

```
你说「小爱同学，打开豆包」
     ↓
 小米音箱 Pro → 小爱云端 → 你的服务器 → 豆包 API → 返回答案 → 音箱播报
```

你只需要一个**公网可访问的 HTTPS 地址**。

---

## 方式一：本地隧道测试（最快，5 分钟）

适合快速验证，不需要买服务器。

### 1. 下载 ngrok

去 https://ngrok.com/download 下载 Mac 版，解压后放到任意目录。

或终端里直接下载：
```bash
cd ~/Downloads
curl -O https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-darwin-amd64.zip
unzip ngrok-v3-stable-darwin-amd64.zip
```

### 2. 注册 ngrok（免费）

去 https://dashboard.ngrok.com/signup 注册，拿到 authtoken。

```bash
./ngrok config add-authtoken 你的token
```

### 3. 启动服务 + 隧道

开两个终端窗口：

**终端 A — 启动服务：**
```bash
cd /Users/xuanchuanke/Documents/小米音箱/backend
export DOUBAO_API_KEY="ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585"
python server.py
```

**终端 B — 启动隧道：**
```bash
~/Downloads/ngrok http 8080
```

ngrok 会显示一个公网地址，类似：
```
Forwarding  https://xxxx-xxx-xxx.ngrok-free.app → http://localhost:8080
```

### 4. 测试

浏览器打开 `https://xxxx-xxx-xxx.ngrok-free.app/`，应该看到聊天界面。

curl 验证：
```bash
curl https://xxxx-xxx-xxx.ngrok-free.app/health
```

### 5. 配小爱开放平台

1. 登录 https://xiaoai.mi.com/
2. 创建自定义技能
3. Webhook URL 填 `https://xxxx-xxx-xxx.ngrok-free.app/xiaoai/webhook`
4. 提交审核

### 6. 对着音箱说话

「小爱同学，打开豆包」

> ⚠️ ngrok 免费版地址每次重启会变。正式用建议方式二。

---

## 方式二：云服务器部署（正式使用）

### 1. 买服务器

推荐火山引擎/阿里云/腾讯云，最便宜的 2核2G 就够了。
系统选 Ubuntu 22.04。

### 2. 传代码到服务器

```bash
# 在本地打包
cd /Users/xuanchuanke/Documents/小米音箱
tar czf doubao-xiaoai.tar.gz --exclude='__pycache__' --exclude='audio_cache' .

# 上传（替换为你的服务器 IP）
scp doubao-xiaoai.tar.gz root@你的服务器IP:~/
```

### 3. 服务器上部署

```bash
# SSH 到服务器
ssh root@你的服务器IP

# 解压
mkdir -p /opt/doubao-xiaoai
cd /opt/doubao-xiaoai
tar xzf ~/doubao-xiaoai.tar.gz

# 安装 Docker（如果没有）
curl -fsSL https://get.docker.com | sh

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入真实值:
#   DOUBAO_API_KEY=ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585
#   PUBLIC_BASE_URL=https://你的域名

# 启动
docker compose up -d

# 验证
curl http://localhost:8080/health
```

### 4. 配域名 + HTTPS

```bash
# 装 nginx
apt install -y nginx certbot python3-certbot-nginx

# 配 nginx
cp deploy/nginx.conf /etc/nginx/sites-available/doubao-xiaoai
# 把 your-domain.com 改成你的真实域名
sed -i 's/your-domain.com/你的域名/g' /etc/nginx/sites-available/doubao-xiaoai
ln -s /etc/nginx/sites-available/doubao-xiaoai /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

# 申请 HTTPS 证书
certbot --nginx -d 你的域名
```

### 5. 配小爱开放平台

| 配置项 | 值 |
|--------|-----|
| 技能名称 | 豆包助手 |
| Webhook URL | `https://你的域名/xiaoai/webhook` |

---

## 方式三：无域名方案

如果不想买域名，可以用 ngrok 的固定域名（付费），或者用 Cloudflare Tunnel（免费，但需要域名）。
