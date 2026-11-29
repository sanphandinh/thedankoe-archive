# Archive status (articles only)

- Generated: 2026-11-29T16:25:09+07:00 (Asia/Saigon)
- Articles: 23
- Full body: 23
- Incomplete: 0
- Media downloaded: 64 (failed 0)

## Branches

- `full-archive` — complete post archive (all tweets/media as of commit `a370072`), pushed first so nothing was lost.
- `master` — X Articles only, after the 2026-11-29 correction.

## How articles were found

- Scanned every archived `raw/pages` JSON for a non-empty `article` field (title, `plain_text`, cover/media). That search of the existing corpus found **27** articles, all from January–November 2026.
- No posts from the completed 2023, 2024, or 2025 month windows had an `article` field.
- 2011–2022 posts were never backfilled (skipped by earlier request). X Articles did not exist for most of that period; none appeared in the 2023–2025 data.
- X full-archive search: `has:article` is **not** available on this product. `url:"x.com/i/article"` / `url:i/article` is unreliable here (the API strips `/`, and the query only returned the two most recent articles; paging then returned `result_count` 0).
- A follow-up `get_posts_by_ids` of those candidate ids (with `post.fields=article` and `article.cover_media` / `article.media_entities` expansions) confirmed each one and supplied cover + inline media.
- Only posts whose `author_id` is `256523056` (@thedankoe) are kept: **23 articles**. Four articles that appeared only because Dan quoted or referenced someone else were excluded: @XCreators (“The $1M Article Contest Winners”), @DaveShapi (“The 7 Frameworks to Understand Post-Labor Economics”), and two by @HussainIbarra (“How to build a profitable digital product (in 7 steps)”, “How to become dangerously well-spoken”).

## Body source

- Preferred: fxtwitter `tweet.article.content.blocks` (Draft.js: headings, lists, blockquotes, links, images, tweet embeds, dividers).
- Fallback: X API `article.plain_text` (full text, no heading structure).
- If both are missing, the markdown file says so explicitly and does not invent text.

## Resume / incremental update

1. `search_posts_all` with `query: from:thedankoe -is:retweet`, `since_id` = newest article post id, `post.fields` including `article`, expansions `article.cover_media,article.media_entities`.
2. Keep any post whose `article` field is present. Save the tool JSON under `raw/articles/`.
3. Merge into `raw/articles/x-api-posts.json` and run:

```
python scripts/fetch.py articles
```

Rate limits: 30 reads/min, 1000/day, max 25 results per `search_posts_all` call.

## Articles

- 2026-01-08 — The most important skill to learn in the next 10 years (`2009320195848872014`, full, fxtwitter-blocks)
- 2026-01-10 — If you have multiple interests, do not waste the next 2-3 years (`2010042119121957316`, full, fxtwitter-blocks)
- 2026-01-12 — How to fix your entire life in 1 day (`2010751592346030461`, full, fxtwitter-blocks)
- 2026-01-15 — How to articulate yourself intelligently (`2011827303962329458`, full, fxtwitter-blocks)
- 2026-01-18 — Full guide: how to unlock extreme focus on command (`2012956603297964167`, full, fxtwitter-blocks)
- 2026-01-21 — The future of work when work is meaningless (`2014022520513634718`, full, fxtwitter-blocks)
- 2026-01-27 — How to think like a strategic genius (5d thinking) (`2016200242690195509`, full, fxtwitter-blocks)
- 2026-02-17 — Human 3.0 – A Map To Reach The Top 1% (`2023779299367809063`, full, fxtwitter-blocks)
- 2026-03-25 — How to become so creative it feels illegal (`2036824811712942576`, full, fxtwitter-blocks)
- 2026-04-02 — I'm begging you to write more essays (`2039738438602403899`, full, fxtwitter-blocks)
- 2026-04-26 — Life is a mind game. Here's how you win. (`2048462348676124766`, full, fxtwitter-blocks)
- 2026-06-22 — How to survive AI mass replacement (& escape wage slavery) (`2069186019560394833`, full, fxtwitter-blocks)
- 2026-07-04 — The most profitable skill of the 21st century (not AI) (`2073418764058825045`, full, fxtwitter-blocks)
- 2026-07-15 — The writing habit that saved my brain (and my future) (`2077513202527773093`, full, fxtwitter-blocks)
- 2026-07-26 — How to remember everything you read (stop trying) (`2081415714636996844`, full, fxtwitter-blocks)
- 2026-08-08 — The Art Of Strategic Thinking (How To Become Wildly Successful) (`2086197754452377955`, full, fxtwitter-blocks)
- 2026-08-19 — Give me 20 minutes and I'll make you impossible to manipulate (`2090204670845387043`, full, fxtwitter-blocks)
- 2026-08-27 — We are in the middle of the digital renaissance, please take advantage of it  (`2093051293078261973`, full, fxtwitter-blocks)
- 2026-09-12 — You need to be delusional if you want to succeed (`2098813973714149757`, full, fxtwitter-blocks)
- 2026-09-19 — How to become disgustingly self-disciplined (`2101361833940791607`, full, fxtwitter-blocks)
- 2026-10-20 — The influencer is dead. The Age of Experience is here. (`2112586533610156368`, full, fxtwitter-blocks)
- 2026-11-03 — The most lucrative AI business to start in 2027 (`2117664712532123680`, full, fxtwitter-blocks)
- 2026-11-25 — The deep work routine that changed my life (1 hour every morning) (`2125643815122002300`, full, fxtwitter-blocks)

## Vietnamese translations

- Full Vietnamese translations of all 23 articles live in `articles-vi/` (same filenames as `articles/`). Added 2026-11-29.
