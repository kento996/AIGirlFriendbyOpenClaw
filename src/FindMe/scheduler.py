"""
scheduler.py — 定时触发 ping.py，是唯一的运行入口。

用法：
    python src/FindMe/scheduler.py            # dev 模式
    ENV=prod python src/FindMe/scheduler.py   # prod 模式
"""

import os
import sys
import time
from pathlib import Path

import schedule

_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))

# 加载 .env（scheduler 最先启动，需要读取 ENV）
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

_load_env()

from content import ContentType
from ping import run


ENV = os.environ.get("ENV", "dev")
IS_DEV = ENV == "dev"

# ── prod 时间表 ────────────────────────────────────────────────────────────────

def _job(scene: str, content_type: ContentType = None):
    """包装 run()，供 schedule 调用。"""
    run(scene=scene, content_type=content_type)


def _setup_prod_schedule():
    # 固定时间点
    schedule.every().day.at("08:30").do(_job, scene="morning", content_type=ContentType.SCENE)
    schedule.every().day.at("12:10").do(_job, scene="lunch", content_type=None)
    schedule.every().day.at("21:00").do(_job, scene="evening", content_type=ContentType.BROWSE)
    schedule.every().day.at("23:00").do(_job, scene="bedtime", content_type=ContentType.SCENE)

    # 工作日 17:30 下班
    schedule.every().monday.at("17:30").do(_job, scene="afterwork", content_type=None)
    schedule.every().tuesday.at("17:30").do(_job, scene="afterwork", content_type=None)
    schedule.every().wednesday.at("17:30").do(_job, scene="afterwork", content_type=None)
    schedule.every().thursday.at("17:30").do(_job, scene="afterwork", content_type=None)
    schedule.every().friday.at("17:30").do(_job, scene="afterwork", content_type=None)

    # 每3小时随机触发（10/13/16/19/22点），BROWSE 模式
    for hour in ["10:00", "13:00", "16:00", "19:00", "22:00"]:
        schedule.every().day.at(hour).do(_job, scene="random", content_type=ContentType.BROWSE)


# ── dev 时间表 ─────────────────────────────────────────────────────────────────

def _setup_dev_schedule():
    print("[scheduler] dev 模式：10 秒后触发一次，之后每 10 秒检查调度")
    # 10 秒后触发一次测试
    _start_time = time.time()
    _triggered = [False]

    def _once():
        if not _triggered[0] and time.time() - _start_time >= 10:
            _triggered[0] = True
            print("[scheduler] 触发测试 ping...")
            run(scene="random", content_type=None)

    schedule.every(10).seconds.do(_once)


# ── 主入口 ────────────────────────────────────────────────────────────────────

def main():
    mode = "prod" if not IS_DEV else "dev"
    print(f"[scheduler] 启动（{mode} 模式）")

    if IS_DEV:
        _setup_dev_schedule()
        check_interval = 10
    else:
        _setup_prod_schedule()
        check_interval = 30

    while True:
        schedule.run_pending()
        time.sleep(check_interval)


if __name__ == "__main__":
    main()
