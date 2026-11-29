#!/usr/bin/env python3
"""Ingest X MCP search_posts_all tool output files into raw/pages/."""
from __future__ import annotations

import json
import re
import time
import argparse
from pathlib import Path
from datetime import datetime

FOOTER_MARKERS = [
    "\n\nX reads",
    "\nX reads",
    "\n\nmax_results",
    "\nsince:",
    "\nuntil:",
    "\npost.fields",
    "\nexpansions ",
    "\nstart_time",
    "\nend_time",
    "\npagination_token",
    "\nnext_token was",
    "\nquery ",
]


def extract_json_from_text(raw: str):
    i = raw.find("{")
    if i < 0:
        return None
    snippet = raw[i:]
    cut = len(snippet)
    for m in FOOTER_MARKERS:
        j = snippet.find(m)
        if j != -1:
            cut = min(cut, j)
    snippet = snippet[:cut].strip()
    snippet = re.sub(r"</cursor_untrusted_data_redacted>\s*$", "", snippet).strip()
    for loader in (
        lambda s: json.loads(s),
        lambda s: json.JSONDecoder().raw_decode(s, 0)[0],
        lambda s: json.loads(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", s)),
    ):
        try:
            return loader(snippet)
        except Exception:
            continue
    return None


def looks_like_search_result(obj) -> bool:
    if not isinstance(obj, dict):
        return False
    return "meta" in obj and ("data" in obj or obj.get("meta", {}).get("result_count") == 0)


def ingest(assets_dir: Path, out_dir: Path, since_mtime: float | None = None):
    out_dir.mkdir(parents=True, exist_ok=True)
    parsed = []
    for p in assets_dir.iterdir():
        if not p.is_file() or p.suffix != ".txt":
            continue
        if since_mtime and p.stat().st_mtime < since_mtime:
            continue
        try:
            obj = extract_json_from_text(p.read_text())
        except Exception:
            continue
        if obj and looks_like_search_result(obj):
            parsed.append((p, obj, obj.get("data") or []))

    # Prefer the most complete copy of the same page
    groups = {}
    for item in parsed:
        p, obj, posts = item
        meta = obj.get("meta") or {}
        key = (
            meta.get("newest_id"),
            meta.get("oldest_id"),
            meta.get("result_count"),
            meta.get("next_token"),
        )
        groups.setdefault(key, []).append(item)

    saved = []
    for items in groups.values():
        def score(item):
            p, obj, posts = item
            keys = set()
            for post in posts:
                keys |= set(post.keys())
            has_note = sum(1 for post in posts if "note_tweet" in post or "note_post" in post)
            has_cid = sum(1 for post in posts if "conversation_id" in post)
            has_article = sum(
                1
                for post in posts
                if isinstance(post.get("article"), dict) and post["article"].get("plain_text")
            )
            includes_size = len(json.dumps(obj.get("includes") or {}))
            return (has_note, has_cid, has_article, len(keys), includes_size, p.stat().st_size)

        items.sort(key=score, reverse=True)
        p, obj, posts = items[0]
        meta = obj.get("meta") or {}
        fname = f"ingested-{meta.get('newest_id', 'na')}-{meta.get('oldest_id', 'na')}.json"
        payload = {
            "query": "from:thedankoe -is:retweet",
            "source_file": p.name,
            "source_size": p.stat().st_size,
            "ingested_at": datetime.utcnow().isoformat() + "Z",
            "response": obj,
        }
        (out_dir / fname).write_text(json.dumps(payload, ensure_ascii=False, indent=2))
        t0 = posts[0]["created_at"] if posts else None
        t1 = posts[-1]["created_at"] if posts else None
        saved.append(
            {
                "file": fname,
                "src": p.name,
                "n": len(posts),
                "newest": t0,
                "oldest": t1,
                "next": meta.get("next_token"),
                "newest_id": meta.get("newest_id"),
                "oldest_id": meta.get("oldest_id"),
                "result_count": meta.get("result_count"),
            }
        )
    return saved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--assets",
        default="/cursor/stores/user/grok-bot/agents/47b0aba9-ff05-4ccf-a3af-de0727902df3/assets",
    )
    ap.add_argument("--out", default="/workspace/thedankoe-archive/raw/pages")
    ap.add_argument("--since", default="2026-11-29 15:03:00")
    args = ap.parse_args()
    since = time.mktime(time.strptime(args.since, "%Y-%m-%d %H:%M:%S"))
    saved = ingest(Path(args.assets), Path(args.out), since)
    ids = set()
    for s in saved:
        fp = Path(args.out) / s["file"]
        for post in json.loads(fp.read_text())["response"].get("data") or []:
            ids.add(post["id"])
    print(f"pages={len(saved)} unique_posts={len(ids)}")
    for s in saved:
        print(
            f"n={s['n']:2d} {s['newest'] or '-'} -> {s['oldest'] or '-'} "
            f"next={'Y' if s['next'] else 'N'} src={s['src']}"
        )


if __name__ == "__main__":
    main()
