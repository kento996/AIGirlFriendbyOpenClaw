"""
ping.py — 执行一次完整的主动消息流程。
可作为独立脚本运行，也可被 scheduler.py 调用。

用法：
    python src/FindMe/ping.py              # dev 模式（单次执行）
    ENV=prod python src/FindMe/ping.py    # prod 模式（单次执行）
"""

import json
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# ── 路径 ──────────────────────────────────────────────────────────────────────
_HERE = Path(__file__).parent
_ENV_FILE = _HERE / ".env"
_LAST_PING_FILE = _HERE / "last_ping.json"

# ── 导入本地模块 ──────────────────────────────────────────────────────────────
sys.path.insert(0, str(_HERE))
from content import ContentType, get_content
from gateway import GatewayClient
from session_guard import SessionGuard


# ── 配置加载 ──────────────────────────────────────────────────────────────────

def _load_env() -> None:
    """从 .env 文件加载环境变量（不覆盖已有的系统环境变量）。"""
    if not _ENV_FILE.exists():
        return
    with _ENV_FILE.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


def _resolve_session_jsonl(session_key: str) -> Optional[Path]:
    """从 sessions.json 按 session key 动态解析当前 JSONL 文件路径。"""
    sessions_json = Path.home() / ".openclaw/agents/main/sessions/sessions.json"
    try:
        data = json.loads(sessions_json.read_text(encoding="utf-8"))
        session_id = data[session_key]["sessionId"]
        return Path.home() / f".openclaw/agents/main/sessions/{session_id}.jsonl"
    except Exception as e:
        print(f"[FindMe] 无法解析 session JSONL：{e}")
        return None


def _get_config() -> tuple:
    _load_env()
    url = os.environ.get("GATEWAY_URL", "http://127.0.0.1:18789/v1/chat/completions")
    token = os.environ.get("GATEWAY_TOKEN", "")
    session_key = os.environ.get("SESSION_KEY", "")
    env = os.environ.get("ENV", "dev")
    session_jsonl = _resolve_session_jsonl(session_key) if session_key else None

    missing = [name for name, val in [("GATEWAY_TOKEN", token), ("SESSION_KEY", session_key)] if not val]
    if missing:
        print(f"[✗] 缺少必要配置：{', '.join(missing)}")
        sys.exit(1)

    return url, token, session_key, env, session_jsonl


# ── last_ping.json 维护 ────────────────────────────────────────────────────────

def _load_last_ping() -> dict:
    if _LAST_PING_FILE.exists():
        try:
            return json.loads(_LAST_PING_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_last_ping(data: dict) -> None:
    _LAST_PING_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ── 冷却检查（prod 专用）─────────────────────────────────────────────────────

def _is_cooled_down(scene: str, last_ping: dict) -> bool:
    """同一 scene 24小时内只发一次，返回 True 表示已冷却可发送。"""
    last_time_str = last_ping.get(scene)
    if not last_time_str:
        return True
    try:
        last_time = datetime.fromisoformat(last_time_str)
    except ValueError:
        return True
    return datetime.now() - last_time >= timedelta(hours=24)


# ── 主流程 ────────────────────────────────────────────────────────────────────

def run(scene: str = "random", content_type: ContentType = None) -> bool:
    """
    执行一次主动消息。
    content_type=None 时随机选择 SCENE 或 BROWSE（各 50%）。
    返回 True 表示成功发送，False 表示跳过（冷却/概率过滤）。
    """
    url, token, session_key, env, session_jsonl = _get_config()
    is_dev = env == "dev"
    now_str = datetime.now().strftime("%H:%M")

    if is_dev:
        print(f"[{now_str}] 模式: dev | scene={scene}")

    # ── SessionGuard 检查（最优先，dev/prod 均生效）────────────────────────────
    if session_jsonl is not None:
        guard = SessionGuard(session_jsonl)
        should, reason = guard.should_send()
        if not should:
            print(f"[{now_str}] ⏭ 已跳过（{reason}）")
            return False
        if is_dev:
            last_user = guard.get_last_user_message_time()
            last_asst = guard.get_last_assistant_message_time()
            print(f"[{now_str}] guard 通过 | 老公最后回复: {last_user} | 条条最后发送: {last_asst}")
    elif is_dev:
        print(f"[{now_str}] 未配置 SESSION_JSONL，跳过 session_guard 检查")

    # ── 随机选 content_type ───────────────────────────────────────────────────
    if content_type is None:
        content_type = random.choice([ContentType.SCENE, ContentType.BROWSE])

    if is_dev:
        print(f"[{now_str}] type={content_type.value}")

    # ── prod 过滤：冷却 + 概率 ────────────────────────────────────────────────
    if not is_dev:
        last_ping = _load_last_ping()

        if not _is_cooled_down(scene, last_ping):
            print(f"[{now_str}] ⏭ 已跳过（冷却中：{scene}）")
            return False

        if random.random() > 0.70:
            print(f"[{now_str}] ⏭ 已跳过（概率过滤）")
            return False

    # ── 生成内容 ──────────────────────────────────────────────────────────────
    gateway = GatewayClient(url, token)

    if is_dev:
        print(f"[{now_str}] 正在生成内容（{content_type.value}）...")

    try:
        prompt = get_content(content_type, scene=scene, gateway=gateway)
    except Exception as e:
        print(f"[{now_str}] ✗ 内容生成失败：{e}")
        return False

    if is_dev:
        print(f"[{now_str}] prompt → {prompt}")
        print(f"[{now_str}] 正在发送到飞书 session...")

    # ── 发送到飞书 ────────────────────────────────────────────────────────────
    try:
        reply = gateway.send(prompt, session_key)
    except Exception as e:
        print(f"[{now_str}] ✗ 发送失败：{e}")
        return False

    if is_dev:
        print(f"[{now_str}] 女友说: {reply}")
        print(f"[{now_str}] ✅ 完成，去飞书私信看看吧")
    else:
        print(f"[{now_str}] ✅ scene={scene} type={content_type.value}")

    # ── 更新 last_ping.json ───────────────────────────────────────────────────
    last_ping = _load_last_ping()
    last_ping[scene] = datetime.now().isoformat()
    _save_last_ping(last_ping)

    return True


if __name__ == "__main__":
    success = run()
    sys.exit(0 if success else 1)
