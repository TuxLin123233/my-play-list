#!/usr/bin/env python3
"""Fetch cover art and genre metadata for the playlist CSV.

Sources:
  - QQ Music (smartbox search + single-song detail + album info) for genre,
    language and cover art.
  - NetEase Cloud Music as a fallback for songs QQ Music does not carry.

Usage:
    python3 fetch_metadata.py

Reads  data/playlist.csv
Writes data/metadata_cache.json and data/songs_raw.json
"""
import csv
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "playlist.csv"
CACHE_PATH = ROOT / "data" / "metadata_cache.json"
OUT_PATH = ROOT / "data" / "songs_raw.json"
WORKERS = 5

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
QQ_HEADERS = {"User-Agent": UA, "Referer": "https://y.qq.com/"}
NETEASE_HEADERS = {"User-Agent": UA, "Referer": "https://music.163.com/"}

NOISE_RE = re.compile(
    r"(feat\.?|ft\.?|featuring|explicit|remaster(ed)?|live|acoustic|"
    r"instrumental|remix|edit|version|demo|cover|翻唱|伴奏|现场|纯音乐)",
    re.I,
)
BRACKET_RE = re.compile(r"[\(（\[【][^\)）\]】]*[\)）\]】]")
ARTIST_SPLIT_RE = re.compile(r"\s*(?:[/、,，&＆+·]|\bfeat\.?\b|\bft\.?\b)\s*", re.I)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = s.replace("&", "and")
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]|（[^）]*）|【[^】]*】", " ", s)
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_title(s: str) -> str:
    s = norm(s)
    s = NOISE_RE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ratio = SequenceMatcher(None, a, b).ratio()
    if a in b or b in a:
        ratio = max(ratio, 0.86)
    return ratio


def split_artists(value: str):
    return [part for part in (p.strip() for p in ARTIST_SPLIT_RE.split(value or "")) if part]


def fmt_duration(seconds) -> str:
    try:
        total = int(round(float(seconds)))
    except (TypeError, ValueError):
        return ""
    if total <= 0:
        return ""
    return f"{total // 60}:{total % 60:02d}"


def http_json(url: str, headers: dict, tries: int = 4):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", "replace")
                if raw.startswith("callback("):
                    raw = raw[len("callback("):-1]
                return json.loads(raw)
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.5 * (attempt + 1))
    raise last  # type: ignore[misc]


# ---------- QQ Music ----------


def smartbox_items(key: str):
    url = "https://c.y.qq.com/splcloud/fcgi-bin/smartbox_new.fcg?" + urllib.parse.urlencode(
        {"key": key, "format": "json"}
    )
    try:
        data = http_json(url, QQ_HEADERS)
    except Exception:
        return []
    return (((data.get("data") or {}).get("song") or {}).get("itemlist")) or []


def qq_candidates(row):
    title = row["歌曲名"]
    artist = row["艺术家"]
    bare = BRACKET_RE.sub(" ", title).strip()
    queries = [f"{title} {artist}", title, bare, f"{bare} {artist}"]
    seen, out = set(), []
    for query in queries:
        if not query.strip():
            continue
        for item in smartbox_items(query):
            mid = item.get("mid")
            if not mid or mid in seen:
                continue
            seen.add(mid)
            out.append(item)
            if len(out) >= 6:
                return out
    return out


def rough_match(row, item) -> bool:
    title = clean_title(row["歌曲名"])
    cand_title = clean_title(item.get("name", ""))
    if title and cand_title and (
        title == cand_title or title in cand_title or cand_title in title or sim(title, cand_title) >= 0.6
    ):
        return True
    artist = norm(row["艺术家"])
    for name in split_artists(item.get("singer", "")):
        if sim(artist, norm(name)) >= 0.6:
            return True
    return False


def song_detail(mid: str):
    url = "https://c.y.qq.com/v8/fcg-bin/fcg_play_single_song.fcg?" + urllib.parse.urlencode(
        {"songmid": mid, "format": "json"}
    )
    try:
        data = http_json(url, QQ_HEADERS).get("data") or []
    except Exception:
        return None
    return data[0] if data else None


def artist_sim(row, song) -> float:
    """How well the candidate's singers match the CSV artist string."""
    artist = norm(row["艺术家"])
    if not artist:
        return 1.0
    singers = [norm(s.get("name", "")) for s in song.get("singer") or []]
    return max([sim(artist, singer) for singer in singers] + [0.0])


def score_song(row, song) -> float:
    t = clean_title(row["歌曲名"])
    ct = clean_title(song.get("songname", ""))
    a = norm(row["艺术家"])
    singers = [norm(s.get("name", "")) for s in song.get("singer") or []]
    al = norm(row.get("专辑名", ""))
    cal = norm(song.get("albumname", ""))

    title_score = sim(t, ct)
    artist_score = max([sim(a, s) for s in singers] + [0.0])
    album_score = sim(al, cal) if al else 0.0

    score = 0.62 * title_score + 0.28 * artist_score + 0.10 * album_score

    # Prefer exact-ish matches.
    if t and ct and t == ct:
        score += 0.08
    if a and any(a == s for s in singers):
        score += 0.06
    if al and cal and al == cal:
        score += 0.04

    # Penalise versions that the source title did not ask for.
    raw_title = unicodedata.normalize("NFKC", row["歌曲名"]).lower()
    cand_title = unicodedata.normalize("NFKC", song.get("songname", "")).lower()
    for word in ("live", "remix", "acoustic", "instrumental", "伴奏", "翻唱", "现场", "demo", "cover"):
        if word in cand_title and word not in raw_title:
            score -= 0.12
    return score


def album_info(albummid: str):
    if not albummid:
        return {}
    url = (
        "https://c.y.qq.com/v8/fcg-bin/fcg_v8_album_info_cp.fcg?"
        + urllib.parse.urlencode({"albummid": albummid, "format": "json"})
    )
    try:
        return http_json(url, QQ_HEADERS).get("data") or {}
    except Exception:
        return {}


def match_qq(row):
    best = None
    best_score = 0.0
    for item in qq_candidates(row):
        if not rough_match(row, item):
            continue
        detail = song_detail(item["mid"])
        if not detail:
            continue
        album = detail.get("album") or {}
        song = {
            "songmid": item["mid"],
            "songname": detail.get("name") or item.get("name", ""),
            "singer": [{"name": s.get("name", "")} for s in detail.get("singer") or []],
            "albumname": album.get("name", ""),
            "albummid": album.get("mid", ""),
            "interval": detail.get("interval") or 0,
        }
        score = score_song(row, song)
        # A same-title cover by another artist is not a match.
        if artist_sim(row, song) < 0.55:
            continue
        if score > best_score:
            best, best_score = song, score
    if best and best_score >= 0.58:
        return best, best_score
    return None, best_score


# ---------- NetEase Cloud Music fallback ----------


def netease_search(query: str, limit: int = 6):
    url = "https://music.163.com/api/search/get/web?" + urllib.parse.urlencode(
        {"s": query, "type": 1, "limit": limit, "offset": 0}
    )
    try:
        data = http_json(url, NETEASE_HEADERS)
    except Exception:
        return []
    return ((data.get("result") or {}).get("songs")) or []


def netease_detail(song_id: int):
    url = f"https://music.163.com/api/song/detail/?id={song_id}&ids=%5B{song_id}%5D"
    try:
        songs = http_json(url, NETEASE_HEADERS).get("songs") or []
    except Exception:
        return None
    return songs[0] if songs else None


def match_netease(row):
    title = row["歌曲名"]
    artist = row["艺术家"]
    bare = BRACKET_RE.sub(" ", title).strip()
    seen, best, best_score = set(), None, 0.0
    for query in (f"{title} {artist}", title, bare):
        if not query.strip():
            continue
        for item in netease_search(query):
            song_id = item.get("id")
            if not song_id or song_id in seen:
                continue
            seen.add(song_id)
            song = {
                "songname": item.get("name", ""),
                "singer": [{"name": a.get("name", "")} for a in item.get("artists") or []],
                "albumname": (item.get("album") or {}).get("name", ""),
                "id": song_id,
                "duration": item.get("duration") or 0,
            }
            score = score_song(row, song)
            if artist_sim(row, song) < 0.55:
                continue
            if score > best_score:
                best, best_score = song, score
    if best and best_score >= 0.62:
        return best, best_score
    return None, best_score


# ---------- per-row processing ----------


def process(row):
    key = f'{row["歌曲名"]}\u0001{row["艺术家"]}'

    song, score = match_qq(row)
    if song:
        info = album_info(song.get("albummid", ""))
        albummid = song.get("albummid", "")
        return key, {
            "matched": True,
            "source": "qq",
            "score": round(score, 3),
            "title": song.get("songname", ""),
            "artists": [s.get("name", "") for s in song.get("singer") or []],
            "album": song.get("albumname", ""),
            "albummid": albummid,
            "songmid": song.get("songmid", ""),
            "cover": f"https://y.gtimg.cn/music/photo_new/T002R300x300M000{albummid}.jpg" if albummid else "",
            "genre": info.get("genre", ""),
            "language": info.get("lan", ""),
            "genre_id": info.get("genre_id"),
            "album_date": info.get("aDate", ""),
            "company": (info.get("company_new") or {}).get("name", ""),
            "duration": fmt_duration(song.get("interval")),
        }

    ne_song, ne_score = match_netease(row)
    if ne_song:
        detail = netease_detail(ne_song["id"])
        album = (detail or {}).get("album") or {}
        cover = album.get("picUrl", "")
        if cover.startswith("http://"):
            cover = "https://" + cover[len("http://"):]
        return key, {
            "matched": True,
            "source": "netease",
            "score": round(ne_score, 3),
            "title": ne_song.get("songname", ""),
            "artists": [s.get("name", "") for s in ne_song.get("singer") or []],
            "album": ne_song.get("albumname", ""),
            "netease_id": ne_song["id"],
            "cover": cover,
            "genre": "",
            "language": "",
            "duration": fmt_duration(((detail or {}).get("duration") or ne_song.get("duration") or 0) / 1000),
        }

    return key, {
        "matched": False,
        "score": round(max(score, ne_score), 3),
    }


def main():
    (ROOT / "data").mkdir(parents=True, exist_ok=True)
    with open(CSV_PATH, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    cache = {}
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, encoding="utf-8") as f:
            cache = json.load(f)

    pending = []
    seen = set()
    for row in rows:
        key = f'{row["歌曲名"]}\u0001{row["艺术家"]}'
        if key in seen:
            continue
        seen.add(key)
        if key not in cache:
            pending.append(row)

    print(f"rows={len(rows)} unique={len(seen)} cached={len(cache)} pending={len(pending)}", flush=True)

    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(process, row): row for row in pending}
        for fut in as_completed(futures):
            row = futures[fut]
            key = f'{row["歌曲名"]}\u0001{row["艺术家"]}'
            try:
                k, result = fut.result()
                cache[k] = result
                if result.get("matched"):
                    print(f'  ok  {row["歌曲名"]} — {row["艺术家"]} [{result.get("source")}] {result.get("score")}', flush=True)
                else:
                    print(f'  --  {row["歌曲名"]} — {row["艺术家"]} unmatched', flush=True)
            except Exception as exc:  # noqa: BLE001
                print("ERR", row["歌曲名"], repr(exc)[:120], flush=True)
                cache[key] = {"matched": False, "error": repr(exc)[:200]}
            done += 1
            if done % 10 == 0 or done == len(pending):
                with open(CACHE_PATH, "w", encoding="utf-8") as f:
                    json.dump(cache, f, ensure_ascii=False, indent=1)

    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1)

    out = []
    for row in rows:
        key = f'{row["歌曲名"]}\u0001{row["艺术家"]}'
        meta = cache.get(key) or {}
        out.append(
            {
                "title": row["歌曲名"].strip(),
                "artist": row["艺术家"].strip(),
                "album": row["专辑名"].strip(),
                "meta": meta,
            }
        )
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    matched = sum(1 for v in cache.values() if v.get("matched"))
    print(f"matched {matched}/{len(cache)} -> {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
