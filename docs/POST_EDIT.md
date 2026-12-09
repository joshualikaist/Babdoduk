# Photo posts from Telegram

Owner request 2026-12-09. The owner sends photos on Telegram and gets an Instagram post back: each photo
with short lines in boxes, like the text tool of the Instagram app. The photo is only cropped (4:5
1080x1350 by default) and touched the way a person touches a photo on the phone: levels, and on request a
filter, film grain or darker corners. It is never redrawn and never gets a generated background, so the
post looks made by hand. The post is not uploaded anywhere: the owner posts it ("올리는건 내가 직접").

Later the same day the owner asked for prettier fonts that can be chosen, bigger text, effects at will,
captions that follow what is in fashion, and "기능 막 막 추가해줘". So the look is a style (fonts, boxes,
filters, effects, tone) with saved defaults, orders per post and buttons under every result.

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
| `편집 라멘 맛집 [노랑 상자, 손글씨, 네온]` | the words in brackets are orders for the look, never box text |
| `*고트*` inside the words | that word in the box's accent colour |
| photos sent as files (jpeg, png, webp) | the same as photos, at full quality |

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
- a note to reply to, with buttons:
  - 🎨 the first page in six ready-made looks (`style.PRESETS`) side by side, a button each;
  - 🔤 a sheet of every font writing the post's first line, a numbered button each;
  - 📱 the post again at 9:16 for a story; 📁 the pages as files (no Telegram compression);
  - 📰 a cover page (up to four photos and a big title) added or taken away;
  - 💬 three more post texts; ↩️ back to the version before (the last 10 are kept).

### The look

| Choice | Values |
| --- | --- |
| font | 28 free Korean fonts in five groups (clean, impact, cute, handwriting, mood), `scripts/postedit/fonts.py` |
| size | small, normal, big, very big (normal is about a third bigger than the first version) |
| box | white, black, yellow, pink, mint, sky, red, see-through white, see-through black, none (outlined text) |
| shape, boxes | square or round; one box per paragraph or one per line (the Instagram text tool) |
| align | centre, left, right |
| filter | none, warm, cool, black and white, film, vivid, bright, faded, vintage |
| effects | shadow, text outline, neon, slight tilt, film grain, darker corners |
| extras | text colour, a film camera's date stamp (the photo's own date when its EXIF has it), a signature, 4:5, 1:1 or 9:16 |
| tone | 킹받는 (default), 밈, 감성, 담백, 귀여운, 시크, 그대로 (the owner's words letter for letter) |

The owner's defaults are set on the bot: `/font` (the font sheet and numbered buttons, or `/font 잘난체`),
`/style` (every other choice as buttons, ticked when on), `/tone`, `/sign @name` (`/sign 끄기` takes it
away). They are kept in `.local/post-edit/settings.json` and apply to the next post; when a post was made
in the last three hours, a 🔁 button redraws it with them.

A page's look is, from weakest to strongest: the saved settings when the post was made, the bracketed
orders (read by `style.parse_order`, so they work even without the model), the model's style for the
post, the model's style for that page. The model changes the look only when asked, or for one page whose
photo would make the box unreadable.

### What is in fashion

`inputs/postedit/trends.md` is the studied guide (2026-12-09: expressions to use, sentence patterns,
what to avoid, caption structure, an example per tone). Once a week the radar starts a fresh study
(`scripts/postedit/trends.py`: Sonnet with web search and fetch only) that writes
`.local/post-edit/trends.md` when the result has the expected sections. The newest guide goes into every
prompt except for the tone 그대로. `/trend` shows it, with a button to study again at once.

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
     - The model rewords each box in the saved tone (`style.TONE_RULES`) with the trend guide.
     - It keeps to the owner's facts: no new times, places, numbers or names. At most one emoji and one
       `*emphasis*` per box.
     - It picks the height, the crop centre (`fx`, `fy`), a post text, a cover title, and a look only when asked.
  4. `checked` keeps the owner's shape and only known style values whatever the model returns. The page
     is drawn by `postedit/render.py` (the chosen font, the crop centred on `fx`/`fy`; colour emoji from
     Noto Color Emoji) and sent back. Telegram calls are retried once.
  5. The buttons run the runner again with `--action` (`pv:<action>:<job>`); the settings buttons are
     `ps:<key>:<value>` and the study button `pt:study`, all handled in the radar.
  6. Without the model, the owner's words go on as written. A failed change keeps the last post.
     Anything else that breaks is told to the owner, and the cause stays in the post's `run.log`.
- The ops agent (`ggongbab/ops_agent.py`) waits while only photos have come. It takes photos from the
  last hour that are newer than the last post together with the words that follow them.
- Fonts: `python scripts/postedit/fonts.py install` fetches each font from its pinned jsDelivr address
  into `~/.local/share/babdoduk/fonts/` (outside the repository) and refuses a file whose SHA-256 differs.
  The licences are OFL or the makers' free licences that allow commercial use. A missing font falls back
  to the system Noto Sans CJK, and a machine without that (the CI runner) to Pillow's own font, so
  drawing never fails for want of a font.
- `python scripts/postedit/run.py <job> --dry` draws without sending. Tests:
  `tests/ggongbab/test_post_edit.py`, the post tests in `tests/ggongbab/test_instagram_radar.py` and
  `tests/ggongbab/test_ops_agent.py`.
- Not yet: video, and uploading to Instagram (the owner posts by hand, 2026-12-09). The latter needs `instagram_content_publish`, a new token
  and public image addresses; see `docs/CARDNEWS.md`, plan B, and it is the owner's decision.
