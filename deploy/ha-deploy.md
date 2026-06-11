# 部署到 Home Assistant 盒子

HA 盒子 24 小时运行，天然适合做后台服务器。
用 Docker 部署，配合 SSH 隧道暴露到公网。

## 前置条件

- HA 盒子已开启 SSH（HA 设置 → 附加组件 → Terminal & SSH）
- 知道 HA 盒子的 IP 地址

## 步骤

### 1. SSH 到 HA 盒子

```bash
ssh root@你的HA盒子IP
```

### 2. 创建项目目录并上传文件

在 **Mac 上**执行（替换 IP）：

```bash
cd /Users/xuanchuanke/Documents/小米音箱
scp -r backend config Dockerfile docker-compose.yml root@HA盒子IP:/opt/doubao-xiaoai/
```

### 3. 在 HA 盒子上启动

SSH 进去后：

```bash
cd /opt/doubao-xiaoai

# 创建环境变量文件
cat > .env << 'EOF'
DOUBAO_API_KEY=ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585
DOUBAO_MODEL=doubao-lite-2
EOF

# 启动
docker compose up -d

# 验证
curl http://localhost:8080/health
```

### 4. 建公网隧道

在 HA 盒子上另开一个 SSH 会话，跑：

```bash
ssh -R 80:localhost:8080 nokey@localhost.run
```

终端会输出一个 `https://xxxx.lhr.life` 地址。

### 5. 保活（可选，让隧道持久）

如果隧道断开，用 nohup 保持：

```bash
nohup ssh -R 80:localhost:8080 nokey@localhost.run &
```

或者安装 Cloudflare Tunnel 插件（HA 插件商店里有），更稳定。

### 6. 配小爱平台

Webhook URL: `https://xxxx.lhr.life/xiaoai/webhook`
