"""
维护各游戏的版本开始时间：public/<游戏>/versions/versions.json。

历史部分是一次性整理并核对过的数据，本脚本不改动；
每次运行读取 Ennead API 的卡池日历（当前与下一版本的卡池，带版本号与开始时间），
把文件里还没有的版本追加进去，开始时间取该版本最早卡池的开始时间。
自动追加的条目带 "source": "ennead"，在版本开始之前若日历时间变化会同步更新，开始之后不再改。

请求失败或数据异常时只输出警告、不改文件，不让工作流失败。

用法：
    python scripts/build_versions.py                 # 写入 public/
    python scripts/build_versions.py --out X         # 写入 X/<游戏>/versions/
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 输出目录名 → Ennead 的游戏名
GAMES = {
    "genshin": "genshin",
    "starrail": "starrail",
    "zzz": "zenless",
}

CALENDAR_URL = "https://api.ennead.cc/mihoyo/{game}/calendar"
USER_AGENT = "Moonward-Assets/1.0 (+https://github.com/TurmoilZoom/Moonward-Assets)"
VERSION_PATTERN = re.compile(r"^\d+\.\d+$")
CHINA = timezone(timedelta(hours=8))

# 新版本的开始时间须在这个范围内，防止日历数据异常写进离谱的时间
MAX_PAST = timedelta(days=60)
MAX_FUTURE = timedelta(days=120)


def warn(message: str) -> None:
    """输出警告；在 GitHub Actions 里显示为注释。"""
    prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") else "警告："
    print(f"{prefix}{message}")


def version_key(version: str) -> tuple[int, int]:
    """把 "3.4" 转成可比较的 (3, 4)。"""
    major, minor = version.split(".")
    return int(major), int(minor)


def fetch_calendar(game: str, retries: int = 3) -> dict | None:
    """
    读取 Ennead 卡池日历。

    Args:
        game: Ennead 的游戏名。
        retries: 失败重试次数。

    Returns:
        日历 JSON；全部失败时返回 None。
    """
    url = CALENDAR_URL.format(game=game)
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as ex:
            if attempt == retries - 1:
                warn(f"{game} 日历获取失败：{ex}")
                return None
            time.sleep(5)
    return None


def version_starts(calendar: dict) -> dict[str, datetime]:
    """
    从日历的卡池里取每个版本最早的开始时间。

    Args:
        calendar: Ennead 日历 JSON。

    Returns:
        版本号 → 开始时间（UTC+8）。
    """
    starts: dict[str, datetime] = {}
    for banner in calendar.get("banners") or []:
        version = str(banner.get("version") or "").strip()
        start_time = banner.get("start_time")
        if not VERSION_PATTERN.match(version) or not isinstance(start_time, (int, float)) or start_time <= 0:
            continue
        start = datetime.fromtimestamp(start_time, CHINA)
        if version not in starts or start < starts[version]:
            starts[version] = start
    return starts


def merge(versions: list[dict], incoming: dict[str, datetime], now: datetime, game: str) -> bool:
    """
    把日历里的版本合并进版本列表（原地修改）。

    Args:
        versions: 现有版本列表，按时间升序。
        incoming: 日历里的版本开始时间。
        now: 当前时间。
        game: 游戏目录名，用于日志。

    Returns:
        有变化时为 True。
    """
    changed = False
    by_version = {item["version"]: item for item in versions}
    for version in sorted(incoming, key=version_key):
        start = incoming[version]
        existing = by_version.get(version)
        if existing is not None:
            # 只有自动追加、且还没开始的版本才跟随日历调整
            existing_start = datetime.fromisoformat(existing["start"])
            if existing.get("source") == "ennead" and existing_start > now and start != existing_start:
                print(f"{game} {version}：开始时间 {existing_start.isoformat()} → {start.isoformat()}")
                existing["start"] = start.isoformat()
                changed = True
            continue
        last = versions[-1]
        if version_key(version) <= version_key(last["version"]):
            warn(f"{game} {version} 不晚于已有的最后一个版本 {last['version']}，跳过")
            continue
        if start <= datetime.fromisoformat(last["start"]):
            warn(f"{game} {version} 的开始时间 {start.isoformat()} 不晚于 {last['version']}，跳过")
            continue
        if not (now - MAX_PAST <= start <= now + MAX_FUTURE):
            warn(f"{game} {version} 的开始时间 {start.isoformat()} 超出合理范围，跳过")
            continue
        print(f"{game} {version}：新增，开始于 {start.isoformat()}")
        item = {"version": version, "start": start.isoformat(), "source": "ennead"}
        versions.append(item)
        by_version[version] = item
        changed = True
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "public", help="发布目录")
    parser.add_argument("--state", type=Path, default=ROOT / "data", help="状态目录（本脚本不使用，与其他脚本参数一致）")
    args = parser.parse_args()

    now = datetime.now(CHINA)
    summary: list[str] = []
    for folder, game in GAMES.items():
        path = args.out / folder / "versions" / "versions.json"
        if not path.exists():
            warn(f"{path} 不存在，历史数据须先手动整理，跳过 {folder}")
            continue
        document = json.loads(path.read_text(encoding="utf-8"))
        versions: list[dict] = document["versions"]
        calendar = fetch_calendar(game)
        if calendar is None:
            summary.append(f"- {folder}：日历获取失败，未更新")
            continue
        if merge(versions, version_starts(calendar), now, folder):
            text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
            path.write_text(text, encoding="utf-8", newline="\n")
            summary.append(f"- {folder}：已更新，最新 {versions[-1]['version']}（{versions[-1]['start']}）")
        else:
            summary.append(f"- {folder}：无变化，最新 {versions[-1]['version']}")

    print("\n".join(summary))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as f:
            f.write("### */versions\n\n" + "\n".join(summary) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
