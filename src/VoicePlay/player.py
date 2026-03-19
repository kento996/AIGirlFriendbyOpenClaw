"""
player.py — Mac 本地音频播放（afplay）。
"""

import subprocess
from pathlib import Path


def play(audio_path: str) -> bool:
    """
    用 afplay 同步播放音频文件，播放完成后删除临时文件。
    返回 True 表示成功。
    """
    path = Path(audio_path)
    if not path.exists():
        print(f"[VoicePlay] ✗ 音频文件不存在：{audio_path}")
        return False

    try:
        subprocess.run(["afplay", str(path)], check=True)
    except subprocess.CalledProcessError as e:
        print(f"[VoicePlay] ✗ afplay 播放失败：{e}")
        return False
    except FileNotFoundError:
        print("[VoicePlay] ✗ afplay 命令不存在（需要 macOS）")
        return False
    finally:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    return True


def is_playing() -> bool:
    """检查是否有 afplay 进程在运行。"""
    result = subprocess.run(
        ["pgrep", "-x", "afplay"],
        capture_output=True,
    )
    return result.returncode == 0
