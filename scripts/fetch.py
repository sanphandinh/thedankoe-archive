#!/usr/bin/env python3
"""Build and incrementally update the @thedankoe markdown archive.

The X MCP tools cannot be called from this script. An agent (or you) should
page through search_posts_all, save each JSON response (or the tool output
file) under raw/pages/ or the assets folder, then run:

    python scripts/fetch.py all

For later updates, search with since_id equal to the newest_id recorded in
raw/state.json (and in STATUS.md).

Subcommands: ingest, enrich, media, build, pending, all, articles

On the master (articles-only) branch, the primary command is:

    python scripts/fetch.py articles

which rebuilds articles/*.md, media/, README.md and STATUS.md from
raw/articles/x-api-posts.json plus fxtwitter caches. The older ingest/build
path is for the full-archive branch (all posts).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_PAGES = ROOT / "raw" / "pages"
RAW_ENRICH = ROOT / "raw" / "enrich"
RAW_STATE = ROOT / "raw" / "state.json"
POSTS_DIR = ROOT / "posts"
MEDIA_DIR = ROOT / "media"
LOG_MEDIA = ROOT / "raw" / "media_log.json"
AUTHOR_ID = "256523056"
USERNAME = "thedankoe"
SAIGON = timezone(timedelta(hours=7), name="Asia/Saigon")
YDLP = ROOT / ".venv" / "bin" / "yt-dlp"
DEFAULT_ASSETS = Path(
    "/cursor/stores/user/grok-bot/agents/47b0aba9-ff05-4ccf-a3af-de0727902df3/assets"
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ingest_raw import ingest  # noqa: E402


def load_corpus():
    posts = {}
    media = {}
    tweets = {}
    users = {}
    pages_meta = []
    if not RAW_PAGES.exists():
        return posts, media, tweets, users, pages_meta
    for fp in sorted(RAW_PAGES.glob("*.json")):
        try:
            payload = json.loads(fp.read_text())
        except Exception:
            continue
        obj = payload.get("response") or payload
        if not isinstance(obj, dict):
            continue
        inc = obj.get("includes") or {}
        for m in inc.get("media") or []:
            key = m.get("media_key") or m.get("url")
            if key:
                prev = media.get(key)
                if not prev or len(json.dumps(m)) > len(json.dumps(prev)):
                    media[key] = m
        for t in inc.get("tweets") or []:
            tid = t.get("id")
            if tid and (tid not in tweets or len(json.dumps(t)) > len(json.dumps(tweets[tid]))):
                tweets[tid] = t
        for u in inc.get("users") or []:
            uid = u.get("id")
            if uid:
                users[uid] = u
        data = obj.get("data") or []
        for p in data:
            pid = p.get("id")
            if not pid:
                continue
            if pid not in posts or len(json.dumps(p)) > len(json.dumps(posts[pid])):
                posts[pid] = p
        if data or obj.get("meta"):
            pages_meta.append({"file": fp.name, "meta": obj.get("meta") or {}, "n": len(data)})
    return posts, media, tweets, users, pages_meta


def parse_dt(s: str) -> datetime:
    s = s.replace("Z", "+00:00")
    return datetime.fromisoformat(s).astimezone(timezone.utc)


def saigon_iso(dt: datetime) -> str:
    return dt.astimezone(SAIGON).isoformat()


def classify(post: dict) -> str:
    refs = post.get("referenced_tweets") or []
    types = {r.get("type") for r in refs}
    if "retweeted" in types:
        return "retweet"
    if "quoted" in types and ("replied_to" in types or post.get("in_reply_to_user_id")):
        if str(post.get("in_reply_to_user_id") or "") == AUTHOR_ID:
            return "quote_self_reply"
        return "quote_reply"
    if "quoted" in types:
        return "quote"
    if "replied_to" in types or post.get("in_reply_to_user_id"):
        if str(post.get("in_reply_to_user_id") or "") == AUTHOR_ID:
            return "self_reply"
        return "reply"
    return "original"


def full_text(post: dict) -> str:
    note = post.get("note_tweet") or post.get("note_post") or {}
    if isinstance(note, dict) and note.get("text"):
        return note["text"]
    if post.get("enriched_text"):
        return post["enriched_text"]
    return post.get("text") or ""


def article_block(post: dict) -> tuple[str | None, str | None]:
    art = post.get("article")
    if isinstance(art, dict):
        return art.get("title") or post.get("article_title"), art.get("plain_text")
    return post.get("article_title"), None


def looks_truncated(post: dict) -> bool:
    if post.get("note_tweet") or post.get("note_post") or post.get("enriched_text"):
        return False
    title, body = article_block(post)
    if body:
        return False
    text = post.get("text") or ""
    if len(text) < 260:
        return False
    stripped = text.rstrip()
    if stripped.endswith((".", "!", "?", "…", '"', "”", ")", ":", "—", "–")):
        # still may be cut off, but less clearly
        if len(text) >= 272 and not stripped.endswith((".", "!", "?", "…")):
            return True
        return False
    return True


def expanded_urls(post: dict) -> list[dict]:
    ents = post.get("entities") or {}
    urls = []
    seen = set()
    for u in ents.get("urls") or []:
        exp = u.get("expanded_url") or u.get("unwound_url") or u.get("url")
        if not exp or exp in seen:
            continue
        seen.add(exp)
        urls.append(
            {
                "url": u.get("url"),
                "expanded": exp,
                "title": u.get("title"),
                "display": u.get("display_url"),
            }
        )
    art = post.get("article")
    if isinstance(art, dict):
        for u in (art.get("entities") or {}).get("urls") or []:
            exp = u.get("text") or u.get("expanded_url") or u.get("url")
            if exp and exp not in seen:
                seen.add(exp)
                urls.append({"url": None, "expanded": exp, "title": None, "display": None})
    return urls


def yaml_scalar(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    s = str(value)
    if s == "" or re.search(r'[:#\n{}"\'\[\]&*?|>-]', s) or s.lower() in {"null", "true", "false", "yes", "no"}:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    return s


def write_front_matter(fields: list[tuple[str, object]]) -> str:
    lines = ["---"]
    for k, v in fields:
        if isinstance(v, list):
            if not v:
                lines.append(f"{k}: []")
            elif all(isinstance(i, (str, int)) for i in v):
                inner = ", ".join(yaml_scalar(i) for i in v)
                lines.append(f"{k}: [{inner}]")
            else:
                lines.append(f"{k}:")
                for i in v:
                    lines.append(f"  - {yaml_scalar(i)}")
        elif isinstance(v, dict):
            lines.append(f"{k}:")
            for ik, iv in v.items():
                lines.append(f"  {ik}: {yaml_scalar(iv)}")
        else:
            lines.append(f"{k}: {yaml_scalar(v)}")
    lines.append("---")
    return "\n".join(lines)


def first_line(text: str, limit: int = 120) -> str:
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else "(no text)"
    line = re.sub(r"\s+", " ", line)
    if len(line) > limit:
        return line[: limit - 1] + "…"
    return line


def post_url(pid: str) -> str:
    return f"https://x.com/{USERNAME}/status/{pid}"


def media_items_for(post: dict, media: dict) -> list[dict]:
    keys = ((post.get("attachments") or {}).get("media_keys")) or []
    items = []
    for k in keys:
        if k in media:
            items.append(media[k])
    art = post.get("article")
    if isinstance(art, dict) and art.get("cover_media"):
        ck = art["cover_media"]
        if ck in media and ck not in keys:
            items.append(media[ck])
    return items


def orig_image_url(url: str) -> str:
    if "pbs.twimg.com" in url:
        if "name=" in url:
            return re.sub(r"name=[^&]+", "name=orig", url)
        sep = "&" if "?" in url else "?"
        return url + sep + "name=orig"
    return url


def best_video_variant(item: dict) -> str | None:
    variants = item.get("variants") or []
    mp4s = []
    for v in variants:
        url = v.get("url") or ""
        typ = (v.get("content_type") or v.get("contentType") or "")
        if "mp4" in typ or url.endswith(".mp4") or ".mp4" in url:
            br = v.get("bit_rate") or v.get("bitrate") or 0
            mp4s.append((br, url))
    if not mp4s:
        return None
    mp4s.sort()
    return mp4s[-1][1]


def download(url: str, dest: Path, timeout: int = 60) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; thedankoe-archive/1.0)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as f:
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                f.write(chunk)
        tmp.replace(dest)
        return dest.stat().st_size > 0
    except Exception:
        if tmp.exists():
            tmp.unlink()
        return False


def ext_for(item: dict, url: str) -> str:
    typ = item.get("type") or ""
    path = url.split("?", 1)[0]
    suffix = Path(path).suffix.lower()
    if typ == "photo":
        return suffix if suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif"} else ".jpg"
    if typ in {"video", "animated_gif"}:
        return suffix if suffix in {".mp4", ".gif"} else ".mp4"
    return suffix or ".bin"


def enrich_posts(posts: dict, limit: int | None = None, delay: float = 0.35) -> tuple[int, int]:
    RAW_ENRICH.mkdir(parents=True, exist_ok=True)
    targets = [p for p in posts.values() if looks_truncated(p)]
    if limit:
        targets = targets[:limit]
    ok = fail = 0
    for i, post in enumerate(targets, 1):
        pid = post["id"]
        cache = RAW_ENRICH / f"{pid}.json"
        text = None
        if cache.exists():
            try:
                cached = json.loads(cache.read_text())
                text = cached.get("text")
            except Exception:
                text = None
        if not text:
            url = f"https://api.vxtwitter.com/{USERNAME}/status/{pid}"
            req = urllib.request.Request(url, headers={"User-Agent": "thedankoe-archive/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8", "replace"))
                text = data.get("text") or data.get("full_text")
                cache.write_text(json.dumps({"source": "vxtwitter", "text": text, "raw_keys": list(data.keys())}, ensure_ascii=False, indent=2))
                time.sleep(delay)
            except Exception as e:
                fail += 1
                (RAW_ENRICH / f"{pid}.err").write_text(str(e))
                print(f"enrich fail {pid}: {e}", file=sys.stderr)
                continue
        if text and len(text) > len(post.get("text") or ""):
            post["enriched_text"] = text
            ok += 1
        else:
            fail += 1
        if i % 25 == 0:
            print(f"enrich {i}/{len(targets)} ok={ok} fail={fail}")
    return ok, fail


def download_media(posts: dict, media: dict) -> dict:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    log = {"images_ok": 0, "images_fail": 0, "videos_ok": 0, "videos_fail": 0, "failures": []}
    # map post -> local files recorded on posts via side file
    mapping_path = ROOT / "raw" / "media_map.json"
    mapping = json.loads(mapping_path.read_text()) if mapping_path.exists() else {}

    for post in posts.values():
        pid = post["id"]
        items = media_items_for(post, media)
        local = mapping.get(pid, [])
        existing_names = {x.get("path") for x in local}
        for n, item in enumerate(items, 1):
            typ = item.get("type") or "photo"
            if typ == "photo":
                url = item.get("url")
                if not url:
                    log["images_fail"] += 1
                    log["failures"].append({"id": pid, "n": n, "reason": "no photo url"})
                    continue
                url = orig_image_url(url)
                ext = ext_for(item, url)
                rel = f"{pid}_{n}{ext}"
                dest = MEDIA_DIR / rel
                if rel in existing_names and dest.exists() and dest.stat().st_size > 0:
                    continue
                if dest.exists() and dest.stat().st_size > 0:
                    local.append({"path": rel, "type": typ, "url": url, "alt": item.get("alt_text")})
                    log["images_ok"] += 1
                    continue
                if download(url, dest):
                    local.append({"path": rel, "type": typ, "url": url, "alt": item.get("alt_text")})
                    log["images_ok"] += 1
                else:
                    log["images_fail"] += 1
                    log["failures"].append({"id": pid, "n": n, "url": url, "reason": "download failed"})
            else:
                # video or gif
                vurl = best_video_variant(item)
                preview = item.get("preview_image_url")
                rel_vid = f"{pid}_{n}.mp4"
                dest = MEDIA_DIR / rel_vid
                got = dest.exists() and dest.stat().st_size > 0
                if not got and vurl:
                    got = download(vurl, dest, timeout=180)
                if not got:
                    # yt-dlp fallback
                    if YDLP.exists():
                        try:
                            subprocess.run(
                                [
                                    str(YDLP),
                                    "-f",
                                    "bv*+ba/b",
                                    "--merge-output-format",
                                    "mp4",
                                    "-o",
                                    str(dest),
                                    post_url(pid),
                                ],
                                check=True,
                                timeout=180,
                                capture_output=True,
                            )
                            got = dest.exists() and dest.stat().st_size > 0
                        except Exception as e:
                            log["failures"].append({"id": pid, "n": n, "reason": f"yt-dlp: {e}"})
                if got:
                    entry = {"path": rel_vid, "type": typ, "url": vurl, "alt": item.get("alt_text")}
                    if preview:
                        prel = f"{pid}_{n}_preview.jpg"
                        pdest = MEDIA_DIR / prel
                        if not pdest.exists():
                            download(orig_image_url(preview), pdest)
                        if pdest.exists():
                            entry["preview"] = prel
                    local.append(entry)
                    log["videos_ok"] += 1
                else:
                    # keep preview + link
                    entry = {"path": None, "type": typ, "url": vurl, "alt": item.get("alt_text"), "failed": True}
                    if preview:
                        prel = f"{pid}_{n}_preview.jpg"
                        pdest = MEDIA_DIR / prel
                        if (pdest.exists() and pdest.stat().st_size > 0) or download(orig_image_url(preview), pdest):
                            entry["preview"] = prel
                            entry["path"] = prel
                    local.append(entry)
                    log["videos_fail"] += 1
                    log["failures"].append({"id": pid, "n": n, "url": vurl, "reason": "video download failed"})
        mapping[pid] = local
    mapping_path.write_text(json.dumps(mapping, indent=2, ensure_ascii=False))
    LOG_MEDIA.write_text(json.dumps(log, indent=2, ensure_ascii=False))
    return log


def conversation_id_of(post: dict) -> str:
    return str(post.get("conversation_id") or post.get("id"))


def replied_to_id(post: dict) -> str | None:
    for r in post.get("referenced_tweets") or []:
        if r.get("type") == "replied_to":
            return r.get("id")
    return None


def group_threads(posts: dict) -> list[list[dict]]:
    """Group self-threads; leave replies-to-others as singletons."""
    # Union-find on author's posts in the same conversation or reply chain
    parent = {pid: pid for pid in posts}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_cid = defaultdict(list)
    for p in posts.values():
        typ = classify(p)
        if typ in {"reply", "quote_reply", "retweet"}:
            continue
        by_cid[conversation_id_of(p)].append(p["id"])

    for cid, ids in by_cid.items():
        # only group if more than one of his posts share cid, or reply chain exists
        for i in ids[1:]:
            union(ids[0], i)

    # also walk replied_to among his posts when conversation_id missing/inconsistent
    for p in posts.values():
        typ = classify(p)
        if typ not in {"self_reply", "quote_self_reply"}:
            continue
        rid = replied_to_id(p)
        if rid and rid in posts:
            union(p["id"], rid)

    buckets = defaultdict(list)
    used = set()
    for pid, p in posts.items():
        typ = classify(p)
        if typ in {"reply", "quote_reply"}:
            buckets[("single", pid)].append(p)
            used.add(pid)
            continue
        if typ == "retweet":
            buckets[("single", pid)].append(p)
            used.add(pid)
            continue
        buckets[("thread", find(pid))].append(p)
        used.add(pid)

    groups = []
    for key, items in buckets.items():
        items.sort(key=lambda x: (parse_dt(x["created_at"]), x["id"]))
        groups.append(items)
    groups.sort(key=lambda g: parse_dt(g[0]["created_at"]), reverse=True)
    return groups


def render_post_body(post: dict, media: dict, tweets: dict, mapping: dict, depth_prefix: str = "") -> str:
    parts = []
    text = full_text(post)
    title, article = article_block(post)
    if title:
        parts.append(f"{depth_prefix}**{title}**\n")
    if text.strip() and text.strip() not in {"", (post.get("entities") or {}).get("urls", [{}])[0].get("url", "NO")}:
        parts.append(text.rstrip() + "\n")
    if article and article.strip() and article.strip() != text.strip():
        parts.append("### Article\n")
        parts.append(article.rstrip() + "\n")
    urls = expanded_urls(post)
    if urls:
        parts.append("### Links\n")
        for u in urls:
            label = u.get("title") or u.get("display") or u["expanded"]
            parts.append(f"- [{label}]({u['expanded']})")
        parts.append("")
    # quoted
    for r in post.get("referenced_tweets") or []:
        if r.get("type") != "quoted":
            continue
        qid = r.get("id")
        q = tweets.get(qid) or {}
        qtext = full_text(q) if q else ""
        qauthor = q.get("author_id")
        parts.append("### Quoted post\n")
        if q:
            parts.append(f"- Author id: {qauthor}")
            parts.append(f"- URL: {post_url(qid)}")
            if q.get("created_at"):
                parts.append(f"- Date (UTC): {q['created_at']}")
            if qtext:
                parts.append("")
                parts.append(qtext.rstrip())
            parts.append("")
        else:
            parts.append(f"- {post_url(qid)}")
            parts.append("")
    # media embeds — relative path from posts/YYYY/file.md is ../../media/
    locals_ = mapping.get(post["id"], [])
    if locals_:
        parts.append("### Media\n")
        for i, m in enumerate(locals_, 1):
            typ = m.get("type")
            rel = m.get("path")
            alt = m.get("alt") or typ or "media"
            if rel and typ == "photo":
                parts.append(f"![{alt}](../../media/{rel})")
            elif rel and typ in {"video", "animated_gif"} and rel.endswith(".mp4"):
                if m.get("preview"):
                    parts.append(f"[![video preview](../../media/{m['preview']})](../../media/{rel})")
                parts.append(f"- Video: [../../media/{rel}](../../media/{rel})")
            elif m.get("preview"):
                parts.append(f"![preview](../../media/{m['preview']})")
                if m.get("failed"):
                    parts.append(f"- Video download failed. Source: {post_url(post['id'])}")
            elif m.get("failed"):
                parts.append(f"- Video download failed. Source: {post_url(post['id'])}")
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def build_markdown(posts: dict, media: dict, tweets: dict, users: dict) -> dict:
    mapping_path = ROOT / "raw" / "media_map.json"
    mapping = json.loads(mapping_path.read_text()) if mapping_path.exists() else {}
    groups = group_threads(posts)
    written = []
    # clean? keep old files only if same path; we'll rewrite all current, leave orphans
    for group in groups:
        root = group[0]
        typ_root = classify(root)
        is_thread = len(group) > 1
        dt = parse_dt(root["created_at"])
        year = f"{dt.year:04d}"
        fname = f"{dt.strftime('%Y-%m-%d')}_{root['id']}.md"
        path = POSTS_DIR / year / fname
        path.parent.mkdir(parents=True, exist_ok=True)
        metrics = root.get("public_metrics") or {}
        types = [classify(p) for p in group]
        fm = write_front_matter(
            [
                ("id", root["id"]),
                ("url", root.get("url") or post_url(root["id"])),
                ("created_at_utc", dt.strftime("%Y-%m-%dT%H:%M:%S") + "Z"),
                ("created_at_saigon", saigon_iso(dt)),
                ("type", "thread" if is_thread else typ_root),
                ("conversation_id", conversation_id_of(root)),
                ("lang", root.get("lang")),
                ("author", USERNAME),
                ("ids", [p["id"] for p in group]),
                (
                    "metrics",
                    {
                        "likes": metrics.get("like_count"),
                        "reposts": metrics.get("retweet_count"),
                        "replies": metrics.get("reply_count"),
                        "quotes": metrics.get("quote_count"),
                        "bookmarks": metrics.get("bookmark_count"),
                        "impressions": metrics.get("impression_count"),
                    },
                ),
            ]
        )
        body_parts = [fm, ""]
        if is_thread:
            title, _ = article_block(root)
            heading = title or first_line(full_text(root), 80)
            body_parts.append(f"# Thread: {heading}\n")
            body_parts.append(f"{len(group)} posts · starts {saigon_iso(dt)}\n")
            for i, p in enumerate(group, 1):
                pdt = parse_dt(p["created_at"])
                body_parts.append(f"## {i}. {pdt.strftime('%Y-%m-%d %H:%M')} UTC · [{p['id']}]({post_url(p['id'])})\n")
                body_parts.append(render_post_body(p, media, tweets, mapping))
                body_parts.append("")
        else:
            title, _ = article_block(root)
            heading = title or first_line(full_text(root), 80)
            body_parts.append(f"# {heading}\n")
            body_parts.append(render_post_body(root, media, tweets, mapping))
        path.write_text("\n".join(body_parts).rstrip() + "\n", encoding="utf-8")
        written.append(
            {
                "path": str(path.relative_to(ROOT)),
                "id": root["id"],
                "date": dt.strftime("%Y-%m-%d"),
                "datetime": dt,
                "title": first_line(full_text(root) or (title or ""), 100),
                "type": "thread" if is_thread else typ_root,
                "count": len(group),
                "likes": metrics.get("like_count") or 0,
            }
        )
    return {"files": written, "groups": len(groups), "posts": len(posts)}


def pending_windows(pages_meta, posts: dict) -> list[dict]:
    """Infer month windows that still need pagination.

    For each calendar month, use the page whose oldest post is earliest. If that
    page has fewer than 25 results (or already reached day 1), the month is done.
    """
    month_pages = {}
    for fp in RAW_PAGES.glob("ingested-*.json"):
        payload = json.loads(fp.read_text())
        obj = payload.get("response") or {}
        data = obj.get("data") or []
        meta = obj.get("meta") or {}
        if not data:
            continue
        newest, oldest = data[0]["created_at"], data[-1]["created_at"]
        if newest[:7] != oldest[:7]:
            continue
        ym = newest[:7]
        rec = {
            "window": ym,
            "oldest": oldest,
            "newest": newest,
            "result_count": meta.get("result_count") or len(data),
            "next_token": meta.get("next_token"),
        }
        y, m = int(ym[:4]), int(ym[5:7])
        rec["start_time"] = f"{y:04d}-{m:02d}-01T00:00:00Z"
        rec["end_time"] = (
            f"{y+1:04d}-01-01T00:00:00Z" if m == 12 else f"{y:04d}-{m+1:02d}-01T00:00:00Z"
        )
        prev = month_pages.get(ym)
        if not prev or oldest < prev["oldest"]:
            month_pages[ym] = rec
    pending = []
    for ym, rec in sorted(month_pages.items()):
        day = int(rec["oldest"][8:10])
        if rec["next_token"] and rec["result_count"] >= 25 and day > 1:
            pending.append(rec)
    return pending


def unfetched_months(posts: dict) -> list[str]:
    """Calendar months from account birth (2011-02) through 2026-11 with zero posts."""
    have = {p["created_at"][:7] for p in posts.values()}
    missing = []
    for year in range(2011, 2027):
        start_m = 2 if year == 2011 else 1
        end_m = 11 if year == 2026 else 12
        for m in range(start_m, end_m + 1):
            ym = f"{year}-{m:02d}"
            if ym not in have:
                missing.append(ym)
    return missing


def recount_media() -> dict:
    photos = videos = previews = other = 0
    media_dir = ROOT / "media"
    if media_dir.exists():
        for p in media_dir.iterdir():
            if not p.is_file():
                continue
            name = p.name.lower()
            if p.suffix.lower() == ".mp4":
                videos += 1
            elif "preview" in Path(p.stem).name.lower() or p.stem.endswith("_preview"):
                previews += 1
            elif p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
                photos += 1
            else:
                other += 1
    return {
        "photos": photos,
        "videos": videos,
        "previews": previews,
        "other": other,
        "files": photos + videos + previews + other,
    }


def write_readme_and_status(posts, written_info, media_log, pending, enrich_stats):
    files = written_info["files"]
    dts = [parse_dt(p["created_at"]) for p in posts.values()]
    newest = max(dts) if dts else None
    oldest = min(dts) if dts else None
    newest_id = max(posts, key=lambda i: parse_dt(posts[i]["created_at"])) if posts else None
    oldest_id = min(posts, key=lambda i: parse_dt(posts[i]["created_at"])) if posts else None
    types = defaultdict(int)
    for p in posts.values():
        types[classify(p)] += 1
    years = defaultdict(int)
    for p in posts.values():
        years[p["created_at"][:4]] += 1

    missing = unfetched_months(posts)
    pending_2325 = [p for p in pending if str(p.get("window", ""))[:4] in {"2023", "2024", "2025"}]
    missing_2325 = [m for m in missing if m[:4] in {"2023", "2024", "2025"}]
    complete_2325 = len(pending_2325) == 0 and len(missing_2325) == 0
    complete = len(pending) == 0 and len(missing) == 0
    media_counts = recount_media()

    lines = []
    lines.append("# @thedankoe archive")
    lines.append("")
    lines.append("Personal reference archive of posts by [Dan Koe](https://x.com/thedankoe) (`@thedankoe`, user id `256523056`).")
    lines.append("")
    lines.append("## Snapshot")
    lines.append("")
    lines.append(f"- Posts archived: **{len(posts)}**")
    lines.append(f"- Markdown files: **{len(files)}** (threads grouped into one file when practical)")
    if newest and oldest:
        lines.append(f"- Date range (UTC): **{oldest.strftime('%Y-%m-%d')} → {newest.strftime('%Y-%m-%d')}**")
        lines.append(f"- Date range (Asia/Saigon, UTC+7): **{saigon_iso(oldest)} → {saigon_iso(newest)}**")
    lines.append(f"- Newest id (`since_id` for updates): `{newest_id}`")
    lines.append(f"- Complete 2023–2025?: **{'yes' if complete_2325 else 'no — see STATUS.md'}**")
    lines.append(f"- Complete full history (2011–2026)?: **{'yes' if complete else 'no — 2011–2022 skipped by request; see STATUS.md'}**")
    lines.append("")
    lines.append("## What is included")
    lines.append("")
    lines.append("- Original posts, quote posts, and Dan's own thread self-replies")
    lines.append("- Replies to other people are also kept when they appeared in the fetch (tagged `type: reply`)")
    lines.append("- Plain retweets were **skipped** (`-is:retweet` in the search query)")
    lines.append("- Long posts use `note_tweet.text` when the API returned it; otherwise a vxtwitter fallback may have been used")
    lines.append("- X Articles include title and `plain_text`")
    lines.append("")
    lines.append("## Layout")
    lines.append("")
    lines.append("- `posts/YYYY/YYYY-MM-DD_<id>.md` — one post or one thread")
    lines.append("- `media/` — downloaded images (`?name=orig`) and videos")
    lines.append("- `raw/pages/` — raw API page JSON")
    lines.append("- `scripts/fetch.py` — rebuild / incremental update helper")
    lines.append("")
    lines.append("## Counts by type")
    lines.append("")
    for k in sorted(types):
        lines.append(f"- `{k}`: {types[k]}")
    lines.append("")
    lines.append("## Counts by year")
    lines.append("")
    for y in sorted(years):
        lines.append(f"- {y}: {years[y]}")
    lines.append("")
    if media_log:
        lines.append("## Media")
        lines.append("")
        lines.append(f"- Photos on disk: {media_counts['photos']}")
        lines.append(f"- Videos (mp4) on disk: {media_counts['videos']}")
        lines.append(f"- Video preview stills: {media_counts['previews']}")
        lines.append(f"- Last download pass: images {media_log.get('images_ok', 0)} ok / {media_log.get('images_fail', 0)} fail; videos {media_log.get('videos_ok', 0)} ok / {media_log.get('videos_fail', 0)} fail")
        lines.append("")
    lines.append("## Index")
    lines.append("")
    lines.append("| Date (UTC) | Type | Title / first line | File |")
    lines.append("|---|---|---|---|")
    for f in files:
        title = f["title"].replace("|", "\\|")
        lines.append(f"| {f['date']} | {f['type']} | {title} | [{f['path']}]({f['path']}) |")
    lines.append("")
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")

    st = []
    st.append("# Archive status")
    st.append("")
    st.append(f"- Generated: {datetime.now(SAIGON).isoformat()} (Asia/Saigon)")
    st.append(f"- Posts: {len(posts)}")
    st.append(f"- Markdown files: {len(files)}")
    if newest and oldest:
        st.append(f"- Range UTC: {oldest.isoformat()} → {newest.isoformat()}")
        st.append(f"- Newest id: `{newest_id}`")
        st.append(f"- Oldest id so far: `{oldest_id}`")
    st.append(f"- Complete 2023–2025 (requested scope): {'yes' if complete_2325 else 'NO'}")
    st.append(f"- Complete full history (2011–2026): {'yes' if complete else 'NO'}")
    st.append("")
    st.append("## Requested scope (2023–2025)")
    st.append("")
    st.append("- On 2026-11-29 the owner asked to finish **only 2023, 2024 and 2025** (every month, until no `next_token` remains). **2011–2022 was skipped** and is not a blocker for this pass.")
    for y in ("2023", "2024", "2025"):
        st.append(f"- {y}: {years.get(y, 0)} posts — **{'complete' if y not in {p.get('window','')[:4] for p in pending_2325} and not any(m.startswith(y) for m in missing_2325) else 'incomplete'}**")
    if complete_2325:
        st.append("- All 36 months in 2023–2025 are fully paged: every month has posts, no window still has a full page (`result_count` >= 25) with a usable `next_token`, and leftover tokens on the last short pages were followed until the API returned `result_count` 0 (the API sometimes still attaches a `next_token` on a finished page).")
    else:
        st.append(f"- Remaining 2023–2025 windows: {len(pending_2325)}; months still empty: {', '.join(missing_2325) or 'none'}.")
    st.append("")
    st.append("## Choices")
    st.append("")
    st.append("- Plain retweets: skipped via query `from:thedankoe -is:retweet`.")
    st.append("- Replies to other people: included when fetched (not dropped after download).")
    st.append("- Self-replies / threads: grouped into one markdown file when they share a conversation or reply chain.")
    st.append("- Long-post full text: `note_tweet.text` from the X API; if missing and the 280-character body looks cut off, `scripts/fetch.py enrich` tries vxtwitter.")
    st.append("")
    st.append("## Resume tomorrow / incremental update")
    st.append("")
    st.append("1. New posts only: call `search_posts_all` with")
    st.append("")
    st.append("```")
    st.append("query: from:thedankoe -is:retweet")
    st.append(f"since_id: {newest_id}")
    st.append("sort_order: recency")
    st.append("max_results: 25")
    st.append("```")
    st.append("")
    st.append("   plus the usual post/media/user fields and expansions (see the script docstring and prior calls).")
    st.append("   At most one of `start_time` / `since_id` may be set.")
    st.append("2. Historical backfill: continue the pending month windows below with the same `start_time`/`end_time` and `next_token`.")
    st.append("   Do **not** reuse `pagination_token`; use `next_token`.")
    st.append("3. Save each tool JSON into `raw/pages/` (or leave it in the agent assets folder) and run:")
    st.append("")
    st.append("```")
    st.append("python scripts/fetch.py all")
    st.append("```")
    st.append("")
    st.append("Rate limits: 30 reads/min, 1000/day, max 25 results per `search_posts_all` call.")
    st.append("")
    if pending:
        st.append(f"## Pending pagination ({len(pending)} windows)")
        st.append("")
        for p in pending:
            st.append(f"- `{p['window']}` oldest `{p['oldest']}`")
            st.append(f"  - start_time: `{p['start_time']}`")
            st.append(f"  - end_time: `{p['end_time']}`")
            st.append(f"  - next_token: `{p['next_token']}`")
        st.append("")
    else:
        st.append("## Pending pagination")
        st.append("")
        st.append("No in-month `next_token` with a full page remaining.")
        st.append("")
    missing = unfetched_months(posts)
    st.append(f"## Months with zero posts fetched yet ({len(missing)})")
    st.append("")
    if missing:
        st.append(", ".join(f"`{m}`" for m in missing))
        st.append("")
        skipped = [m for m in missing if m[:4] <= "2022"]
        later = [m for m in missing if m[:4] > "2022"]
        if skipped:
            st.append(f"Of these, {len(skipped)} months are in 2011–2022 and were **intentionally skipped** on this pass. Resume those only if asked.")
            st.append("")
        if later:
            st.append("Remaining after 2022: " + ", ".join(f"`{m}`" for m in later))
            st.append("")
        st.append("Start each with `query: from:thedankoe -is:retweet`, `start_time` = first of month 00:00:00Z, `end_time` = first of next month, `sort_order: recency`, `max_results: 25`.")
        st.append("")
    else:
        st.append("None.")
        st.append("")
    if enrich_stats:
        st.append("## Enrichment")
        st.append("")
        st.append(f"- Long posts filled via vxtwitter: {enrich_stats[0]} (failed {enrich_stats[1]})")
        st.append("")
    if media_log:
        st.append("## Media log")
        st.append("")
        st.append(f"- Photos on disk: {media_counts['photos']}")
        st.append(f"- Videos (unique mp4) on disk: {media_counts['videos']}")
        st.append(f"- Video preview stills on disk: {media_counts['previews']}")
        st.append(f"- Last download pass images ok/fail: {media_log.get('images_ok')} / {media_log.get('images_fail')}")
        st.append(f"- Last download pass videos ok/fail: {media_log.get('videos_ok')} / {media_log.get('videos_fail')}")
        st.append("- Details: `raw/media_log.json`")
        st.append("")
    (ROOT / "STATUS.md").write_text("\n".join(st), encoding="utf-8")

    state = {
        "user_id": AUTHOR_ID,
        "username": USERNAME,
        "newest_id": newest_id,
        "oldest_id": oldest_id,
        "post_count": len(posts),
        "file_count": len(files),
        "pending": pending,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    RAW_STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False))
    return state


def cmd_ingest(args):
    saved = ingest(Path(args.assets), RAW_PAGES, None if args.all_assets else args.since_mtime)
    print(f"ingested pages saved: {len(saved)}")


def cmd_pending(args):
    posts, media, tweets, users, pages_meta = load_corpus()
    pending = pending_windows(pages_meta, posts)
    print(json.dumps(pending, indent=2))
    print(f"{len(pending)} pending windows, {len(posts)} posts loaded")


def cmd_enrich(args):
    posts, *_ = load_corpus()
    ok, fail = enrich_posts(posts, limit=args.limit)
    print(f"enrich ok={ok} fail={fail}")


def cmd_media(args):
    posts, media, tweets, users, pages_meta = load_corpus()
    log = download_media(posts, media)
    print(json.dumps({k: log[k] for k in log if k != "failures"}, indent=2))
    print(f"failures: {len(log.get('failures') or [])}")


def cmd_build(args):
    posts, media, tweets, users, pages_meta = load_corpus()
    # re-apply enrich cache
    if RAW_ENRICH.exists():
        for fp in RAW_ENRICH.glob("*.json"):
            pid = fp.stem
            if pid in posts:
                try:
                    text = json.loads(fp.read_text()).get("text")
                    if text and len(text) > len(posts[pid].get("text") or ""):
                        posts[pid]["enriched_text"] = text
                except Exception:
                    pass
    info = build_markdown(posts, media, tweets, users)
    pending = pending_windows(pages_meta, posts)
    media_log = json.loads(LOG_MEDIA.read_text()) if LOG_MEDIA.exists() else {}
    write_readme_and_status(posts, info, media_log, pending, None)
    print(f"wrote {len(info['files'])} files from {info['posts']} posts")


def cmd_all(args):
    if Path(args.assets).exists():
        saved = ingest(Path(args.assets), RAW_PAGES, None if args.all_assets else args.since_mtime)
        print(f"ingest pages={len(saved)}")
    posts, media, tweets, users, pages_meta = load_corpus()
    print(f"loaded posts={len(posts)} media_keys={len(media)}")
    ok = fail = 0
    if not args.skip_enrich:
        ok, fail = enrich_posts(posts, limit=args.limit)
        print(f"enrich ok={ok} fail={fail}")
    else:
        if RAW_ENRICH.exists():
            for fp in RAW_ENRICH.glob("*.json"):
                pid = fp.stem
                if pid in posts:
                    try:
                        text = json.loads(fp.read_text()).get("text")
                        if text and len(text) > len(posts[pid].get("text") or ""):
                            posts[pid]["enriched_text"] = text
                    except Exception:
                        pass
    media_log = {}
    if not args.skip_media:
        media_log = download_media(posts, media)
        print("media", {k: media_log[k] for k in media_log if k != "failures"})
    else:
        media_log = json.loads(LOG_MEDIA.read_text()) if LOG_MEDIA.exists() else {}
    info = build_markdown(posts, media, tweets, users)
    pending = pending_windows(pages_meta, posts)
    write_readme_and_status(posts, info, media_log, pending, (ok, fail))
    print(f"wrote {len(info['files'])} markdown files from {info['posts']} posts; pending windows={len(pending)}")


def cmd_articles(args):
    """Articles-only rebuild used on the master branch."""
    # Import sibling module from the same scripts/ directory.
    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import build_articles
    default = build_articles.RAW / "x-api-posts.json"
    path = Path(args.api_json) if args.api_json else default
    stats = build_articles.build(
        path,
        skip_fx=getattr(args, "skip_enrich", False),
        skip_media=getattr(args, "skip_media", False),
    )
    print(json.dumps({k: stats[k] for k in ("articles", "full_body", "incomplete", "media_ok", "media_fail")}, indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    def add_common(p):
        p.add_argument("--assets", default=str(DEFAULT_ASSETS))
        p.add_argument("--all-assets", action="store_true")
        p.add_argument("--since", default="2026-11-29 15:03:00")
        p.add_argument("--skip-enrich", action="store_true")
        p.add_argument("--skip-media", action="store_true")
        p.add_argument("--limit", type=int, default=None)
    for name, fn in [("ingest", cmd_ingest), ("enrich", cmd_enrich), ("media", cmd_media), ("build", cmd_build), ("pending", cmd_pending), ("all", cmd_all)]:
        p = sub.add_parser(name)
        add_common(p)
        p.set_defaults(func=fn)
    pa = sub.add_parser("articles", help="Rebuild the articles-only archive (master branch)")
    add_common(pa)
    pa.add_argument("--api-json", default=None, help="X API JSON payload with article fields")
    pa.set_defaults(func=cmd_articles)
    args = ap.parse_args()
    if getattr(args, "since", None):
        args.since_mtime = time.mktime(time.strptime(args.since, "%Y-%m-%d %H:%M:%S"))
    else:
        args.since_mtime = None
    args.func(args)


if __name__ == "__main__":
    main()
