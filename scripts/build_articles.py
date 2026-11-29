#!/usr/bin/env python3
"""Build an X Articles-only archive for @thedankoe.

Sources, in order:
  1. X API payloads (post.fields=article) already saved under raw/articles/
  2. fxtwitter/vxtwitter structured blocks (headings, lists, images, links)
  3. X API article.plain_text as a fallback (no heading structure)

Never invents article body. Marks a file incomplete if no full body is available.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw" / "articles"
MEDIA = ROOT / "media"
ARTICLES = ROOT / "articles"
SAIGON = ZoneInfo("Asia/Saigon")
USERNAME = "thedankoe"
UA = "thedankoe-archive/1.0 (personal reference; +https://github.com/sanphandinh/thedankoe-archive)"

HEADER_MAP = {
    "header-one": "#",
    "header-two": "##",
    "header-three": "###",
    "header-four": "####",
    "header-five": "#####",
    "header-six": "######",
}


def yaml_str(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def slugify(title: str, max_len: int = 70) -> str:
    s = unicodedata.normalize("NFKD", title or "")
    s = s.encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = s.replace("'", "").replace("’", "").replace("`", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if not s:
        s = "article"
    if len(s) > max_len:
        s = s[:max_len].rstrip("-")
    return s


def parse_dt(s: str) -> datetime:
    if not s:
        return datetime.now(timezone.utc)
    s = s.replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def saigon_iso(dt: datetime) -> str:
    return dt.astimezone(SAIGON).isoformat(timespec="seconds")


def load_json_loose(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    i = text.find("{")
    if i < 0:
        raise ValueError(f"no JSON object in {path}")
    obj, _ = json.JSONDecoder().raw_decode(text[i:])
    return obj


def http_json(url: str, timeout: int = 30) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"  http_json fail {url}: {exc}", file=sys.stderr)
        return None


def download_file(url: str, dest: Path, timeout: int = 60) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        tmp.replace(dest)
        return dest.stat().st_size > 0
    except Exception as exc:
        print(f"  download fail {url}: {exc}", file=sys.stderr)
        if tmp.exists():
            tmp.unlink()
        return False


def orig_image_url(url: str) -> str:
    if "pbs.twimg.com" in url:
        if "name=" in url:
            return re.sub(r"name=[^&]+", "name=orig", url)
        sep = "&" if "?" in url else "?"
        return url + f"{sep}name=orig"
    return url


def ext_from_url(url: str, default: str = ".jpg") -> str:
    path = url.split("?")[0]
    m = re.search(r"\.(jpg|jpeg|png|gif|webp)$", path, re.I)
    return ("." + m.group(1).lower()) if m else default


# --- Draft.js / fxtwitter article -> markdown ---------------------------------

def _entity_map(content: dict) -> dict[str, dict]:
    em = content.get("entityMap") or []
    out: dict[str, dict] = {}
    if isinstance(em, dict):
        items = em.items()
    else:
        items = []
        for e in em:
            if not isinstance(e, dict):
                continue
            if "value" in e:
                items.append((str(e.get("key")), e.get("value") or {}))
            else:
                items.append((str(e.get("key", len(items))), e))
    for k, v in items:
        out[str(k)] = v or {}
    return out


def _apply_inline(text: str, block: dict, emap: dict[str, dict]) -> str:
    """Apply Draft.js inline styles and links without inventing text.

    Overlapping bold/italic on the same characters become nested/combined
    markdown. Ranges are resolved at the character level so later replacements
    cannot shift earlier offsets.
    """
    n = len(text)
    if n == 0:
        return ""
    bold = [False] * n
    italic = [False] * n
    strike = [False] * n
    code = [False] * n
    link = [None] * n
    for r in block.get("inlineStyleRanges") or []:
        style = (r.get("style") or "").upper()
        start = max(0, int(r.get("offset") or 0))
        end = min(n, start + int(r.get("length") or 0))
        if start >= end:
            continue
        for i in range(start, end):
            if style == "BOLD":
                bold[i] = True
            elif style == "ITALIC":
                italic[i] = True
            elif style == "STRIKETHROUGH":
                strike[i] = True
            elif style == "CODE":
                code[i] = True
    for r in block.get("entityRanges") or []:
        start = max(0, int(r.get("offset") or 0))
        end = min(n, start + int(r.get("length") or 0))
        ent = emap.get(str(r.get("key"))) or {}
        typ = (ent.get("type") or "").upper()
        data = ent.get("data") or {}
        if typ == "LINK":
            url = data.get("url") or data.get("href") or ""
            if url:
                for i in range(start, end):
                    link[i] = url

    def markers(i: int) -> tuple:
        return (link[i], code[i], strike[i], bold[i], italic[i]) if 0 <= i < n else (None, False, False, False, False)

    def open_md(prev, cur) -> str:
        out = ""
        if cur[0] and cur[0] != prev[0]:
            out += "["
        if cur[1] and not prev[1]:
            out += "`"
        if cur[2] and not prev[2]:
            out += "~~"
        if cur[3] and not prev[3]:
            out += "**"
        if cur[4] and not prev[4]:
            out += "*"
        return out

    def close_md(prev, cur) -> str:
        # close in reverse order of opening
        out = ""
        if prev[4] and not cur[4]:
            out += "*"
        if prev[3] and not cur[3]:
            out += "**"
        if prev[2] and not cur[2]:
            out += "~~"
        if prev[1] and not cur[1]:
            out += "`"
        if prev[0] and prev[0] != cur[0]:
            out += f"]({prev[0]})"
        return out

    parts: list[str] = []
    prev = (None, False, False, False, False)
    for i, ch in enumerate(text):
        cur = markers(i)
        if cur != prev:
            parts.append(close_md(prev, cur))
            parts.append(open_md(prev, cur))
        parts.append(ch)
        prev = cur
    parts.append(close_md(prev, (None, False, False, False, False)))
    return "".join(parts)



def blocks_to_markdown(
    content: dict,
    media_by_id: dict[str, Path],
    rel_prefix: str = "../media/",
) -> str:
    blocks = content.get("blocks") or []
    emap = _entity_map(content)
    lines: list[str] = []
    i = 0
    n = len(blocks)

    def media_md(ent: dict) -> str:
        data = ent.get("data") or {}
        items = data.get("mediaItems") or []
        caption = (data.get("caption") or "").strip()
        chunks = []
        for item in items:
            mid = str(item.get("mediaId") or item.get("media_id") or "")
            path = media_by_id.get(mid)
            if path:
                alt = caption.replace('"', "'") if caption else "article image"
                chunks.append(f'![{alt}]({rel_prefix}{path.name})')
            else:
                chunks.append(f"<!-- image media_id={mid} not downloaded -->")
        if caption:
            chunks.append(f"*{caption}*")
        return "\n\n".join(chunks)

    while i < n:
        b = blocks[i]
        typ = b.get("type") or "unstyled"
        text = b.get("text") or ""
        styled = _apply_inline(text, b, emap)

        if typ in HEADER_MAP:
            lines.append(f"{HEADER_MAP[typ]} {styled}".rstrip())
            lines.append("")
            i += 1
            continue

        if typ == "blockquote":
            run = [styled]
            i += 1
            while i < n and blocks[i].get("type") == "blockquote":
                run.append(_apply_inline(blocks[i].get("text") or "", blocks[i], emap))
                i += 1
            for para in run:
                if para.strip() == "":
                    lines.append(">")
                else:
                    for row in para.split("\n"):
                        lines.append(f"> {row}" if row else ">")
            lines.append("")
            continue

        if typ in {"unordered-list-item", "ordered-list-item"}:
            kind = typ
            run = []
            while i < n and blocks[i].get("type") == kind:
                run.append(_apply_inline(blocks[i].get("text") or "", blocks[i], emap))
                i += 1
            for idx, item in enumerate(run, 1):
                bullet = "-" if kind == "unordered-list-item" else f"{idx}."
                lines.append(f"{bullet} {item}".rstrip())
            lines.append("")
            continue

        if typ == "atomic":
            ranges = b.get("entityRanges") or []
            if ranges:
                ent = emap.get(str(ranges[0].get("key")))
                if ent:
                    et = (ent.get("type") or "").upper()
                    data = ent.get("data") or {}
                    if et == "MEDIA":
                        md = media_md(ent)
                        if md:
                            lines.append(md)
                            lines.append("")
                    elif et == "TWEET":
                        tid = data.get("tweetId") or data.get("tweet_id") or ""
                        if tid:
                            lines.append(f"Embedded post: https://x.com/i/status/{tid}")
                            lines.append("")
                    elif et == "DIVIDER":
                        lines.append("---")
                        lines.append("")
                    else:
                        if styled.strip():
                            lines.append(styled)
                            lines.append("")
                else:
                    if styled.strip():
                        lines.append(styled)
                        lines.append("")
            i += 1
            continue

        if typ in {"code-block", "code"}:
            lines.append("```")
            lines.append(text)
            i += 1
            while i < n and (blocks[i].get("type") in {"code-block", "code"}):
                lines.append(blocks[i].get("text") or "")
                i += 1
            lines.append("```")
            lines.append("")
            continue

        # unstyled / default paragraph
        if not styled.strip():
            if lines and lines[-1] != "":
                lines.append("")
            i += 1
            continue
        lines.append(styled)
        lines.append("")
        i += 1

    # collapse excessive blank lines
    out: list[str] = []
    for line in lines:
        if line == "" and out and out[-1] == "":
            continue
        out.append(line)
    return "\n".join(out).strip() + "\n"


def plain_text_to_markdown(plain: str) -> str:
    """Fallback: keep paragraphs from X API plain_text, no invented headings."""
    text = (plain or "").replace("\r\n", "\n").strip()
    if not text:
        return ""
    paras = re.split(r"\n{2,}", text)
    return "\n\n".join(p.strip() for p in paras if p.strip()) + "\n"


# --- pipeline -----------------------------------------------------------------

def collect_api_payload(api_obj: dict) -> tuple[list[dict], dict[str, dict]]:
    data = api_obj.get("data") or []
    inc = api_obj.get("includes") or {}
    media = {m["media_key"]: m for m in inc.get("media") or [] if m.get("media_key")}
    # keep unique posts, richest article.plain_text
    best: dict[str, dict] = {}
    for p in data:
        if not p.get("article"):
            continue
        pid = p["id"]
        prev = best.get(pid)
        plen = len((p.get("article") or {}).get("plain_text") or "")
        old = len(((prev or {}).get("article") or {}).get("plain_text") or "")
        if not prev or plen >= old:
            best[pid] = p
    posts = []
    skipped = []
    for p in best.values():
        author = str(p.get("author_id") or "")
        if author and author != "256523056":
            title = (p.get("article") or {}).get("title")
            skipped.append((p.get("id"), author, title))
            continue
        posts.append(p)
    posts = sorted(posts, key=lambda p: p.get("created_at") or "")
    if skipped:
        print("skipped articles not by @thedankoe:")
        for sid, author, title in skipped:
            print(f"  {sid} author={author} {title}")
    return posts, media


def fetch_fxtwitter(post_id: str) -> dict | None:
    RAW.mkdir(parents=True, exist_ok=True)
    cache = RAW / f"fxtwitter-{post_id}.json"
    if cache.exists() and cache.stat().st_size > 200:
        try:
            obj = json.loads(cache.read_text(encoding="utf-8"))
            if obj.get("tweet", {}).get("article"):
                return obj
        except Exception:
            pass
    for url in (
        f"https://api.fxtwitter.com/status/{post_id}",
        f"https://api.fxtwitter.com/{USERNAME}/status/{post_id}",
        f"https://api.vxtwitter.com/{USERNAME}/status/{post_id}",
    ):
        obj = http_json(url)
        if obj and obj.get("tweet", {}).get("article"):
            cache.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
            return obj
        time.sleep(0.2)
    return None


def media_url_for(media_key: str, media_id: str, api_media: dict, fx_article: dict | None) -> str | None:
    m = api_media.get(media_key) or api_media.get(f"3_{media_id}")
    if m and m.get("url"):
        return orig_image_url(m["url"])
    if m and m.get("preview_image_url"):
        return orig_image_url(m["preview_image_url"])
    if not fx_article:
        return None
    cover = fx_article.get("cover_media") or {}
    if str(cover.get("media_id") or "") == str(media_id) or cover.get("media_key") == media_key:
        info = cover.get("media_info") or {}
        if info.get("original_img_url"):
            return orig_image_url(info["original_img_url"])
    for ent in fx_article.get("media_entities") or []:
        if str(ent.get("media_id") or "") == str(media_id) or ent.get("media_key") == media_key:
            info = ent.get("media_info") or {}
            if info.get("original_img_url"):
                return orig_image_url(info["original_img_url"])
    return None


def build(api_path: Path, skip_fx: bool = False, skip_media: bool = False) -> dict:
    api_obj = load_json_loose(api_path)
    posts, api_media = collect_api_payload(api_obj)
    if not posts:
        raise SystemExit("no articles found in API payload")

    RAW.mkdir(parents=True, exist_ok=True)
    ARTICLES.mkdir(parents=True, exist_ok=True)
    MEDIA.mkdir(parents=True, exist_ok=True)

    # persist a clean copy
    clean_path = RAW / "x-api-posts.json"
    if api_path.resolve() != clean_path.resolve():
        clean_path.write_text(json.dumps(api_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    used_slugs: set[str] = set()
    index = []
    media_ok = media_fail = 0
    full_body = incomplete = 0

    for post in posts:
        pid = post["id"]
        art = post["article"] if isinstance(post.get("article"), dict) else {}
        title = art.get("title") or post.get("article_title") or f"Article {pid}"
        created = parse_dt(post.get("created_at") or "")
        metrics = post.get("public_metrics") or {}
        # article id from entities
        article_id = None
        for u in (post.get("entities") or {}).get("urls") or []:
            for cand in (u.get("expanded_url"), u.get("unwound_url"), u.get("url")):
                m = re.search(r"/i/article/(\d+)", cand or "")
                if m:
                    article_id = m.group(1)
                    break
            if article_id:
                break
        fx = None if skip_fx else fetch_fxtwitter(pid)
        fx_art = (fx or {}).get("tweet", {}).get("article") if fx else None
        if fx_art and not article_id:
            article_id = str(fx_art.get("id") or "") or None

        post_url = post.get("url") or f"https://x.com/{USERNAME}/status/{pid}"
        article_url = f"https://x.com/i/article/{article_id}" if article_id else post_url

        # map media ids -> downloaded files
        cover_key = art.get("cover_media")
        inline_keys = list(art.get("media_entities") or [])
        all_keys = []
        if cover_key:
            all_keys.append(("cover", cover_key))
        for k in inline_keys:
            all_keys.append(("inline", k))

        media_by_id: dict[str, Path] = {}
        cover_path = None
        for kind, key in all_keys:
            mid = key.split("_", 1)[-1] if key else ""
            url = media_url_for(key, mid, api_media, fx_art)
            ext = ext_from_url(url or "")
            name = f"{pid}_cover{ext}" if kind == "cover" else f"{pid}_{mid}{ext}"
            dest = MEDIA / name
            if dest.exists() and dest.stat().st_size > 0:
                media_by_id[mid] = dest
                if kind == "cover":
                    cover_path = dest
                if not skip_media:
                    media_ok += 1
                continue
            if skip_media:
                if url:
                    print(f"  missing media file {name} for {pid}")
                    media_fail += 1
                continue
            if not url:
                media_fail += 1
                print(f"  no url for media {key} in {pid}")
                continue
            ok = download_file(url, dest)
            if ok:
                media_ok += 1
                media_by_id[mid] = dest
                if kind == "cover":
                    cover_path = dest
            else:
                media_fail += 1

        body = ""
        source = "x-api-plain_text"
        if fx_art and (fx_art.get("content") or {}).get("blocks"):
            body = blocks_to_markdown(fx_art["content"], media_by_id)
            source = "fxtwitter-blocks"
        if not body.strip():
            plain = art.get("plain_text") or ""
            if plain.strip():
                body = plain_text_to_markdown(plain)
                source = "x-api-plain_text"
        complete = bool(body.strip())
        if complete:
            full_body += 1
        else:
            incomplete += 1
            body = (
                "_This article body could not be retrieved from the X API article fields "
                "or from fxtwitter/vxtwitter. No content was invented._\n"
            )
            source = "unavailable"

        slug = slugify(title)
        if slug in used_slugs:
            slug = f"{slug}-{pid[-6:]}"
        used_slugs.add(slug)
        date_slug = created.strftime("%Y-%m-%d")
        filename = f"{date_slug}_{slug}.md"
        path = ARTICLES / filename

        fm = [
            "---",
            f"title: {yaml_str(title)}",
            f"id: {yaml_str(pid)}",
            f"article_id: {yaml_str(article_id or '')}",
            f"url: {yaml_str(post_url)}",
            f"article_url: {yaml_str(article_url)}",
            f"date_utc: {created.strftime('%Y-%m-%dT%H:%M:%SZ')}",
            f"date_saigon: {saigon_iso(created)}",
            f"likes: {metrics.get('like_count', 0)}",
            f"reposts: {metrics.get('retweet_count', 0)}",
            f"replies: {metrics.get('reply_count', 0)}",
            f"quotes: {metrics.get('quote_count', 0)}",
            f"bookmarks: {metrics.get('bookmark_count', 0)}",
            f"impressions: {metrics.get('impression_count', 0)}",
            f"body_complete: {'true' if complete else 'false'}",
            f"body_source: {yaml_str(source)}",
            "---",
            "",
        ]
        parts = [f"# {title}", ""]
        if cover_path:
            parts += [f"![Cover](../media/{cover_path.name})", ""]
        parts.append(body if body.endswith("\n") else body + "\n")
        path.write_text("\n".join(fm) + "\n".join(parts), encoding="utf-8")

        index.append({
            "id": pid,
            "article_id": article_id,
            "title": title,
            "date_utc": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "date_saigon": saigon_iso(created),
            "path": f"articles/{filename}",
            "url": post_url,
            "article_url": article_url,
            "complete": complete,
            "source": source,
            "metrics": metrics,
            "cover": cover_path.name if cover_path else None,
        })
        print(f"wrote {filename} complete={complete} source={source}")

    # Count media files that belong to kept articles (covers + inline).
    kept_ids = {r["id"] for r in index}
    disk_media = [
        f for f in MEDIA.iterdir()
        if f.is_file() and f.name.split("_")[0] in kept_ids
    ]
    write_readme(index, len(disk_media), media_fail, full_body, incomplete)
    write_status(index, len(disk_media), media_fail, full_body, incomplete)
    (RAW / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "articles": len(index),
        "full_body": full_body,
        "incomplete": incomplete,
        "media_ok": media_ok,
        "media_fail": media_fail,
        "index": index,
    }


def write_readme(index: list[dict], media_ok: int, media_fail: int, full_body: int, incomplete: int) -> None:
    dts = [parse_dt(r["date_utc"]) for r in index]
    first, last = min(dts), max(dts)
    lines = [
        "# @thedankoe X Articles",
        "",
        "Personal reference archive of [Dan Koe](https://x.com/thedankoe)'s **X Articles** "
        "(X's long-form article feature — posts with an `article` field, usually at "
        "`x.com/i/article/...`).",
        "",
        "The complete post archive (all tweets, 2019–2026, including replies and media) is preserved on the "
        "`full-archive` branch. This `master` branch keeps **articles only**.",
        "",
        "## Snapshot",
        "",
        f"- Articles: **{len(index)}**",
        f"- Full body: **{full_body}** · incomplete: **{incomplete}**",
        f"- Date range (UTC): **{first.strftime('%Y-%m-%d')} → {last.strftime('%Y-%m-%d')}**",
        f"- Date range (Asia/Saigon, UTC+7): **{saigon_iso(first)} → {saigon_iso(last)}**",
        f"- Media files downloaded: **{media_ok}** (failed {media_fail})",
        "",
        "## What each file contains",
        "",
        "- YAML front matter: title, post id, article id, post URL, article URL, dates (UTC and Asia/Saigon), public metrics",
        "- Cover image and inline images under `media/`",
        "- Body as Markdown (headings, lists, quotes, links) when fxtwitter returned structured blocks; otherwise the X API `article.plain_text`",
        "- No invented text",
        "",
        "## Layout",
        "",
        "- `articles/YYYY-MM-DD_<slug>.md`",
        "- `media/` — cover and inline images (`?name=orig`)",
        "- `raw/articles/` — X API payload and fxtwitter caches",
        "- `scripts/build_articles.py` / `python scripts/fetch.py articles` — rebuild",
        "",
        "## Index",
        "",
        "| Date (UTC) | Title | File | Body |",
        "|---|---|---|---|",
    ]
    for r in index:
        day = r["date_utc"][:10]
        title = r["title"].replace("|", "\\|")
        body = "full" if r["complete"] else "incomplete"
        lines.append(f"| {day} | {title} | [{r['path']}]({r['path']}) | {body} |")
    lines.append("")
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def write_status(index: list[dict], media_ok: int, media_fail: int, full_body: int, incomplete: int) -> None:
    now = datetime.now(SAIGON)
    lines = [
        "# Archive status (articles only)",
        "",
        f"- Generated: {now.isoformat(timespec='seconds')} (Asia/Saigon)",
        f"- Articles: {len(index)}",
        f"- Full body: {full_body}",
        f"- Incomplete: {incomplete}",
        f"- Media downloaded: {media_ok} (failed {media_fail})",
        "",
        "## Branches",
        "",
        "- `full-archive` — complete post archive (all tweets/media as of commit `a370072`), pushed first so nothing was lost.",
        "- `master` — X Articles only, after the 2026-11-29 correction.",
        "",
        "## How articles were found",
        "",
        "- Scanned every archived `raw/pages` JSON for a non-empty `article` field (title, `plain_text`, cover/media). That search of the existing corpus found **27** articles, all from January–November 2026.",
        "- No posts from the completed 2023, 2024, or 2025 month windows had an `article` field.",
        "- 2011–2022 posts were never backfilled (skipped by earlier request). X Articles did not exist for most of that period; none appeared in the 2023–2025 data.",
        "- X full-archive search: `has:article` is **not** available on this product. `url:\"x.com/i/article\"` / `url:i/article` is unreliable here (the API strips `/`, and the query only returned the two most recent articles; paging then returned `result_count` 0).",
        "- A follow-up `get_posts_by_ids` of those candidate ids (with `post.fields=article` and `article.cover_media` / `article.media_entities` expansions) confirmed each one and supplied cover + inline media.",
        "- Only posts whose `author_id` is `256523056` (@thedankoe) are kept: **23 articles**. Four articles that appeared only because Dan quoted or referenced someone else were excluded: @XCreators (“The $1M Article Contest Winners”), @DaveShapi (“The 7 Frameworks to Understand Post-Labor Economics”), and two by @HussainIbarra (“How to build a profitable digital product (in 7 steps)”, “How to become dangerously well-spoken”).",
        "",
        "## Body source",
        "",
        "- Preferred: fxtwitter `tweet.article.content.blocks` (Draft.js: headings, lists, blockquotes, links, images, tweet embeds, dividers).",
        "- Fallback: X API `article.plain_text` (full text, no heading structure).",
        "- If both are missing, the markdown file says so explicitly and does not invent text.",
        "",
        "## Resume / incremental update",
        "",
        "1. `search_posts_all` with `query: from:thedankoe -is:retweet`, `since_id` = newest article post id, `post.fields` including `article`, expansions `article.cover_media,article.media_entities`.",
        "2. Keep any post whose `article` field is present. Save the tool JSON under `raw/articles/`.",
        "3. Merge into `raw/articles/x-api-posts.json` and run:",
        "",
        "```",
        "python scripts/fetch.py articles",
        "```",
        "",
        "Rate limits: 30 reads/min, 1000/day, max 25 results per `search_posts_all` call.",
        "",
        "## Articles",
        "",
    ]
    for r in index:
        flag = "full" if r["complete"] else "INCOMPLETE"
        lines.append(f"- {r['date_utc'][:10]} — {r['title']} (`{r['id']}`, {flag}, {r['source']})")
    lines.append("")
    (ROOT / "STATUS.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--api-json",
        default=str(RAW / "x-api-posts.json"),
        help="X API get_posts_by_ids / search payload containing article fields",
    )
    ap.add_argument("--skip-fxtwitter", action="store_true")
    ap.add_argument("--skip-media", action="store_true")
    args = ap.parse_args()
    path = Path(args.api_json)
    if not path.exists():
        raise SystemExit(f"missing API payload: {path}")
    stats = build(path, skip_fx=args.skip_fxtwitter, skip_media=args.skip_media)
    print(json.dumps({k: stats[k] for k in ("articles", "full_body", "incomplete", "media_ok", "media_fail")}, indent=2))


if __name__ == "__main__":
    main()
