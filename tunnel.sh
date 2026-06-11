#!/bin/bash
# ============================================================
# 豆包音箱桥接 — 一键公网上线
# 零注册、零安装，直接用 SSH 隧道暴露到公网
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"
mkdir -p "$LOG_DIR"

cleanup() {
  echo ""
  echo "🛑 正在关闭..."
  kill $SERVER_PID 2>/dev/null
  kill $TUNNEL_PID 2>/dev/null
  exit 0
}
trap cleanup INT TERM

# ---- 检查 API Key ----
if [ -z "$DOUBAO_API_KEY" ]; then
  echo "❌ 请先设置 DOUBAO_API_KEY"
  echo ""
  echo "   export DOUBAO_API_KEY='ark-c2951945-7cfc-417d-9cd0-6a1a2f23ddcc-f8585'"
  echo "   ./tunnel.sh"
  exit 1
fi

# ---- 启动服务 ----
echo "🚀 启动豆包服务..."
cd "$SCRIPT_DIR/backend"
python3 server.py 8080 > "$LOG_DIR/server.log" 2>&1 &
SERVER_PID=$!
sleep 2

if ! kill -0 $SERVER_PID 2>/dev/null; then
  echo "❌ 服务启动失败，查看日志:"
  cat "$LOG_DIR/server.log"
  exit 1
fi
echo "   服务 PID: $SERVER_PID"

# ---- 启动隧道 ----
echo "🌐 创建公网隧道..."
ssh -o StrictHostKeyChecking=accept-new \
    -o ServerAliveInterval=30 \
    -R 80:localhost:8080 \
    nokey@localhost.run \
    > "$LOG_DIR/tunnel.log" 2>&1 &
TUNNEL_PID=$!

# 等待隧道建立并提取域名
for i in $(seq 1 15); do
  sleep 1
  DOMAIN=$(grep -oE 'https://[a-z0-9]+\.lhr\.life' "$LOG_DIR/tunnel.log" 2>/dev/null | head -1)
  if [ -n "$DOMAIN" ]; then
    break
  fi
done

if [ -z "$DOMAIN" ]; then
  echo "❌ 隧道建立超时，查看日志:"
  cat "$LOG_DIR/tunnel.log"
  kill $SERVER_PID 2>/dev/null
  exit 1
fi

# ---- 验证 ----
echo "🔍 验证公网连通性..."
if curl -s --max-time 5 "$DOMAIN/health" | grep -q '"status":"ok"'; then
  echo ""
  echo "╔══════════════════════════════════════════════╗"
  echo "║          ✅ 公网上线成功！                   ║"
  echo "╠══════════════════════════════════════════════╣"
  echo "║                                              ║"
  echo "║  聊天测试:  $DOMAIN/"
  echo "║  健康检查:  $DOMAIN/health"
  echo "║                                              ║"
  echo "║  📋 小爱开放平台配置:                        ║"
  echo "║  Webhook URL:                                ║"
  echo "║  $DOMAIN/xiaoai/webhook"
  echo "║                                              ║"
  echo "║  1. 打开 https://xiaoai.mi.com/              ║"
  echo "║  2. 创建自定义技能                            ║"
  echo "║  3. 把上面的 Webhook URL 填进去               ║"
  echo "║  4. 提交审核                                  ║"
  echo "║  5. 对音箱说: 小爱同学，打开豆包              ║"
  echo "║                                              ║"
  echo "║  按 Ctrl+C 停止服务                           ║"
  echo "╚══════════════════════════════════════════════╝"
else
  echo "⚠️ 公网验证未通过，但隧道已建立: $DOMAIN"
  echo "   请手动检查: curl $DOMAIN/health"
fi

# 保持运行
wait
