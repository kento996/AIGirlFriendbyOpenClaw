"""
tts.py — 直接调用 gptsapi TTS API 生成 mp3 音频文件。
不走 OpenClaw Gateway，直接请求 TTS 接口。
"""

import json
import urllib.error
import urllib.request
from pathlib import Path


def generate(
    text: str,
    api_url: str,
    api_key: str,
    model: str,
    voice: str,
    output_path: str,
) -> bool:
    """
    直接调用 OpenAI 兼容 TTS API 生成音频，写入 output_path（mp3）。
    返回 True 表示成功，False 表示失败。
    """
    if not text.strip():
        return False

    payload = {
        "model": model,
        "input": text,
        "voice": voice,
        "response_format": "mp3",
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            audio_bytes = resp.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(f"[VoicePlay] ✗ TTS 请求失败：HTTP {e.code} {e.reason} | body={body}")
        return False
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"[VoicePlay] ✗ TTS 请求失败：{e}")
        return False

    if not audio_bytes:
        print("[VoicePlay] ✗ TTS 返回空响应")
        return False

    try:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(audio_bytes)
    except OSError as e:
        print(f"[VoicePlay] ✗ 写入音频文件失败：{e}")
        return False

    return True
