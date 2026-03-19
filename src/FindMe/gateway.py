"""
gateway.py — 封装所有与 OpenClaw Gateway 的 HTTP 通信。
只用标准库：urllib.request / json，不安装任何第三方包。
"""

import json
import time
import urllib.error
import urllib.request


class GatewayClient:
    def __init__(self, url: str, token: str):
        self.url = url
        self.token = token

    def _post(self, message: str, session_key: str, timeout: int) -> str:
        """内部方法：构建请求、发送、解析响应、处理异常。"""
        payload = {
            "model": "openclaw",
            "stream": False,
            "messages": [{"role": "user", "content": message}],
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.token}",
                "x-openclaw-session-key": session_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as e:
            raise ConnectionError(f"无法连接到网关 {self.url}：{e.reason}") from e
        except TimeoutError:
            raise TimeoutError(f"请求超时（{timeout}s），请检查网关是否正常运行") from None

        try:
            return result["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as e:
            raise ValueError(f"响应格式异常，原始内容：{result}") from e

    def send(self, message: str, session_key: str, timeout: int = 120) -> str:
        """向指定 session 发送消息，返回回复文本。"""
        return self._post(message, session_key, timeout)

    def send_temp(self, message: str, timeout: int = 120) -> str:
        """用临时 session（不污染飞书对话）发送消息，返回回复文本。"""
        temp_session = f"findme-temp-{int(time.time() * 1000)}"
        return self._post(message, temp_session, timeout)
