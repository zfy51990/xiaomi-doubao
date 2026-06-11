"""
小爱开放平台 Webhook 服务
===========================
接收小米智能音箱的语音请求，调用豆包 API 生成回复。
内建网页聊天界面 + 自唤醒机制（防 Render 免费实例休眠）。

依赖：Python 标准库 + httpx
"""

import hashlib
import json
import logging
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse, parse_qs

from doubao_client import DoubaoClient, DEFAULT_SYSTEM_PROMPT

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("xiaomi-doubao")

doubao: Optional[DoubaoClient] = None
tts_client = None
config: dict = {}
sessions: dict[str, list[dict]] = {}
MAX_SESSION_MESSAGES = 20

AUDIO_DIR: Path = Path(__file__).parent / "audio_cache"
AUDIO_DIR.mkdir(exist_ok=True)
PUBLIC_BASE_URL: str = ""


def load_config() -> dict:
    cfg_path = os.environ.get("CONFIG_PATH", "config/config.yaml")
    cfg = {}
    config_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), cfg_path)
    if os.path.exists(config_file):
        try:
            import yaml
            with open(config_file, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
        except ImportError:
            logger.warning("pyyaml 未安装，跳过配置文件，使用环境变量")

    env_map = {
        "DOUBAO_API_KEY":       ("doubao", "api_key"),
        "DOUBAO_MODEL":         ("doubao", "model"),
        "TTS_APP_ID":           ("tts", "app_id"),
        "TTS_ACCESS_TOKEN":     ("tts", "access_token"),
        "TTS_VOICE":            ("tts", "voice"),
        "XIAOAI_VERIFY_TOKEN":  ("xiaoai", "verify_token"),
        "PUBLIC_BASE_URL":      ("server", "public_base_url"),
    }
    for env_var, (section, key) in env_map.items():
        if os.environ.get(env_var):
            cfg.setdefault(section, {})[key] = os.environ[env_var]
    return cfg


def init_tts():
    global tts_client
    tts_cfg = config.get("tts", {})
    app_id = tts_cfg.get("app_id")
    access_token = tts_cfg.get("access_token")
    if app_id and access_token:
        from tts_client import TTSClient
        tts_client = TTSClient(
            app_id=app_id, access_token=access_token,
            voice=tts_cfg.get("voice", "doubao_woman"),
        )
        logger.info("✅ TTS 客户端就绪 (voice=%s)", tts_client.voice)
    else:
        logger.info("ℹ️ 未配置 TTS，将使用小爱默认语音播报")


def build_response(text: str, open_mic: bool = False, audio_url: Optional[str] = None) -> dict:
    to_speak = {"type": 1, "url": audio_url} if audio_url else {"type": 0, "text": text}
    resp = {"version": "1.0", "response": {"to_speak": to_speak, "open_mic": open_mic}}
    if audio_url:
        resp["response"]["to_display"] = {"type": 0, "text": text}
    return resp


CHAT_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>豆包聊天测试</title>
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f5f5f5;height:100vh;display:flex;flex-direction:column}
  .header{background:#1a1a2e;color:#fff;padding:14px 20px;display:flex;align-items:center;gap:12px}
  .header h1{font-size:18px;font-weight:600}
  .badge{font-size:11px;background:#e94560;padding:3px 8px;border-radius:10px}
  #messages{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:12px}
  .msg{max-width:80%;padding:10px 14px;border-radius:12px;line-height:1.5;font-size:15px;word-break:break-word}
  .msg.user{align-self:flex-end;background:#1a1a2e;color:#fff}
  .msg.assistant{align-self:flex-start;background:#fff;color:#333;box-shadow:0 1px 4px rgba(0,0,0,.08)}
  .msg.error{align-self:center;background:#fff0f0;color:#c0392b;font-size:13px;max-width:90%}
  .input-area{background:#fff;border-top:1px solid #e0e0e0;padding:12px 16px;display:flex;gap:10px}
  .input-area input{flex:1;padding:10px 14px;border:1px solid #ddd;border-radius:20px;font-size:15px;outline:none}
  .input-area input:focus{border-color:#1a1a2e}
  .input-area button{background:#1a1a2e;color:#fff;border:none;padding:10px 20px;border-radius:20px;cursor:pointer;font-size:14px;font-weight:500}
  .input-area button:disabled{opacity:.5;cursor:not-allowed}
  .loading{display:flex;align-items:center;gap:8px;align-self:flex-start;padding:8px 14px;color:#888;font-size:13px}
  .dot{width:6px;height:6px;background:#888;border-radius:50%;animation:bounce 1.4s infinite}
  .dot:nth-child(2){animation-delay:.2s}.dot:nth-child(3){animation-delay:.4s}
  @keyframes bounce{0%,80%,100%{transform:scale(0)}40%{transform:scale(1)}}
</style>
</head>
<body>
<div class="header">
  <h1>💬 豆包聊天测试</h1>
  <span class="badge" id="statusBadge">就绪</span>
</div>
<div id="messages"></div>
<div class="input-area">
  <input id="input" placeholder="输入消息，回车发送..." autofocus>
  <button id="sendBtn">发送</button>
</div>
<script>
const msgs = document.getElementById('messages');
const input = document.getElementById('input');
const btn = document.getElementById('sendBtn');
const badge = document.getElementById('statusBadge');
function addMsg(role, text) {
  const d = document.createElement('div');
  d.className = 'msg ' + role;
  d.textContent = text;
  msgs.appendChild(d);
  msgs.scrollTop = msgs.scrollHeight;
}
async function send() {
  const q = input.value.trim();
  if (!q) return;
  addMsg('user', q);
  input.value = '';
  btn.disabled = true;
  badge.textContent = '思考中...';
  badge.style.background = '#f39c12';
  const load = document.createElement('div');
  load.className = 'loading';
  load.innerHTML = '<span>豆包思考中</span><span class="dot"></span><span class="dot"></span><span class="dot"></span>';
  msgs.appendChild(load);
  try {
    const r = await fetch('/debug/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({query: q})
    });
    const d = await r.json();
    load.remove();
    if (d.error) {
      addMsg('error', '❌ ' + d.error);
      badge.textContent = '出错了';
      badge.style.background = '#e74c3c';
    } else {
      addMsg('assistant', d.reply);
      badge.textContent = '就绪';
      badge.style.background = '#27ae60';
    }
  } catch(e) {
    load.remove();
    addMsg('error', '❌ 连接失败: ' + e.message);
    badge.textContent = '离线';
    badge.style.background = '#e74c3c';
  }
  btn.disabled = false;
}
btn.onclick = send;
input.onkeydown = e => { if (e.key === 'Enter') send(); };
(async () => {
  try {
    const r = await fetch('/health');
    const d = await r.json();
    if (d.status === 'ok') {
      badge.textContent = '已连接';
      badge.style.background = '#27ae60';
    }
  } catch(e) {
    badge.textContent = '服务未启动';
    badge.style.background = '#e74c3c';
    addMsg('error', '⚠️ 后端服务未启动，请先运行 python server.py');
  }
})();
</script>
</body>
</html>"""


class XiaoAiHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        logger.info("%s - %s", self.client_address[0], format % args)

    def _send_json(self, status: int, data: dict):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str):
        data = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_audio(self, path: Path):
        if not path.exists():
            self._send_json(404, {"error": "audio not found"})
            return
        audio_bytes = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(audio_bytes)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(audio_bytes)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/" or parsed.path == "/chat":
            self._send_html(CHAT_HTML)
        elif parsed.path == "/health":
            self._send_json(200, {
                "status": "ok",
                "model": doubao.model if doubao else "n/a",
                "tts_enabled": tts_client is not None,
                "active_sessions": len(sessions),
            })
        elif parsed.path == "/xiaoai/webhook":
            self._handle_verify(parsed)
        elif parsed.path == "/sessions":
            self._send_json(200, {"count": len(sessions), "sessions": list(sessions.keys())[:50]})
        elif parsed.path.startswith("/audio/"):
            self._send_audio(AUDIO_DIR / os.path.basename(parsed.path))
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/xiaoai/webhook":
            self._handle_webhook()
        elif parsed.path == "/debug/chat":
            self._handle_debug_chat()
        else:
            self._send_json(404, {"error": "not found"})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/sessions/"):
            sid = parsed.path.split("/sessions/", 1)[1]
            if sid in sessions:
                del sessions[sid]
                self._send_json(200, {"status": "deleted", "session_id": sid})
            else:
                self._send_json(404, {"status": "not_found"})
        else:
            self._send_json(404, {"error": "not found"})

    def _handle_verify(self, parsed):
        params = parse_qs(parsed.query)
        verify_token = config.get("xiaoai", {}).get("verify_token", "")
        sig = params.get("signature", [""])[0]
        ts = params.get("timestamp", [""])[0]
        nonce = params.get("nonce", [""])[0]
        echostr = params.get("echostr", [""])[0]
        if verify_token:
            sorted_str = "".join(sorted([verify_token, ts, nonce]))
            if hashlib.sha1(sorted_str.encode()).hexdigest() != sig:
                self._send_json(403, {"error": "signature verification failed"})
                return
        self._send_json(200, {"echostr": echostr} if echostr else {"status": "ok"})

    def _handle_webhook(self):
        try:
            body = json.loads(self._read_body())
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid json"})
            return
        logger.info("📥 请求: %s", json.dumps(body, ensure_ascii=False)[:400])
        session_info = body.get("session", {})
        session_id = session_info.get("session_id", "default")
        is_new = session_info.get("new", False)
        user_query = body.get("request", {}).get("query", "").strip()
        if not user_query:
            self._send_json(200, build_response("嗯？我好像没听清楚，你再说一遍？"))
            return
        if is_new or session_id not in sessions:
            sessions[session_id] = []
        sessions[session_id].append({"role": "user", "content": user_query})
        if len(sessions[session_id]) > MAX_SESSION_MESSAGES:
            sessions[session_id] = sessions[session_id][-MAX_SESSION_MESSAGES:]
        system_prompt = config.get("doubao", {}).get("system_prompt", DEFAULT_SYSTEM_PROMPT)
        try:
            reply = doubao.chat(
                messages=sessions[session_id],
                system_prompt=system_prompt,
                temperature=config.get("doubao", {}).get("temperature", 0.6),
                max_tokens=config.get("doubao", {}).get("max_tokens", 256),
            )
        except Exception as e:
            logger.error("❌ 豆包调用失败: %s", e)
            self._send_json(200, build_response("抱歉，豆包好像走神了，稍等再试试吧～"))
            return
        sessions[session_id].append({"role": "assistant", "content": reply})
        if len(sessions[session_id]) > MAX_SESSION_MESSAGES:
            sessions[session_id] = sessions[session_id][-MAX_SESSION_MESSAGES:]
        logger.info("💬 豆包回复: %s", reply[:200])
        audio_url = None
        if tts_client:
            try:
                audio_id = hashlib.md5(reply.encode()).hexdigest()[:12]
                audio_path = AUDIO_DIR / f"{audio_id}.mp3"
                if not audio_path.exists():
                    tts_client.synthesize(reply, str(audio_path))
                audio_url = f"{PUBLIC_BASE_URL.rstrip('/')}/audio/{audio_id}.mp3"
            except Exception as e:
                logger.warning("⚠️ TTS 失败，回退文本: %s", e)
        self._send_json(200, build_response(reply, audio_url=audio_url))

    def _handle_debug_chat(self):
        try:
            body = json.loads(self._read_body())
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid json"})
            return
        query = body.get("query", "").strip()
        if not query:
            self._send_json(400, {"error": "missing query"})
            return
        try:
            reply = doubao.chat(
                messages=[{"role": "user", "content": query}],
                system_prompt=config.get("doubao", {}).get("system_prompt", DEFAULT_SYSTEM_PROMPT),
            )
        except Exception as e:
            self._send_json(500, {"error": str(e)})
            return
        audio_url = None
        if tts_client:
            try:
                audio_id = hashlib.md5(reply.encode()).hexdigest()[:12]
                audio_path = AUDIO_DIR / f"{audio_id}.mp3"
                if not audio_path.exists():
                    tts_client.synthesize(reply, str(audio_path))
                audio_url = f"{PUBLIC_BASE_URL.rstrip('/')}/audio/{audio_id}.mp3"
            except Exception:
                pass
        self._send_json(200, {"reply": reply, "audio_url": audio_url})


def main():
    global doubao, config, PUBLIC_BASE_URL

    config = load_config()
    doubao_cfg = config.get("doubao", {})
    api_key = doubao_cfg.get("api_key")

    if not api_key:
        logger.error("❌ 未配置 DOUBAO_API_KEY！")
        logger.error("   export DOUBAO_API_KEY='your-key'")
        sys.exit(1)

    PUBLIC_BASE_URL = config.get("server", {}).get("public_base_url", "") or os.environ.get(
        "PUBLIC_BASE_URL", "http://localhost:8080"
    )

    doubao = DoubaoClient(
        api_key=api_key,
        model=doubao_cfg.get("model", "doubao-lite-2"),
        base_url=doubao_cfg.get("base_url", "https://ark.cn-beijing.volces.com/api/v3"),
        timeout=doubao_cfg.get("timeout", 30.0),
    )
    logger.info("✅ 豆包客户端就绪 (model=%s)", doubao.model)

    # 启动预热 — 唤醒模型缓存，消除首次对话延迟
    doubao.warmup()

    init_tts()

    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(
        os.environ.get("PORT", config.get("server", {}).get("port", 8080))
    )

    # 启动自唤醒（防止 Render 免费实例休眠）
    from keepalive import start_keepalive
    start_keepalive(port)

    server = HTTPServer(("0.0.0.0", port), XiaoAiHandler)
    logger.info("╔══════════════════════════════════════════╗")
    logger.info("║   🚀 豆包 × 小米音箱 桥接服务已启动     ║")
    logger.info("╠══════════════════════════════════════════╣")
    logger.info("║   聊天界面: http://localhost:%d/      ║", port)
    logger.info("║   健康检查: http://localhost:%d/health ║", port)
    logger.info("║   小爱回调: /xiaoai/webhook            ║")
    logger.info("╚══════════════════════════════════════════╝")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("👋 服务关闭")
        server.shutdown()


if __name__ == "__main__":
    main()
