"""
生成 genshin/beyond 资源：物品数据（GenshinBeyondGachaInfo.json）与物品图标。

数据：以已发布的物品数据为底，已有物品原样保留；新物品的星级与图标从 AnimeGameData 推导。
仍缺名称或图标时，再用元数据镜像补充；镜像取不到只警告，不影响更新。
图标：按 ICON_SOURCES 顺序下载缺失的图标，统一缩放到不超过 256px 的 PNG；
装有 pngquant 时再做有损压缩（达不到画质下限则保留无损）。

用法：
    python scripts/build_beyond.py                 # 输出到 public/，状态写入 data/
    python scripts/build_beyond.py --out X --state Y
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

AGD_EXCEL_URL = "https://gitlab.com/Dimbreath/animegamedata2/-/raw/main/ExcelBinOutput/{name}.json"
# 可选来源：原仓库已不可用，这是其他人维护的镜像，不保证继续更新。
METADATA_MIRROR_URL = "https://raw.githubusercontent.com/wangdage12/Snap.Metadata/main/Genshin/CHS/BeyondItem.json"

# 按顺序尝试；上游 Starward 为原图 PNG，Nanoka 只有 webp。
ICON_SOURCES = [
    ("starward", "https://starward-static.scighost.com/game-assets/genshin/beyond/{name}.png"),
    ("nanoka", "https://static.nanoka.cc/assets/gi/{name}.webp"),
]

MAX_ICON_SIZE = 256
DOWNLOAD_WORKERS = 6
USER_AGENT = "Moonward-Assets/1.0 (+https://github.com/TurmoilZoom/Moonward-Assets)"

# 图标名来自外部数据，只接受资源名字符，防止路径穿越。
ICON_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")

# 已发布数据里图标字段的格式，取出其中的图标名。
ICON_PATH_PATTERN = re.compile(r"^icons/([A-Za-z0-9_]+)\.png$")

# 游戏数据的物品数低于已发布的该比例时视为上游数据异常，中止更新。
MIN_ITEM_RATIO = 0.9

# 推导规则与已发布图标的一致率低于该值时，视为游戏数据的结构变了，停用这类规则。
MIN_MATCH_RATIO = 0.9


def annotate(level: str, message: str) -> None:
    """
    输出警告或错误；在 GitHub Actions 里显示为注释。

    Args:
        level: "warning" 或 "error"。
        message: 内容。
    """
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::{level}::{message}")
    else:
        print(f"{'错误' if level == 'error' else '警告'}：{message}")


def fetch(url: str, timeout: int = 60, retries: int = 3) -> bytes | None:
    """
    下载 URL 内容。

    Args:
        url: 地址。
        timeout: 单次请求超时（秒）。
        retries: 失败重试次数（404 不重试）。
    Returns:
        响应内容；404 或多次失败返回 None。
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                return None
        # 连接中断、超时、分块不完整等都按可重试处理。
        except (http.client.HTTPException, OSError):
            pass
        time.sleep(2 * (attempt + 1))
    return None


def fetch_json(url: str):
    """
    下载并解析 JSON；失败直接退出，避免用残缺数据覆盖已发布内容。

    Args:
        url: 地址。
    Returns:
        解析后的对象。
    """
    data = fetch(url, timeout=120)
    if data is None:
        sys.exit(f"下载失败：{url}")
    return json.loads(data)


def emoji_icon_name(prefab_name: str) -> str:
    """
    表情预制体名 → 图标名，例如 Beyd_Eff_UI_Emoji_Common_Rare_18 → UI_UGC_Emoji_Rare_18。

    Args:
        prefab_name: BeyondEmojiExcelConfigData 的 prefabName。
    Returns:
        图标名。
    """
    return re.sub(r"^Beyd_Eff_UI_Emoji_(Common_)?", "UI_UGC_Emoji_", prefab_name)


def use_param(material: dict, use_op: str) -> int | None:
    """
    取物品使用效果的第一个参数（指向表情、形录等其他表的 Id）。

    Args:
        material: BydMaterialExcelConfigData 的一行。
        use_op: 使用效果类型。
    Returns:
        参数值；没有这种效果时返回 None。
    """
    for use in material.get("itemUse") or []:
        if use.get("useOp") == use_op:
            param = (use.get("useParam") or [""])[0]
            return int(param) if param.isdigit() else None
    return None


def drawing_icons(material_by_id: dict[int, dict], drawings: list[dict]) -> dict[int, str]:
    """
    推导形录的图标：形录自身没有图标，用它关联的装扮的图标。

    形录表的字段名是混淆过的，每个大版本都可能变，所以按取值特征定位：
    与形录物品的参数重合最多的整数字段是 Id，取值都是有图标物品的整数列表字段是关联装扮。

    Args:
        material_by_id: 物品 Id → BydMaterialExcelConfigData 的一行。
        drawings: BeyondCostumeDrawingExcelConfigData.json。
    Returns:
        物品 Id → 图标名；定位不到字段时为空。
    """
    param_by_item = {}
    for item_id, material in material_by_id.items():
        param = use_param(material, "BYD_MATERIAL_USE_GAIN_COSTUME_DRAWING")
        if param is not None:
            param_by_item[item_id] = param
    params = set(param_by_item.values())

    id_fields: collections.Counter[str] = collections.Counter()
    link_fields: collections.Counter[str] = collections.Counter()
    for row in drawings:
        for key, value in row.items():
            if type(value) is int and value in params:
                id_fields[key] += 1
            elif isinstance(value, list) and value and all(type(x) is int and material_by_id.get(x, {}).get("icon") for x in value):
                link_fields[key] += 1
    if not id_fields or not link_fields:
        return {}
    id_field = id_fields.most_common(1)[0][0]
    link_field = link_fields.most_common(1)[0][0]
    links = {row[id_field]: row.get(link_field) or [] for row in drawings if id_field in row}

    result = {}
    for item_id, param in param_by_item.items():
        icons = {material_by_id[x]["icon"] for x in links.get(param, []) if material_by_id.get(x, {}).get("icon")}
        # 男女各有一套时，形录用的是不分性别的图标。
        if len(icons) > 1:
            icons = {re.sub(r"_(Girl|Boy)_", "_Optional_", x) for x in icons}
        if len(icons) == 1:
            result[item_id] = icons.pop()
    return result


def derive_icons(material_by_id: dict[int, dict], emojis: list[dict], drawings: list[dict]) -> dict[str, dict[int, str]]:
    """
    从游戏数据推导图标名。

    Args:
        material_by_id: 物品 Id → BydMaterialExcelConfigData 的一行。
        emojis: BeyondEmojiExcelConfigData.json。
        drawings: BeyondCostumeDrawingExcelConfigData.json。
    Returns:
        规则名 → （物品 Id → 图标名）。
    """
    prefab_by_emoji = {x["id"]: x.get("prefabName") or "" for x in emojis if "id" in x}
    emoji_icons = {}
    for item_id, material in material_by_id.items():
        # 表情物品没有 icon 字段，需经表情表的预制体名推出图标名。
        prefab = prefab_by_emoji.get(use_param(material, "BYD_MATERIAL_USE_GAIN_EMOJI"))
        if prefab:
            emoji_icons[item_id] = emoji_icon_name(prefab)
    return {
        "自带图标": {k: v["icon"] for k, v in material_by_id.items() if v.get("icon")},
        "表情": emoji_icons,
        "形录": drawing_icons(material_by_id, drawings),
    }


def find_broken_rules(rules: dict[str, dict[int, str]], published: dict[int, dict]) -> list[str]:
    """
    用已发布的图标检验各条推导规则，找出不再成立的（通常是游戏数据的结构变了）。

    Args:
        rules: derive_icons 的结果。
        published: 物品 Id → 已发布的物品（Icon 为图标名）。
    Returns:
        不再成立的规则名。
    """
    known = {k: v["Icon"] for k, v in published.items() if v["Icon"]}
    if not known:
        return []
    broken = []
    for rule, icons in rules.items():
        shared = [k for k in icons if k in known]
        matched = sum(icons[k] == known[k] for k in shared)
        if not shared or matched < len(shared) * MIN_MATCH_RATIO:
            broken.append(rule)
    return broken


def load_published(path: Path) -> dict[int, dict]:
    """
    读取已发布的物品数据，把图标路径还原为图标名。

    Args:
        path: GenshinBeyondGachaInfo.json。
    Returns:
        物品 Id → 物品；文件不存在时为空。
    """
    if not path.exists():
        return {}
    items = {}
    for x in json.loads(path.read_text(encoding="utf-8")):
        match = ICON_PATH_PATTERN.match(x["Icon"])
        items[x["Id"]] = {**x, "Icon": match.group(1) if match else ""}
    return items


def fetch_mirror() -> dict[int, dict]:
    """
    读取可选的元数据镜像；失败只警告。

    Returns:
        物品 Id → BeyondItem.json 的一项；取不到时为空。
    """
    data = fetch(METADATA_MIRROR_URL)
    if data is None:
        annotate("warning", f"元数据镜像下载失败，跳过：{METADATA_MIRROR_URL}")
        return {}
    try:
        return {int(x["Id"]): x for x in json.loads(data)}
    except (ValueError, KeyError, TypeError) as ex:
        annotate("warning", f"元数据镜像内容无法解析，跳过：{ex!r}")
        return {}


def resolve_items(published: dict[int, dict], material_by_id: dict[int, dict], icons: dict[int, str]) -> tuple[list[dict], list[int], list[str]]:
    """
    合并已发布数据与游戏数据，得到每个物品的 Id / 名称 / 星级 / 图标名。

    Args:
        published: 已发布的物品，已有的名称与图标不会被改动。
        material_by_id: 物品 Id → BydMaterialExcelConfigData 的一行。
        icons: 物品 Id → 从游戏数据推导出的图标名。
    Returns:
        物品列表（Icon 为图标名，可能为空）、推不出图标而未收录的新物品 Id、日志行。
    """
    items = {k: dict(v) for k, v in published.items()}
    logs: list[str] = []
    for item_id, material in material_by_id.items():
        item = items.get(item_id)
        if item is None:
            items[item_id] = {"Id": item_id, "Name": "", "Rank": int(material.get("rankLevel") or 0), "Icon": icons.get(item_id, "")}
        elif not item["Icon"]:
            item["Icon"] = icons.get(item_id, "")

    # 名称客户端用的是接口返回的，缺了也不影响显示；动作的图标在游戏数据里只有哈希，只能靠镜像。
    incomplete = [x for x in items.values() if not x["Icon"] or not x["Name"]]
    if incomplete:
        mirror = fetch_mirror()
        for item in incomplete:
            source = mirror.get(item["Id"], {})
            item["Name"] = item["Name"] or str(source.get("Name") or "")
            item["Icon"] = item["Icon"] or str(source.get("Icon") or "")

    for item in items.values():
        if item["Icon"] and not ICON_NAME_PATTERN.match(item["Icon"]):
            logs.append(f"非法图标名已忽略：{item['Id']} {item['Icon']!r}")
            item["Icon"] = ""

    # 没有图标的新物品不收录：客户端按整行覆盖，发布空图标会抹掉用户本地已有的图标；
    # 而遇到未收录的物品时，客户端会在更新抽卡记录后重新检查数据。
    unresolved = sorted(k for k, v in items.items() if not v["Icon"] and k not in published)
    for item_id in unresolved:
        del items[item_id]

    logs.append(f"已发布 {len(published)} 条，游戏数据 {len(material_by_id)} 条，缺名称或图标的 {len(incomplete)} 条")
    return sorted(items.values(), key=lambda x: x["Id"]), unresolved, logs


def download_icon(name: str, target: Path) -> str | None:
    """
    按来源顺序下载图标，缩放后保存为 PNG。

    Args:
        name: 图标名。
        target: 保存路径。
    Returns:
        成功的来源名；全部失败返回 None。
    """
    for source, template in ICON_SOURCES:
        data = fetch(template.format(name=name), timeout=30, retries=2)
        if not data:
            continue
        try:
            image = Image.open(io.BytesIO(data))
            image.load()
        except Exception:
            continue
        image = image.convert("RGBA")
        if max(image.size) > MAX_ICON_SIZE:
            image.thumbnail((MAX_ICON_SIZE, MAX_ICON_SIZE), Image.Resampling.LANCZOS)
        temp = target.with_suffix(".tmp")
        image.save(temp, "PNG", optimize=True)
        temp.replace(target)
        return source
    return None


def optimize_icon(path: Path, pngquant: str) -> None:
    """
    用 pngquant 有损压缩；达不到画质下限或压缩后更大时保留原文件。

    Args:
        path: PNG 路径。
        pngquant: pngquant 可执行文件路径。
    """
    temp = path.with_suffix(".tmp")
    result = subprocess.run(
        [pngquant, "--quality=80-100", "--speed=1", "--strip", "--skip-if-larger", "--force", "--output", str(temp), str(path)],
        capture_output=True,
    )
    # 0 = 已压缩；98 = 压缩后更大；99 = 达不到画质下限。后两种保留无损原图。
    if result.returncode == 0 and temp.exists():
        temp.replace(path)
    elif result.returncode not in (98, 99):
        raise RuntimeError(f"pngquant 失败（{result.returncode}）：{path.name} {result.stderr.decode(errors='ignore')}")
    if temp.exists():
        temp.unlink()


def write_text_atomic(path: Path, text: str) -> None:
    """
    原子写入文本（LF 换行）。

    Args:
        path: 目标路径。
        text: 内容。
    """
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8", newline="\n")
    temp.replace(path)


def dump_items(items: list[dict]) -> str:
    """
    每个物品一行，便于在 git 里看差异。

    Args:
        items: 物品列表。
    Returns:
        JSON 文本。
    """
    lines = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    return "[\n" + ",\n".join(lines) + "\n]\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "public", help="发布目录")
    parser.add_argument("--state", type=Path, default=ROOT / "data", help="图标清单等不发布的状态文件目录")
    args = parser.parse_args()

    beyond_dir = args.out / "genshin" / "beyond"
    icon_dir = beyond_dir / "icons"
    json_path = beyond_dir / "GenshinBeyondGachaInfo.json"
    manifest_path = args.state / "beyond-icons.json"
    icon_dir.mkdir(parents=True, exist_ok=True)
    args.state.mkdir(parents=True, exist_ok=True)

    print("下载游戏数据…")
    materials = fetch_json(AGD_EXCEL_URL.format(name="BydMaterialExcelConfigData"))
    emojis = fetch_json(AGD_EXCEL_URL.format(name="BeyondEmojiExcelConfigData"))
    drawings = fetch_json(AGD_EXCEL_URL.format(name="BeyondCostumeDrawingExcelConfigData"))
    material_by_id = {x["id"]: x for x in materials if "id" in x}

    # 输出到别的目录时，仍以仓库里已发布的数据为底。
    published = load_published(json_path if json_path.exists() else ROOT / "public" / "genshin" / "beyond" / json_path.name)
    if len(material_by_id) < len(published) * MIN_ITEM_RATIO:
        sys.exit(f"游戏数据只有 {len(material_by_id)} 条，已发布 {len(published)} 条，疑似上游数据异常，已中止")

    rules = derive_icons(material_by_id, emojis, drawings)
    broken_rules = find_broken_rules(rules, published)
    icons = {k: v for rule, x in rules.items() if rule not in broken_rules for k, v in x.items()}
    items, unresolved, logs = resolve_items(published, material_by_id, icons)

    # 清单记录每张图标的来源与是否已压缩，避免重复下载、重复压缩。
    manifest: dict[str, dict] = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    needed = sorted({x["Icon"] for x in items if x["Icon"]})
    missing = [n for n in needed if not (icon_dir / f"{n}.png").exists()]
    print(f"物品 {len(items)} 个，图标 {len(needed)} 张，需下载 {len(missing)} 张")

    failed: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(DOWNLOAD_WORKERS) as pool:
        futures = {pool.submit(download_icon, n, icon_dir / f"{n}.png"): n for n in missing}
        for done, future in enumerate(concurrent.futures.as_completed(futures), 1):
            name = futures[future]
            try:
                source = future.result()
            except Exception as ex:
                # 单张图标出错只记失败，不影响其余图标与数据发布。
                print(f"  下载出错：{name} {ex!r}")
                source = None
            if source:
                manifest[name] = {"source": source, "optimized": False}
            else:
                failed.append(name)
            if done % 100 == 0:
                print(f"  已处理 {done}/{len(missing)}")

    pngquant = shutil.which("pngquant")
    pending = [n for n in needed if (icon_dir / f"{n}.png").exists() and not manifest.get(n, {}).get("optimized")]
    if pngquant:
        for name in pending:
            optimize_icon(icon_dir / f"{name}.png", pngquant)
            manifest.setdefault(name, {"source": "unknown"})["optimized"] = True
    elif pending:
        logs.append(f"未找到 pngquant，{len(pending)} 张图标保持无损")

    # 不再被引用的图标一并删除，保持发布目录干净。
    needed_set = set(needed)
    removed = 0
    for file in icon_dir.glob("*.png"):
        if file.stem not in needed_set:
            file.unlink()
            removed += 1
    manifest = {k: v for k, v in sorted(manifest.items()) if k in needed_set and (icon_dir / f"{k}.png").exists()}

    for item in items:
        name = item["Icon"]
        item["Icon"] = f"icons/{name}.png" if name and (icon_dir / f"{name}.png").exists() else ""
    # 图片没下载到的新物品同样不收录，下次运行会重试。
    items = [x for x in items if x["Icon"] or x["Id"] in published]

    write_text_atomic(json_path, dump_items(items))
    write_text_atomic(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")

    total_bytes = sum(f.stat().st_size for f in icon_dir.glob("*.png"))
    no_icon = sum(1 for x in items if not x["Icon"])
    summary = [
        "## genshin/beyond",
        "",
        *[f"- {line}" for line in logs],
        f"- 物品 {len(items)} 个（新增 {len(items) - len(published)} 个，无图标 {no_icon} 个），图标 {len(manifest)} 张，共 {total_bytes / 1048576:.1f} MiB",
        f"- 本次下载 {len(missing) - len(failed)} 张，删除 {removed} 张",
    ]
    if failed:
        summary += ["", f"### 所有来源都缺失的图标（{len(failed)}）", "", *[f"- `{n}`" for n in failed]]
    if unresolved:
        annotate("warning", f"{len(unresolved)} 个新物品推不出图标，未收录，需手动补充")
        summary += ["", f"### 推不出图标、未收录的新物品（{len(unresolved)}）", ""]
        for item_id in unresolved:
            uses = [x["useOp"] for x in material_by_id[item_id].get("itemUse") or [] if x.get("useOp")]
            summary.append(f"- `{item_id}` {' '.join(uses)}")
    if broken_rules:
        annotate("error", f"图标推导规则与已发布数据对不上，已停用：{'、'.join(broken_rules)}")
        summary += ["", f"### 已停用的图标推导规则：{'、'.join(broken_rules)}", "", "游戏数据的结构可能变了，需要修改脚本。"]
    text = "\n".join(summary) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    # 数据已正常写入，返回非零只是为了让这次运行显示为失败，提醒修改脚本。
    return 1 if broken_rules else 0


if __name__ == "__main__":
    sys.exit(main())
