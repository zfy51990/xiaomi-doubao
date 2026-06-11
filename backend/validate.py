#!/usr/bin/env python3
"""
豆包 API Key 连通性验证
=======================
用法:
  python validate.py                          # 使用 DOUBAO_API_KEY 环境变量
  python validate.py your-api-key              # 命令行传入 Key
  python validate.py --model doubao-pro-2     # 指定模型别名
"""

import os
import sys


def check_network() -> bool:
    import httpx
    print("🌐 检查网络连通性...", end=" ", flush=True)
    try:
        r = httpx.get("https://ark.cn-beijing.volces.com", timeout=10)
        if r.status_code < 500:
            print("✅ 可达")
            return True
    except Exception as e:
        print(f"❌ 无法连接: {e}")
        return False
    return False


def check_api_key(api_key: str, model: str) -> tuple[bool, str]:
    """用 Responses API 验证 Key 和模型"""
    import httpx
    print(f"🔑 验证 API (model={model})...", end=" ", flush=True)

    try:
        r = httpx.post(
            "https://ark.cn-beijing.volces.com/api/v3/responses",
            json={
                "model": model,
                "input": [{"role": "user", "content": [{"type": "input_text", "text": "回复一个字：好"}]}],
                "max_output_tokens": 128,
            },
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=30,
        )

        if r.status_code == 200:
            data = r.json()
            reply = ""
            for item in data.get("output", []):
                if item.get("type") == "message":
                    for c in item.get("content", []):
                        if c.get("type") == "output_text":
                            reply += c.get("text", "")
            actual_model = data.get("model", model)
            tokens = data.get("usage", {}).get("total_tokens", "?")
            print(f"✅ 通过 → {reply[:30]} (tokens={tokens}, model={actual_model})")
            return True, actual_model
        elif r.status_code == 401:
            print("❌ API Key 无效 (401)")
            return False, "API Key 无效"
        elif r.status_code == 403:
            print("❌ 无权限 (403)")
            return False, "无权限"
        else:
            err = r.json().get("error", {}).get("message", r.text[:100])
            print(f"❌ HTTP {r.status_code}: {err[:80]}")
            return False, str(err)
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return False, str(e)


def main():
    args = sys.argv[1:]
    api_key = os.environ.get("DOUBAO_API_KEY", "")
    model = "doubao-seed-2-0-lite-260428"

    i = 0
    while i < len(args):
        if args[i] == "--model" and i + 1 < len(args):
            from doubao_client import MODELS
            model = MODELS.get(args[i + 1], args[i + 1])
            i += 2
        elif not args[i].startswith("--"):
            api_key = args[i]
            i += 1
        else:
            i += 1

    if not api_key:
        print("❌ 未提供 API Key")
        print("   用法: python validate.py YOUR_API_KEY")
        print("   或:   export DOUBAO_API_KEY=YOUR_API_KEY && python validate.py")
        sys.exit(1)

    print("=" * 50)
    print("  豆包 API 连通性验证")
    print("=" * 50)
    print(f"  Key: {api_key[:12]}...{api_key[-4:]}")
    print(f"  Model: {model}")
    print()

    if not check_network():
        print("\n💡 网络不通，请检查代理/VPN/防火墙")
        sys.exit(1)

    ok, info = check_api_key(api_key, model)

    print()
    if ok:
        print("🎉 验证通过！启动服务:")
        print(f"   cd backend")
        print(f"   DOUBAO_API_KEY={api_key} python server.py")
        print(f"   浏览器打开 http://localhost:8080/")
    else:
        print("⚠️ 验证失败: " + info)
        sys.exit(1)


if __name__ == "__main__":
    main()
