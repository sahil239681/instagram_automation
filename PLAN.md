# Faceless Instagram Automation — Project Plan

Niche: **Motivation / Quotes**
Stack: Python, Claude API, Pillow, instagrapi, SQLite, APScheduler

---

## Phase 0: Prerequisites (Do Before Running Any Code)

### Privacy Setup
- Create a **new Gmail** (no real name) → use it to create a **new Instagram account**
- Do NOT connect to Facebook — this links identities
- Do NOT log into the new account in the same browser as your personal account (use a different browser or incognito + VPN)
- Pick a niche username e.g. `@dailymindsetfuel`, `@thegrowthedge`, `@mindsetmatters.co`
- Keep the account as **Personal** (not Business) — Business requires Facebook connection

### Account Warmup (Before Enabling Automation)
- **Week 1–2**: Post manually 1x/day using content the code generates. Follow 5–10 niche accounts. Like posts in the explore tab.
- Goal: establish human behavioral baseline before automation. New accounts using automation from day 1 get banned fast.

### instagrapi Risk
- `instagrapi` is an unofficial library — it violates Instagram's ToS
- Risk is real but manageable: low post frequency + warmup + session persistence
- Most faceless page operators use it or similar tools. Accept the risk.

---

## Phase 1: MVP — What's Already Built

```
instagram_automation/
├── config.py       ✅  All env-loaded settings
├── db.py           ✅  SQLite schema + all DB operations
├── generate.py     ✅  Claude API + prompt caching + 6-style rotation
├── image.py        ❌  Pillow image renderer (NOT YET BUILT)
├── post.py         ❌  instagrapi posting (NOT YET BUILT)
├── main.py         ❌  CLI entry point (NOT YET BUILT)
├── scripts/
│   └── download_fonts.py  ❌  Font downloader (NOT YET BUILT)
├── assets/fonts/   (empty — fonts need downloading)
├── data/           (gitignored — DB + images live here)
├── .gitignore      ✅
├── requirements.txt ✅
└── .env.example    ✅
```

### Setup (Once Code Is Complete)
```bash
cd instagram_automation
pip install -r requirements.txt
python scripts/download_fonts.py      # downloads Playfair + Montserrat from Google Fonts
cp .env.example .env                  # fill in your credentials
python main.py --generate 10          # generate 10 posts into queue
python main.py --preview              # render one image, open it locally to check
python main.py --post                 # (with DRY_RUN=true) test the full pipeline
python main.py --post                 # (with DRY_RUN=false) post for real
```

---

## What Still Needs to Be Built

### `image.py` — Pillow Renderer

Output: 1080×1080px JPEG, sRGB, quality=95.

**Pipeline:**
1. Pick a palette randomly from 4 options (in `config.py`)
2. Draw a gradient background (linear or diagonal — randomize direction)
3. Dynamic font sizing: start at 72pt, shrink by 4pt until quote fits in 65% of height with 100px padding
4. Draw text shadow (2px offset, semi-transparent dark) then main text centered
5. If `author` is set: draw attribution below in secondary font at 50% size
6. WCAG contrast check: sample average color in text region; if ratio < 4.5:1, add a semi-transparent scrim behind text only
7. Save as `data/images/{post_id}.jpg`
8. Call `db.update_image_path(post_id, path)`

**Fonts needed:**
- `assets/fonts/Playfair_Display-Bold.ttf` — primary quote font
- `assets/fonts/Montserrat-Light.ttf` — attribution/secondary font

**Key Pillow APIs:** `ImageDraw`, `ImageFont`, `ImageFilter`, `Image.new`, `multiline_text`

---

### `post.py` — instagrapi Posting

```python
def post_image(image_path: str, caption: str) -> str:
    # Returns ig_media_id on success, raises PostingError on failure
```

**Session management:**
- Load `data/session.json` on startup (avoids re-auth on every run)
- Save session after successful login
- On `LoginRequired`: fresh login → save → retry once
- On `ChallengeRequired`: log warning + raise (Instagram sent a verification code — manual fix needed)

**DRY_RUN mode:** if `config.DRY_RUN` is True, skip the API call and return `"dry_run_fake_id"`

---

### `main.py` — CLI Entry Point

```
python main.py --generate N    # generate N posts into DB queue
python main.py --preview       # render one queued post's image and open it
python main.py --post          # post the next queued item right now
python main.py --status        # print queue depth, last posted, counts
python main.py --run           # start the scheduler (Phase 2)
```

Use `argparse`. On `--generate`: call `generate.generate_batch(n)` then `image.render_all_queued()`.
On `--post`: call `db.get_next_queued()` → `post.post_image(...)` → `db.mark_posted(...)`.

---

### `scripts/download_fonts.py`

Downloads two fonts from Google Fonts GitHub mirror:

```
Playfair_Display → assets/fonts/Playfair_Display-Bold.ttf
Montserrat       → assets/fonts/Montserrat-Light.ttf
```

URLs (direct download from Google Fonts GitHub):
- `https://github.com/google/fonts/raw/main/ofl/playfairdisplay/PlayfairDisplay-Bold.ttf`
- `https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat-Light.ttf`

Use `requests.get(url)` + write bytes to file.

---

## Phase 2: Scheduler (Build After Phase 1 Works End-to-End)

Add `scheduler.py` using APScheduler (`BackgroundScheduler`, `MemoryJobStore`).

**Two jobs:**
- `post_job`: cron trigger at 7:30 AM + 7:45 PM (± 0–10 min random jitter), calls `post_next()`
- `maintenance_job`: interval every 2 hours, checks `db.queue_depth()`, calls `generate.generate_batch(10)` if below `MIN_QUEUE_SIZE`

`python main.py --run` starts the scheduler and blocks.

---

## Phase 3: Multiple Templates + Themes (Build After Phase 2)

- `templates/` directory: `gradient_card.py`, `dark_minimal.py`, `split_layout.py`, `texture_overlay.py`
- `themes.py`: 8 named themes (`sunrise_warm`, `midnight_blue`, `rose_gold`, `charcoal_minimal`, etc.) — each specifies palette, primary font, secondary font, template
- Each theme has a 3-post cooldown before reuse (track in DB or state file)
- Claude's JSON output includes a `theme_suggestion` field

---

## Content Strategy

### 6 Quote Styles (Rotate Round-Robin)
| Style | Description | Example |
|-------|-------------|---------|
| `stoic` | Classical wisdom, attributed or original | "You have power over your mind, not outside events." — Marcus Aurelius |
| `affirmation` | First-person present tense | "I choose progress over perfection every single day." |
| `challenge` | Second-person call-to-action | "Stop waiting for the right time. Start with what you have." |
| `micro_lesson` | One crisp insight | "The people who succeed don't quit when it's hard. They quit when it's done." |
| `question_hook` | Reflective rhetorical question | "What would you try if you knew failure wasn't permanent?" |
| `contrast` | Before/after or either/or structure | "Yesterday's mistakes. Today's lessons. Tomorrow's strength." |

Style state tracked in `data/style_state.txt` (index 0–5, cycles automatically).

### Hashtag Structure (30 per post)
- 5 mega-tags (10M+ posts): `#motivation #inspiration #mindset #quotes #success`
- 15 mid-tier (500K–5M): Claude generates based on quote topic
- 10 micro (under 500K): Claude generates, highly specific — best for Explore discovery on new accounts

---

## Environment Variables

```bash
# Required
ANTHROPIC_API_KEY=sk-ant-...
IG_USERNAME=your_ig_username
IG_PASSWORD=your_ig_password

# Behavior
DRY_RUN=true                      # set to false when ready to post for real
POSTS_PER_DAY=1                   # 1 during warmup, raise to 2-3 after month 1
POSTING_TIMEZONE=America/New_York
CLAUDE_MODEL=claude-sonnet-4-6
MIN_QUEUE_SIZE=10

# Paths (defaults are fine)
DB_PATH=data/instagram.db
IMAGES_DIR=data/images
IG_SESSION_FILE=data/session.json
```

---

## Verification Checklist

- [ ] `python main.py --generate 5` → DB has 5 queued posts
- [ ] `python main.py --preview` → image opens locally, looks clean and readable
- [ ] `python main.py --post` with `DRY_RUN=true` → logs success with fake media ID
- [ ] `python main.py --post` with `DRY_RUN=false` → real post appears on Instagram
- [ ] Second `--post` picks a different post (cycling works)
- [ ] After queue is empty, `--post` logs a clear warning

---

## Rollout Timeline

| Week | Action |
|------|--------|
| 1–2 | Post manually 1x/day using `--generate` + `--preview`. Build behavioral baseline. |
| 3–4 | Enable automation with `--run`. Keep `POSTS_PER_DAY=1`. |
| Month 2 | Raise to `POSTS_PER_DAY=2`. Add Phase 2 scheduler improvements. |
| Month 3+ | Add Phase 3 templates. Consider switching to Business account for analytics. |
