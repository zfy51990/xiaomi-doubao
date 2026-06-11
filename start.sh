#!/bin/bash
# 一键启动豆包音箱桥接服务

cd "$(dirname "$0")/backend"

# 检查 API Key
if [ -z "$DOUBAO_API_KEY" ]; then
  echo "❌ 请设置 DOUBAO_API_KEY 环境变量"
  echo "   export DOUBAO_API_KEY='ark-...'"
  exit 1
fi

echo "🚀 启动豆包音箱桥接服务..."
python3 server.py
