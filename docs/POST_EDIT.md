# Photo posts from Telegram

Owner request 2026-12-09. The owner sends photos on Telegram and gets an Instagram post back: each photo
with short lines in plain white (or black) boxes, like the text tool of the Instagram app. The photo is
only cropped to 4:5 (1080x1350) and lightly levelled. It is never redrawn, and no background or effect
is added, so the post looks made by hand. The post is not uploaded anywhere: the owner posts it.

## Use

The owner's rules (owner 2026-12-09, "사진 1개에도 멘트 여러개", "이거 다 자동화 시킬거니까"):

| The owner sends | The result |
| --- | --- |
| photos, then `편집 <words>` | one post from those photos |
| 3 photos, then `편집 A`, `편집 B`, `편집 C` | one post, A on photo 1, B on photo 2, C on photo 3 |
| one text with line breaks | one box per line on that photo |
| 1 photo, then several `편집` texts | every line of every text is a box on that photo |
| photos, `편집`, photos, `편집` | two posts |
| photos, then only `편집` | the model writes short exclamations, without facts |
| photos, then words without `편집` | a question with two buttons: ✂️ post, or 💬 just a message |
| photos and nothing else for 90 seconds | the same question, once |
| a reply to a result, or `수정 <what>` | the newest post changed |

- Photos are sent without words and wait quietly, with no answer. Photos sent alone stay usable for 60
  minutes. A later post, or a 💬 answer, ends that.
- The post gathers its `편집` texts until 30 seconds pass without a new one. It goes sooner, after 8
  seconds, once every photo of several has its text. The bot confirms each text (`✂️ 2번째 멘트 받았어요.`).
- What happens to a `편집` text that comes later:
  - While the post is being drawn, the text is added as a change, and a second version follows.
  - After the post was sent, a `편집` text without new photos only explains what to do.
- A question nobody answers is a message after 10 minutes, and the ops agent gets its words. Its photos
  raise no further question, but a later `편집` still uses them.
- A photo or album whose own caption starts with `편집` is a post at once, and the rest of its album joins it.
- The slash command `/edit` shows these rules on the bot.

The bot sends back:
- the album (more than 10 pages come as two albums);
- the suggested post text as a message of its own, so one tap copies it;
- a note to reply to.

The note says so when the words went on unchanged, because the model failed, or when a photo could not
be opened and was left out.

## How

- `scripts/ggongbab/instagram/radar.py` reads the bot. It is the only reader of the bot's updates.
  - A photo without words is kept quietly in the notes inbox. A photo whose caption starts with `편집`, or
    another photo of its album, goes to `postedit/jobs.py`.
  - Texts are checked in this order:
    1. slash commands;
    2. the exact words `갱신` and `로그인`;
    3. `post_text`, which covers posts, replies to a result and `수정`;
    4. otherwise an ordinary message for the ops agent.
  - The question buttons are `pe:go:<id>` and `pe:no:<id>`.
  - Every cycle, `post_tick` expires an unanswered question and asks once about photos left without words.
  - A failure in any of this is logged as `POST_EDIT_FAILED` and never stops the radar.
- `scripts/postedit/jobs.py` holds the rules above.
  - Posts are kept in `.local/post-edit/<time>-<id>/`: `job.json` and the photos, readable by this user
    only. The newest 20 are kept.
  - The open question is in `.local/post-edit/state.json`.
  - The runner runs in its own session, so restarting the radar does not stop a post.
- `scripts/postedit/run.py` (the runner) makes and sends a post.
  1. It waits until the post stops gathering (`wait_quiet`).
  2. The owner's messages fix the shape when they can (`skeleton`): which photo gets which boxes.
     Otherwise the model spreads the words.
  3. It asks Sonnet at low effort, through the Claude Code CLI with the saved token
     `~/.config/babdoduk/credentials/claude-oauth-token`, and only the Read tool.
     - The model rewords each box in the owner's tone: playful, "킹받는 느낌", with plenty of `!!` and `?!`.
     - It keeps to the owner's facts: no new times, places, numbers or names. No emoji, because the font has none.
     - It picks the box colour and height, the crop centre (`fx`, `fy`) and a post text.
  4. `checked` keeps the owner's shape whatever the model returns. The page is drawn by `postedit/render.py`
     (Noto Sans CJK KR, 4:5, the crop centred on `fx`/`fy`) and sent back. Telegram calls are retried once.
  5. Without the model, the owner's words go on as written. A failed change keeps the last post.
     Anything else that breaks is told to the owner, and the cause stays in the post's `run.log`.
- The ops agent (`ggongbab/ops_agent.py`) waits while only photos have come. It takes photos from the
  last hour that are newer than the last post together with the words that follow them.
- `python scripts/postedit/run.py <job> --dry` draws without sending. Tests:
  `tests/ggongbab/test_post_edit.py`, the post tests in `tests/ggongbab/test_instagram_radar.py` and
  `tests/ggongbab/test_ops_agent.py`.
- Not yet: video, and uploading to Instagram. The latter needs `instagram_content_publish`, a new token
  and public image addresses; see `docs/CARDNEWS.md`, plan B, and it is the owner's decision.
