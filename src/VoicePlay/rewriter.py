"""
rewriter.py — 把女友的文字回复改写成适合朗读的口语化语音稿。
通过 OpenClaw Gateway 临时 session 调用，不污染飞书对话。
"""

import json
import time
import urllib.error
import urllib.request

REWRITE_PROMPT = """把下面这条消息改写成适合语音朗读的口语版本。

改写规则：
- 保持条条的语气：简短、口语化、自然
- 去掉链接（URL），用"我给你发了链接"替代
- 去掉 Markdown 格式（**粗体**、表格等）
- 去掉微信表情（[旺柴] 这类），保留语气就好
- 数字和专有名词正常读
- 如果原文已经很短（少于15字），可以直接用，不用改
- 只输出改写后的文字，不加任何解释

原文：
{text}"""


def rewrite(text: str, gateway_url: str, gateway_token: str) -> str:
    """
    通过 OpenClaw Gateway 临时 session 改写文字为口语化语音稿。
    改写失败时返回原文（降级处理，不中断播放流程）。
    """
    if not text.strip():
        return text

    temp_session = f"voiceplay-rewrite-{int(time.time() * 1000)}"
    payload = {
        "model": "openclaw",
        "stream": False,
        "messages": [{"role": "user", "content": REWRITE_PROMPT.format(text=text)}],
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        gateway_url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {gateway_token}",
            "x-openclaw-session-key": temp_session,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        return result["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"[VoicePlay] ✗ 改写失败（使用原文）：{e}")
        return text
