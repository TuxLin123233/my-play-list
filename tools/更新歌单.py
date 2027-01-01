#!/usr/bin/env python3
"""更新歌单.py — 一步到位地更新并发布歌单网站。

用法：
    python3 tools/更新歌单.py                          # 用 data/playlist.csv 更新
    python3 tools/更新歌单.py ~/Downloads/新歌单.csv   # 换用新 CSV（会同步到 data/playlist.csv）
    python3 tools/更新歌单.py --no-push                # 本地更新并提交，但不推送
    python3 tools/更新歌单.py --no-commit              # 只更新文件，不动 git
    python3 tools/更新歌单.py --no-covers              # 跳过缺失封面的下载
    python3 tools/更新歌单.py -m "更新歌单"            # 自定义提交说明

流程：
    1. 校验 CSV（列名：歌曲名,艺术家,专辑名）
    2. tools/fetch_metadata.py                     抓取风格 / 语言 / 平台信息
    3. tools/build_site_data.py --download-covers  合并数据、下载缺失封面
    4. 清理未引用的旧封面，同步 index.html 与 README.md 里的数字、日期和缓存版本号
    5. git add / commit / push
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
DATA_DIR = ROOT / "data"
CSV_PATH = DATA_DIR / "playlist.csv"
SONGS_JSON = DATA_DIR / "songs.json"
DATA_JS = ROOT / "js" / "data.js"
COVERS_DIR = ROOT / "covers"
INDEX_HTML = ROOT / "index.html"
README_MD = ROOT / "README.md"
CSV_COLUMNS = ("歌曲名", "艺术家", "专辑名")


def digest(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest() if path.exists() else ""


def resolve_csv(arg: str | None) -> Path:
    """决定本次要用的 CSV，并保证它落在 data/playlist.csv。"""
    if arg:
        src = Path(arg).expanduser().resolve()
        if not src.is_file():
            sys.exit(f"找不到 CSV：{src}")
        if src != CSV_PATH.resolve():
            CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, CSV_PATH)
            print(f"  已把 {src.name} 复制到 data/playlist.csv")
        return CSV_PATH

    if CSV_PATH.exists():
        return CSV_PATH

    downloads = Path.home() / "Downloads"
    candidates = sorted(downloads.glob("lx_list_*.csv")) if downloads.is_dir() else []
    if candidates:
        shutil.copyfile(candidates[-1], CSV_PATH)
        print(f"  data/playlist.csv 不存在，使用 {candidates[-1].name}")
        return CSV_PATH
    sys.exit("找不到 data/playlist.csv，请把歌单 CSV 路径作为参数传进来。")


def validate_csv(path: Path) -> int:
    with path.open(encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fields = set(reader.fieldnames or [])
        missing = [c for c in CSV_COLUMNS if c not in fields]
        if missing:
            sys.exit(f"CSV 缺少列：{', '.join(missing)}（需要：歌曲名,艺术家,专辑名）")
        rows = [r for r in reader if (r.get("歌曲名") or "").strip()]
    if not rows:
        sys.exit(f"{path.name} 里没有歌曲。")
    return len(rows)


def run_step(title: str, script: str, extra: tuple = ()) -> None:
    print(f"\n▸ {title}")
    cmd = [sys.executable, str(TOOLS / script), *extra]
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        sys.exit(f"✗ {script} 失败（退出码 {result.returncode}），请先处理上面的报错。")


def prune_covers(data: dict) -> int:
    used = set()
    for song in data["songs"]:
        cover = song.get("cover") or ""
        if cover.startswith("covers/"):
            used.add(Path(cover).name)
    removed = 0
    if COVERS_DIR.is_dir():
        files = sorted(COVERS_DIR.glob("*.webp"))
        if files and not used:
            print("  ! 没有歌曲引用本地封面，跳过清理以免误删。")
            return 0
        for file in files:
            if file.name not in used:
                file.unlink()
                removed += 1
    return removed


def _set_span(text: str, sid: str, value: int) -> str:
    return re.sub(
        rf'(id="{sid}">)\d+(<)',
        lambda m: f"{m.group(1)}{value}{m.group(2)}",
        text,
    )


def sync_index(data: dict, raw_rows: int, force_version: bool) -> bool:
    """把统计数字、日期与资源版本号同步进 index.html。"""
    if not INDEX_HTML.exists():
        return False
    original = INDEX_HTML.read_text(encoding="utf-8")
    text = original

    stats = data["stats"]
    updated = str(data["updated"]).replace("-", ".")

    for key in ("songs", "artists", "albums", "genres"):
        value = stats[key]
        text = re.sub(
            rf'(data-count=")\d+(" data-stat="{key}">)\d+(<)',
            lambda m, v=value: f"{m.group(1)}{v}{m.group(2)}{v}{m.group(3)}",
            text,
        )

    for sid, value in {
        "brand-count": stats["songs"],
        "hero-count": stats["songs"],
        "about-total": stats["songs"],
        "about-tracks": stats["songs"],
        "about-genres": stats["genres"],
        "footer-total": stats["songs"],
        "footer-genres": stats["genres"],
    }.items():
        text = _set_span(text, sid, value)

    text = re.sub(r"从 \d+ 条收藏里挑出", f"从 {raw_rows} 条收藏里挑出", text)
    text = re.sub(
        r'(id="updated">)[^<]+(<)',
        lambda m: f"{m.group(1)}{updated}{m.group(2)}",
        text,
    )
    text = re.sub(
        r"(LinSifan 喜欢的音乐 · )\d+( 首歌的私人唱片档案)",
        lambda m: f"{m.group(1)}{stats['songs']}{m.group(2)}",
        text,
    )
    text = re.sub(
        r'(content=")\d+( 首循环播放的私藏)',
        lambda m: f"{m.group(1)}{stats['songs']}{m.group(2)}",
        text,
    )
    text = re.sub(
        r"(LinSifan 喜欢的音乐 · )\d+( 首私人唱片档案)",
        lambda m: f"{m.group(1)}{stats['songs']}{m.group(2)}",
        text,
    )

    if text != original or force_version:
        version = datetime.now().strftime("%Y%m%d-%H%M")
        text = re.sub(
            r"((?:css/style\.css|js/data\.js|js/app\.js)\?v=)[^\"]+",
            lambda m: m.group(1) + version,
            text,
        )

    if text != original:
        INDEX_HTML.write_text(text, encoding="utf-8")
        return True
    return False


def sync_readme(data: dict, raw_rows: int) -> bool:
    """把徽章、正文里的数字与风格分布表同步进 README。"""
    if not README_MD.exists():
        return False
    original = README_MD.read_text(encoding="utf-8")
    text = original

    stats = data["stats"]
    genres = data.get("genres") or []

    text = re.sub(
        r"(badge/songs-)\d+(-)",
        lambda m: f"{m.group(1)}{stats['songs']}{m.group(2)}",
        text,
    )
    text = re.sub(
        r"(?m)^> \d+ 首循环播放的私藏",
        f"> {stats['songs']} 首循环播放的私藏",
        text,
    )
    text = re.sub(
        r"(私人唱片档案 · )\d+( 首 · )\d+( 个栏目)",
        lambda m: f"{m.group(1)}{stats['songs']}{m.group(2)}{stats['genres']}{m.group(3)}",
        text,
    )
    text = re.sub(
        r"原始歌单 \d+ 条收藏，按「歌名 \+ 艺术家」去重后得到 \d+ 首歌",
        f"原始歌单 {raw_rows} 条收藏，按「歌名 + 艺术家」去重后得到 {stats['songs']} 首歌",
        text,
    )
    text = re.sub(
        r"(?m)^- \d+ 首歌，\d+ 种风格栏目",
        f"- {stats['songs']} 首歌，{stats['genres']} 种风格栏目",
        text,
    )
    text = re.sub(
        r"(# )\d+( 张本地封面)",
        lambda m: f"{m.group(1)}{stats['songs']}{m.group(2)}",
        text,
    )

    if genres:
        table = "| 风格 | 数量 |\n| --- | ---: |\n" + "\n".join(
            f"| {g['name']} | {g['count']} |" for g in genres
        )
        text = re.sub(
            r"(## 风格分布\n\n)(?:\|[^\n]*\n)+",
            lambda m: m.group(1) + table + "\n",
            text,
        )

    if text != original:
        README_MD.write_text(text, encoding="utf-8")
        return True
    return False


def git_publish(message: str, push: bool) -> None:
    inside = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if inside.returncode != 0:
        print("\n（这个目录不是 git 仓库，跳过提交）")
        return

    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    if not status:
        print("\n没有文件变化，无需提交。")
        return

    print("\n▸ 提交更改")
    subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=ROOT, check=True)

    if push:
        print("\n▸ 推送到远端")
        result = subprocess.run(["git", "push"], cwd=ROOT)
        if result.returncode != 0:
            sys.exit("✗ 推送失败，请检查网络，或先 git pull 再重试。")
    else:
        print("\n已本地提交，未推送（去掉 --no-push 就会自动推送）。")


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except AttributeError:  # pragma: no cover
        pass

    parser = argparse.ArgumentParser(
        description="一步到位地更新歌单网站：抓元数据 → 构建数据与封面 → 同步页面 → 提交并推送。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("csv", nargs="?", help="新歌单 CSV 路径（不传则用 data/playlist.csv）")
    parser.add_argument("--no-covers", action="store_true", help="跳过缺失封面的下载")
    parser.add_argument("--no-commit", action="store_true", help="只更新文件，不提交也不推送")
    parser.add_argument("--no-push", action="store_true", help="提交到本地但不推送")
    parser.add_argument("-m", "--message", help="git commit 说明（默认：更新歌单（N 首））")
    args = parser.parse_args()

    print("▸ 准备歌单")
    csv_path = resolve_csv(args.csv)
    raw_rows = validate_csv(csv_path)
    print(f"  CSV：{csv_path.relative_to(ROOT)}（{raw_rows} 条记录）")

    before_data = digest(DATA_JS)

    run_step("抓取风格 / 语言 / 平台信息", "fetch_metadata.py")
    build_args = () if args.no_covers else ("--download-covers",)
    run_step("合并数据并下载缺失封面", "build_site_data.py", build_args)

    with SONGS_JSON.open(encoding="utf-8") as fh:
        data = json.load(fh)

    removed = prune_covers(data)
    data_changed = digest(DATA_JS) != before_data
    index_changed = sync_index(data, raw_rows, force_version=data_changed)
    readme_changed = sync_readme(data, raw_rows)

    stats = data["stats"]
    songs = data["songs"]
    no_local = sum(1 for s in songs if not (s.get("cover") or "").startswith("covers/"))

    print("\n────────────────────────────────────────")
    print("歌单已更新")
    print(
        f"  曲目 {stats['songs']} · 艺术家 {stats['artists']} · "
        f"专辑 {stats['albums']} · 风格 {stats['genres']}"
    )
    print(f"  原始歌单 {raw_rows} 条，去重后 {stats['songs']} 首")
    print(f"  本地封面 {stats['songs'] - no_local} 张，缺失 {no_local} 张，清理旧封面 {removed} 张")
    print(f"  index.html {'已同步' if index_changed else '无变化'}，README.md {'已同步' if readme_changed else '无变化'}")
    print("────────────────────────────────────────")

    if args.no_commit:
        print("\n按要求未改动 git（去掉 --no-commit 会自动提交并推送）。")
        return

    message = args.message or f"更新歌单（{stats['songs']} 首）"
    git_publish(message, push=not args.no_push)


if __name__ == "__main__":
    main()
