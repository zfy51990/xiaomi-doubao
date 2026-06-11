"""
自唤醒模块 — 防止 Render 等免费云平台实例休眠
Render 免费 Web Service 约 15 分钟无请求后休眠。
每 5 分钟自检一次，确保首次请求无需冷启动。
"""

import threading
import time
import logging
import urllib.request

logger = logging.getLogger("keepalive")

_KEEPALIVE_INTERVAL = 300  # 5 分钟


def start_keepalive(port: int = 8080):
    """启动后台自唤醒线程"""

    def _ping():
        time.sleep(30)  # 等服务完全启动
        url = f"http://127.0.0.1:{port}/health"
        while True:
            try:
                urllib.request.urlopen(url, timeout=5)
            except Exception:
                pass
            time.sleep(_KEEPALIVE_INTERVAL)

    t = threading.Thread(target=_ping, daemon=True)
    t.start()
    logger.info("🔄 自唤醒已启动 (每 %ds 自检，防云平台休眠)", _KEEPALIVE_INTERVAL)
