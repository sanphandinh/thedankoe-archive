# @thedankoe X Articles

Personal reference archive of [Dan Koe](https://x.com/thedankoe)'s **X Articles** (X's long-form article feature — posts with an `article` field, usually at `x.com/i/article/...`).

The complete post archive (all tweets, 2019–2026, including replies and media) is preserved on the `full-archive` branch. This `master` branch keeps **articles only**.

## Snapshot

- Articles: **23** (có bản dịch tiếng Việt đầy đủ trong `articles-vi/`)
- Full body: **23** · incomplete: **0**
- Date range (UTC): **2026-01-08 → 2026-11-25**
- Date range (Asia/Saigon, UTC+7): **2026-01-09T00:44:00+07:00 → 2026-11-26T00:32:32+07:00**
- Media files downloaded: **64** (failed 0)

## What each file contains

- YAML front matter: title, post id, article id, post URL, article URL, dates (UTC and Asia/Saigon), public metrics
- Cover image and inline images under `media/`
- Body as Markdown (headings, lists, quotes, links) when fxtwitter returned structured blocks; otherwise the X API `article.plain_text`
- No invented text

## Layout

- `articles/YYYY-MM-DD_<slug>.md`
- `media/` — cover and inline images (`?name=orig`)
- `raw/articles/` — X API payload and fxtwitter caches
- `articles-vi/YYYY-MM-DD_<slug>.md` — bản dịch tiếng Việt (cùng tên file; có `title_vi` và liên kết về bản tiếng Anh)
- `scripts/build_articles.py` / `python scripts/fetch.py articles` — rebuild

## Index

| Date (UTC) | Title | File | Body |
|---|---|---|---|
| 2026-01-08 | The most important skill to learn in the next 10 years | [articles/2026-01-08_the-most-important-skill-to-learn-in-the-next-10-years.md](articles/2026-01-08_the-most-important-skill-to-learn-in-the-next-10-years.md) | full |
| 2026-01-10 | If you have multiple interests, do not waste the next 2-3 years | [articles/2026-01-10_if-you-have-multiple-interests-do-not-waste-the-next-2-3-years.md](articles/2026-01-10_if-you-have-multiple-interests-do-not-waste-the-next-2-3-years.md) | full |
| 2026-01-12 | How to fix your entire life in 1 day | [articles/2026-01-12_how-to-fix-your-entire-life-in-1-day.md](articles/2026-01-12_how-to-fix-your-entire-life-in-1-day.md) | full |
| 2026-01-15 | How to articulate yourself intelligently | [articles/2026-01-15_how-to-articulate-yourself-intelligently.md](articles/2026-01-15_how-to-articulate-yourself-intelligently.md) | full |
| 2026-01-18 | Full guide: how to unlock extreme focus on command | [articles/2026-01-18_full-guide-how-to-unlock-extreme-focus-on-command.md](articles/2026-01-18_full-guide-how-to-unlock-extreme-focus-on-command.md) | full |
| 2026-01-21 | The future of work when work is meaningless | [articles/2026-01-21_the-future-of-work-when-work-is-meaningless.md](articles/2026-01-21_the-future-of-work-when-work-is-meaningless.md) | full |
| 2026-01-27 | How to think like a strategic genius (5d thinking) | [articles/2026-01-27_how-to-think-like-a-strategic-genius-5d-thinking.md](articles/2026-01-27_how-to-think-like-a-strategic-genius-5d-thinking.md) | full |
| 2026-02-17 | Human 3.0 – A Map To Reach The Top 1% | [articles/2026-02-17_human-3-0-a-map-to-reach-the-top-1.md](articles/2026-02-17_human-3-0-a-map-to-reach-the-top-1.md) | full |
| 2026-03-25 | How to become so creative it feels illegal | [articles/2026-03-25_how-to-become-so-creative-it-feels-illegal.md](articles/2026-03-25_how-to-become-so-creative-it-feels-illegal.md) | full |
| 2026-04-02 | I'm begging you to write more essays | [articles/2026-04-02_im-begging-you-to-write-more-essays.md](articles/2026-04-02_im-begging-you-to-write-more-essays.md) | full |
| 2026-04-26 | Life is a mind game. Here's how you win. | [articles/2026-04-26_life-is-a-mind-game-heres-how-you-win.md](articles/2026-04-26_life-is-a-mind-game-heres-how-you-win.md) | full |
| 2026-06-22 | How to survive AI mass replacement (& escape wage slavery) | [articles/2026-06-22_how-to-survive-ai-mass-replacement-escape-wage-slavery.md](articles/2026-06-22_how-to-survive-ai-mass-replacement-escape-wage-slavery.md) | full |
| 2026-07-04 | The most profitable skill of the 21st century (not AI) | [articles/2026-07-04_the-most-profitable-skill-of-the-21st-century-not-ai.md](articles/2026-07-04_the-most-profitable-skill-of-the-21st-century-not-ai.md) | full |
| 2026-07-15 | The writing habit that saved my brain (and my future) | [articles/2026-07-15_the-writing-habit-that-saved-my-brain-and-my-future.md](articles/2026-07-15_the-writing-habit-that-saved-my-brain-and-my-future.md) | full |
| 2026-07-26 | How to remember everything you read (stop trying) | [articles/2026-07-26_how-to-remember-everything-you-read-stop-trying.md](articles/2026-07-26_how-to-remember-everything-you-read-stop-trying.md) | full |
| 2026-08-08 | The Art Of Strategic Thinking (How To Become Wildly Successful) | [articles/2026-08-08_the-art-of-strategic-thinking-how-to-become-wildly-successful.md](articles/2026-08-08_the-art-of-strategic-thinking-how-to-become-wildly-successful.md) | full |
| 2026-08-19 | Give me 20 minutes and I'll make you impossible to manipulate | [articles/2026-08-19_give-me-20-minutes-and-ill-make-you-impossible-to-manipulate.md](articles/2026-08-19_give-me-20-minutes-and-ill-make-you-impossible-to-manipulate.md) | full |
| 2026-08-27 | We are in the middle of the digital renaissance, please take advantage of it  | [articles/2026-08-27_we-are-in-the-middle-of-the-digital-renaissance-please-take-advantage.md](articles/2026-08-27_we-are-in-the-middle-of-the-digital-renaissance-please-take-advantage.md) | full |
| 2026-09-12 | You need to be delusional if you want to succeed | [articles/2026-09-12_you-need-to-be-delusional-if-you-want-to-succeed.md](articles/2026-09-12_you-need-to-be-delusional-if-you-want-to-succeed.md) | full |
| 2026-09-19 | How to become disgustingly self-disciplined | [articles/2026-09-19_how-to-become-disgustingly-self-disciplined.md](articles/2026-09-19_how-to-become-disgustingly-self-disciplined.md) | full |
| 2026-10-20 | The influencer is dead. The Age of Experience is here. | [articles/2026-10-20_the-influencer-is-dead-the-age-of-experience-is-here.md](articles/2026-10-20_the-influencer-is-dead-the-age-of-experience-is-here.md) | full |
| 2026-11-03 | The most lucrative AI business to start in 2027 | [articles/2026-11-03_the-most-lucrative-ai-business-to-start-in-2027.md](articles/2026-11-03_the-most-lucrative-ai-business-to-start-in-2027.md) | full |
| 2026-11-25 | The deep work routine that changed my life (1 hour every morning) | [articles/2026-11-25_the-deep-work-routine-that-changed-my-life-1-hour-every-morning.md](articles/2026-11-25_the-deep-work-routine-that-changed-my-life-1-hour-every-morning.md) | full |

## Bản dịch tiếng Việt

Toàn bộ 23 article đã được dịch đầy đủ sang tiếng Việt, giọng tự nhiên, gần với cách một người viết self-improvement viết. Giữ nguyên liên kết, ảnh (`../media/`), và front matter tiếng Anh; mỗi file có thêm `title_vi` cùng đường dẫn về bản gốc.

| Ngày (UTC) | Tiêu đề tiếng Việt | File |
|---|---|---|
| 2026-01-08 | Kỹ năng quan trọng nhất cần học trong 10 năm tới | [articles-vi/2026-01-08_the-most-important-skill-to-learn-in-the-next-10-years.md](articles-vi/2026-01-08_the-most-important-skill-to-learn-in-the-next-10-years.md) |
| 2026-01-10 | Nếu bạn có nhiều đam mê, đừng lãng phí 2-3 năm tới | [articles-vi/2026-01-10_if-you-have-multiple-interests-do-not-waste-the-next-2-3-years.md](articles-vi/2026-01-10_if-you-have-multiple-interests-do-not-waste-the-next-2-3-years.md) |
| 2026-01-12 | Làm sao để chỉnh lại cả cuộc đời trong 1 ngày | [articles-vi/2026-01-12_how-to-fix-your-entire-life-in-1-day.md](articles-vi/2026-01-12_how-to-fix-your-entire-life-in-1-day.md) |
| 2026-01-15 | Làm sao để diễn đạt nghe thông minh, sắc sảo | [articles-vi/2026-01-15_how-to-articulate-yourself-intelligently.md](articles-vi/2026-01-15_how-to-articulate-yourself-intelligently.md) |
| 2026-01-18 | Hướng dẫn đầy đủ: cách bật sự tập trung cực hạn khi cần | [articles-vi/2026-01-18_full-guide-how-to-unlock-extreme-focus-on-command.md](articles-vi/2026-01-18_full-guide-how-to-unlock-extreme-focus-on-command.md) |
| 2026-01-21 | Tương lai của công việc khi công việc trở nên vô nghĩa | [articles-vi/2026-01-21_the-future-of-work-when-work-is-meaningless.md](articles-vi/2026-01-21_the-future-of-work-when-work-is-meaningless.md) |
| 2026-01-27 | Làm sao để nghĩ như một thiên tài chiến lược (tư duy 5D) | [articles-vi/2026-01-27_how-to-think-like-a-strategic-genius-5d-thinking.md](articles-vi/2026-01-27_how-to-think-like-a-strategic-genius-5d-thinking.md) |
| 2026-02-17 | Human 3.0 – Bản đồ để lọt vào top 1% | [articles-vi/2026-02-17_human-3-0-a-map-to-reach-the-top-1.md](articles-vi/2026-02-17_human-3-0-a-map-to-reach-the-top-1.md) |
| 2026-03-25 | Làm sao để sáng tạo đến mức gần như... quá lố | [articles-vi/2026-03-25_how-to-become-so-creative-it-feels-illegal.md](articles-vi/2026-03-25_how-to-become-so-creative-it-feels-illegal.md) |
| 2026-04-02 | Tôi van bạn hãy viết nhiều essay hơn | [articles-vi/2026-04-02_im-begging-you-to-write-more-essays.md](articles-vi/2026-04-02_im-begging-you-to-write-more-essays.md) |
| 2026-04-26 | Đời là một trò chơi tâm trí. Đây là cách để thắng. | [articles-vi/2026-04-26_life-is-a-mind-game-heres-how-you-win.md](articles-vi/2026-04-26_life-is-a-mind-game-heres-how-you-win.md) |
| 2026-06-22 | Làm sao để sống sót khi AI thay thế hàng loạt (và thoát kiếp làm thuê) | [articles-vi/2026-06-22_how-to-survive-ai-mass-replacement-escape-wage-slavery.md](articles-vi/2026-06-22_how-to-survive-ai-mass-replacement-escape-wage-slavery.md) |
| 2026-07-04 | Kỹ năng sinh lời nhất của thế kỷ 21 (không phải AI) | [articles-vi/2026-07-04_the-most-profitable-skill-of-the-21st-century-not-ai.md](articles-vi/2026-07-04_the-most-profitable-skill-of-the-21st-century-not-ai.md) |
| 2026-07-15 | Thói quen viết đã cứu bộ não (và tương lai) của tôi | [articles-vi/2026-07-15_the-writing-habit-that-saved-my-brain-and-my-future.md](articles-vi/2026-07-15_the-writing-habit-that-saved-my-brain-and-my-future.md) |
| 2026-07-26 | Làm sao để nhớ những gì bạn đọc (hãy thôi cố nhớ) | [articles-vi/2026-07-26_how-to-remember-everything-you-read-stop-trying.md](articles-vi/2026-07-26_how-to-remember-everything-you-read-stop-trying.md) |
| 2026-08-08 | Nghệ thuật tư duy chiến lược (làm sao để thành công vượt bậc) | [articles-vi/2026-08-08_the-art-of-strategic-thinking-how-to-become-wildly-successful.md](articles-vi/2026-08-08_the-art-of-strategic-thinking-how-to-become-wildly-successful.md) |
| 2026-08-19 | Cho tôi 20 phút, tôi sẽ giúp bạn khó bị thao túng hơn rất nhiều | [articles-vi/2026-08-19_give-me-20-minutes-and-ill-make-you-impossible-to-manipulate.md](articles-vi/2026-08-19_give-me-20-minutes-and-ill-make-you-impossible-to-manipulate.md) |
| 2026-08-27 | Chúng ta đang ở giữa thời kỳ Phục hưng số, hãy tận dụng đi | [articles-vi/2026-08-27_we-are-in-the-middle-of-the-digital-renaissance-please-take-advantage.md](articles-vi/2026-08-27_we-are-in-the-middle-of-the-digital-renaissance-please-take-advantage.md) |
| 2026-09-12 | Muốn thành công, bạn cần một chút 'ảo tưởng' | [articles-vi/2026-09-12_you-need-to-be-delusional-if-you-want-to-succeed.md](articles-vi/2026-09-12_you-need-to-be-delusional-if-you-want-to-succeed.md) |
| 2026-09-19 | Làm sao để tự kỷ luật đến mức... đáng ghen tị | [articles-vi/2026-09-19_how-to-become-disgustingly-self-disciplined.md](articles-vi/2026-09-19_how-to-become-disgustingly-self-disciplined.md) |
| 2026-10-20 | Influencer đã hết thời. Kỷ nguyên trải nghiệm bắt đầu. | [articles-vi/2026-10-20_the-influencer-is-dead-the-age-of-experience-is-here.md](articles-vi/2026-10-20_the-influencer-is-dead-the-age-of-experience-is-here.md) |
| 2026-11-03 | Mô hình kinh doanh AI hái ra tiền nhất để bắt đầu vào 2027 | [articles-vi/2026-11-03_the-most-lucrative-ai-business-to-start-in-2027.md](articles-vi/2026-11-03_the-most-lucrative-ai-business-to-start-in-2027.md) |
| 2026-11-25 | Routine deep work đã đổi đời tôi (1 giờ mỗi sáng) | [articles-vi/2026-11-25_the-deep-work-routine-that-changed-my-life-1-hour-every-morning.md](articles-vi/2026-11-25_the-deep-work-routine-that-changed-my-life-1-hour-every-morning.md) |
