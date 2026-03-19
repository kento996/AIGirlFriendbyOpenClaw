"""
watcher.py — 监听飞书 session JSONL 文件，检测条条新回复并触发语音播放。

启动后只处理新增消息，历史消息不会重放。
Ctrl+C 退出。

用法：
    python src/VoicePlay/watcher.py
"""

import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))

import player
import rewriter
import tts


# ── .env 加载 ─────────────────────────────────────────────────────────────────

def _load_env() -> None:
    env_file = _HERE / ".env"
    if not env_file.exists():
        return
    with env_file.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


def _resolve_session_jsonl(session_key: str) -> str:
    """从 sessions.json 按 session key 动态解析当前 JSONL 文件路径。"""
    sessions_json = Path.home() / ".openclaw/agents/main/sessions/sessions.json"
    try:
        data = json.loads(sessions_json.read_text(encoding="utf-8"))
        session_id = data[session_key]["sessionId"]
        return str(Path.home() / f".openclaw/agents/main/sessions/{session_id}.jsonl")
    except Exception as e:
        print(f"[VoicePlay] 无法解析 session JSONL：{e}")
        return ""


def _get_config() -> dict:
    _load_env()

    session_key = os.environ.get("SESSION_KEY", "")
    return {
        "session_jsonl":  _resolve_session_jsonl(session_key) if session_key else "",
        "gateway_url":    os.environ.get("GATEWAY_URL", "http://127.0.0.1:18789/v1/chat/completions"),
        "gateway_token":  os.environ.get("GATEWAY_TOKEN", ""),
        "tts_api_url":    os.environ.get("TTS_API_URL", "https://api.gptsapi.net/v1/audio/speech"),
        "tts_api_key":    os.environ.get("TTS_API_KEY", ""),
        "tts_model":      os.environ.get("TTS_MODEL", "tts-1"),
        "tts_voice":      os.environ.get("TTS_VOICE", "nova"),
        "audio_tmp":      os.environ.get("AUDIO_TMP", "/tmp/voiceplay_output.mp3"),
    }


# ── 消息提取 ──────────────────────────────────────────────────────────────────

# 纯表情、纯链接的正则
_RE_URL = re.compile(r'https?://\S+')
_RE_WECHAT_EMOJI = re.compile(r'^\s*(\[[^\]]+\]\s*)+$')


def extract_text(message: dict) -> Optional[str]:
    """
    从 message 字段提取纯文字内容。
    返回 None 表示跳过（工具调用、空内容、纯链接等）。
    """
    content = message.get("content", "")

    if isinstance(content, str):
        text = content.strip()
    elif isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                t = item.get("text", "").strip()
                if t:
                    parts.append(t)
        if not parts:
            return None  # 纯工具调用，无文字
        text = "\n".join(parts)
    else:
        return None

    if not text:
        return None

    # 纯微信表情
    if _RE_WECHAT_EMOJI.match(text):
        return None

    # 纯链接
    stripped = _RE_URL.sub("", text).strip()
    if not stripped:
        return None

    return text


def _parse_new_lines(path: Path, offset: int) -> tuple[list[dict], int]:
    """
    从 offset 字节处开始读取文件新增内容，解析为消息列表。
    返回 (新消息列表, 新的文件大小)。
    """
    try:
        current_size = path.stat().st_size
    except OSError:
        return [], offset

    if current_size <= offset:
        return [], offset

    new_messages = []
    with path.open("rb") as f:
        f.seek(offset)
        chunk = f.read(current_size - offset)

    for raw in chunk.split(b"\n"):
        raw = raw.strip()
        if not raw:
            continue
        try:
            entry = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue

        if entry.get("type") != "message":
            continue
        msg = entry.get("message", {})
        if msg.get("role") == "assistant":
            new_messages.append(msg)

    return new_messages, current_size


# ── 核心监听循环 ──────────────────────────────────────────────────────────────

def watch(cfg: dict) -> None:
    jsonl_path = Path(cfg["session_jsonl"])

    if not jsonl_path.exists():
        print(f"[VoicePlay] ✗ JSONL 文件不存在：{jsonl_path}")
        sys.exit(1)

    # 记录当前文件大小，只处理启动后新增的内容
    initial_size = jsonl_path.stat().st_size
    offset = initial_size

    print(f"[VoicePlay] 启动，监听: {jsonl_path}")
    print(f"[VoicePlay] 声音: {cfg['tts_voice']} | Gateway: {cfg['gateway_url']}")
    print("[VoicePlay] 等待新消息...")

    while True:
        try:
            time.sleep(0.5)

            # 检查文件是否有新内容
            try:
                current_size = jsonl_path.stat().st_size
            except OSError:
                continue

            if current_size <= offset:
                continue

            new_messages, offset = _parse_new_lines(jsonl_path, offset)

            for msg in new_messages:
                _handle_message(msg, cfg)

        except KeyboardInterrupt:
            print("\n[VoicePlay] 已退出")
            break


def _handle_message(msg: dict, cfg: dict) -> None:
    """处理一条 assistant 消息：改写 → TTS → 播放。"""
    now_str = datetime.now().strftime("%H:%M")

    text = extract_text(msg)
    if text is None:
        print(f"[{now_str}] ⏭ 跳过（工具调用）")
        return

    original_preview = text[:20].replace("\n", " ")

    # 等待上一条播放完成
    if player.is_playing():
        time.sleep(0.5)

    # 改写
    script = rewriter.rewrite(
        text,
        cfg["gateway_url"], cfg["gateway_token"],
    )
    script_preview = script[:20].replace("\n", " ")

    # TTS
    ok = tts.generate(
        script,
        cfg["tts_api_url"],
        cfg["tts_api_key"],
        cfg["tts_model"],
        cfg["tts_voice"],
        cfg["audio_tmp"],
    )
    if not ok:
        print(f"[{now_str}] ✗ TTS 失败，跳过")
        return

    print(f"[{now_str}] 🔊 {original_preview}... → {script_preview}...")

    # 播放
    player.play(cfg["audio_tmp"])


# ── 入口 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cfg = _get_config()

    missing = [k for k in ("session_jsonl", "gateway_token") if not cfg.get(k)]
    if missing:
        print(f"[VoicePlay] ✗ 缺少必要配置：{', '.join(missing)}")
        print("    请复制 .env.example 为 .env 并填写配置")
        sys.exit(1)

    watch(cfg)
