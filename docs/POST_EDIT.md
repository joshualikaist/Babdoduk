# Photo posts from Telegram

Owner request 2026-12-09. The owner sends photos on Telegram and gets an Instagram post back: each photo
with short lines in plain white (or black) boxes, like the text tool of the Instagram app. The photo is
only cropped to 4:5 (1080x1350) and lightly levelled. It is never redrawn, and no background or effect
is added, so the post looks made by hand. The post is not uploaded anywhere: the owner posts it.

## Use

1. Send the photos (up to 10) without words, then a text that starts with `편집` followed by the
   owner's words, within 60 minutes. That is the usual way (owner 2026-12-09). Each `편집` text closes one
   post with the photos sent before it, so photos, `편집`, photos, `편집` make two posts.
   - A blank line between paragraphs gives one paragraph per photo.
   - Several `편집` texts sent one after another (each within 2 minutes of the first) are one paragraph per
     photo, in order: photos 1-3, then `편집 A`, `편집 B`, `편집 C`. The runner waits 25 seconds after the last
     one before drawing.
   - A photo or album whose own caption starts with `편집` works too.
   - Photos alone get no answer. The ops agent waits for the words that follow them and takes only photos
     of the last hour with those words (`ops_agent.photo_only`, `fresh`).
2. The bot answers `✂️ 편집 시작!`. One to two minutes later the album comes back, followed by a note
   with a suggested post text.
3. To change something, reply to the result, for example `2번 글씨 위로`, `3번 빼 줘` or
   `전부 검은 상자로`. A message that starts with `편집`, with no new captionless photos before it,
   changes the newest post.

## How

- `scripts/ggongbab/instagram/radar.py` reads the bot (the only reader of the bot's updates).
  - A photo whose caption starts with `편집`, or another photo of the same album, goes to
    `postedit/jobs.py`, not to the notes inbox.
  - A reply to a result message goes to `postedit/jobs.py` as well.
- `scripts/postedit/jobs.py` keeps each job in `.local/post-edit/<time>-<id>/`.
  - The folder holds `job.json` and the photos, readable by this user only. The newest 20 jobs are kept.
  - It starts the runner in its own session.
- `scripts/postedit/run.py` (the runner) makes and sends the post.
  1. It waits until no photo has arrived for 6 seconds.
  2. It asks Sonnet at low effort, through the Claude Code CLI with the saved token
     `~/.config/babdoduk/credentials/claude-oauth-token`, and only the Read tool.
     - The plan says the order of the photos, the words of each box and the box colour and height.
       It also gives a post text.
     - The tone is the owner's: playful, "킹받는 느낌", with plenty of `!!` and `?!`.
     - The plan keeps to the owner's facts: no new times, places, numbers or names.
     - No emoji, because the font has none.
  3. The plan is checked (`checked`), drawn (`postedit/render.py`, Noto Sans CJK KR) and sent back as
     an album.
  4. Without the model, the owner's paragraphs are used as written. A failed change keeps the last post.
- `python scripts/postedit/run.py <job> --dry` draws without sending. Tests:
  `tests/ggongbab/test_post_edit.py` and the album test in `tests/ggongbab/test_instagram_radar.py`.
