# OsmoticPoet — How to Add Poems & Music

Use **lowercase filenames with hyphens** (no spaces) and give matching files the **same name** before the extension.

### Cover Image Sizes (Cheat Sheet — also saved in `assets\images\_IMAGE-SIZES.txt`)
- **Poems:** **`896 × 1120`** (4:5 portrait, `.jpg` or `.png`)
- **Music (YouTube):** **`1280 × 720`** (16:9 landscape, `.jpg` or `.png`)

---

## 1. How to Add a New Song
1. Put your files into `F:\Poetry Website\music\inbox\`:
   - **YouTube track (recommended, saves storage):** Drop `my-song.txt` with the **title on line 1**, **`YouTube: <url>` on line 2**, and **`Tags: ...` on line 3** (see `_music-template.txt` in `music\inbox\`), plus optional lyrics and optional **`1280 × 720` (16:9 landscape)** `my-song.jpg` cover (if omitted, the YouTube thumbnail is fetched automatically).
   - **OR Already an `.mp4` (e.g. YouTube download):** Drop `my-song.mp4` (optional `my-song.png`/`.jpg` cover and `my-song.txt` lyrics)
   - **OR Audio + Image/Video:** `my-song.wav` (or `.mp3`) + `my-song.png` (or `.jpg`, `.mp4`), plus optional `my-song.txt` lyrics
2. Double-click **`publish-music.bat`** in `F:\Poetry Website\`.
3. What happens automatically:
   - FFmpeg creates `music/tracks/my-song.mp4` and `music/tracks/my-song.mp3`.
   - A dedicated page `music/my-song.html` is created (showing image + MP3 player underneath if you used an image, or video player inside the frame if you used a video, plus lyrics and a comment box).
   - `music/index.html` and the **4 newest** cards on `index.html` update automatically.
   - Your inbox files are moved to `music/inbox/processed/`.
   - Once you connect a live host via Git, it also auto-uploads (`git push`).
4. **To add or update lyrics on an existing song:** save `<song-name>.txt` (for example, `never-built-for-clouds.txt`) directly in `F:\Poetry Website\music\tracks\` and double-click **`publish-music.bat`**.
5. **To build a `1280 × 720` YouTube `.mp4` without DaVinci Resolve:**
   - **Single image:** Drop your `1280 × 720` image + `.mp4` (or `.mp3`/`.wav`) with matching names into `F:\Poetry Website\music\youtube-maker\`.
   - **Multi-image slideshow (slow zoom + crossfades):** Create a subfolder (e.g., `music\youtube-maker\the-room-we-leave\`) and drop numbered `1280 × 720` images (`01.jpg`–`07.jpg`) + your `.mp4`/`.mp3`/`.wav`.
   - Double-click **`make-youtube-mp4.bat`**. The finished `<song-name>-youtube.mp4` is saved to **`Desktop\YouTube-Uploads\`**; verify it, then delete the input files from `music\youtube-maker\`.
6. **To extract draft lyrics from an isolated vocal stem (`.wav` / `.mp3`):**
   - Drop your vocal stem files into **`C:\Users\orca\Desktop\Lyrics-Extractor\`** *(kept on Desktop so large `.wav` files never hit Cloudflare Pages' 25 MiB limit)*.
   - Double-click **`extract-lyrics.bat`** in `F:\Poetry Website\` (runs Whisper `large-v3` on your GPU via `ffmpeg` and saves a matching `.txt` with template header and pause breaks).
   - Review/format the stanzas (or paste the `.txt` into chat to clean up), then save as `F:\Poetry Website\music\tracks\<song-slug>.txt` and double-click **`publish-music.bat`**.

---

## 2. How to Add or Edit a Poem
1. **New poem (`F:\Poetry Website\poetry\inbox\`):**
   - Double-click **`new-poem.bat`** in `F:\Poetry Website\` (or copy `_poem-template.txt` in `poetry\inbox\`), enter the poem's filename (e.g. `autumn-rain`), and fill it in when it opens in Notepad++:
     - **Line 1:** Poem title
     - **Line 2:** `Tags: ...` (e.g., `Nature & Seasons, Life & Memory` — or short words like `nature, humor, faith, love, holiday, life`)
     - **Blank line, then poem stanzas**
     - **Optional at bottom:** `---` followed by `Author's Note:` and 1–5 short paragraphs (you can use `*Title*` for italics)
   - **Cover image (recommended):** `my-poem.jpg` (or `.png`, `.webp`)
   - **Audio reading (optional, for listening):** `my-poem.mp3` (or `.wav`) — if omitted, Kokoro TTS (`F:\kokoro-tts\narrate_all.py`) auto-narrates the Title + Poem only (skipping `Tags:` and `Author's Note:`).
2. **Edit an existing poem (`F:\Poetry Website\poetry\poems\<slug>.txt`):**
   - Open `poetry\poems\<slug>.txt` directly in Notepad/Notepad++ — it stays in the exact same filled-in template format (`Title`, `Tags:`, Poem, `---`, `Author's Note:`).
   - Edit the title, `Tags:`, poem lines, or `Author's Note:` and save.
3. Double-click **`publish-poetry.bat`** in `F:\Poetry Website\`.
4. What happens automatically:
   - `poetry/<slug>.html` is created/updated with the cover, MP3 player, full poem, optional **Author's Note**, collection pills, **More ...** related poems, and comment box.
   - `<slug>.json` syncs `Tags:` without resetting the poem's original publish date (`added_at`).
   - All 8 themed Collection pages, `poetry/index.html`, the **4 newest** cards on `index.html`, and `sitemap.xml` update automatically, then deploy to Cloudflare Pages.
   - Any new inbox files are moved to `poetry/inbox/processed/`.

---

---

## 3. How to Add or Replace an Image or Audio on an Existing Poem
1. Find the poem's exact **lowercase-with-hyphens** filename in `F:\Poetry Website\poetry\poems\` (for example, `spin.txt` or `what-the-morning-gives.txt`).
2. Drop the matching file into the right folder:
   - **Cover image (`896 × 1120` `.png` or `.jpg`):** put `what-the-morning-gives.png` into `F:\Poetry Website\assets\images\` *(if replacing an existing `.jpg` with a `.png`—or vice versa—delete the old one so only one image remains)*
   - **Audio reading (`.mp3`):** put `what-the-morning-gives.mp3` into `F:\Poetry Website\poetry\poems\`
3. Double-click **`publish-poetry.bat`**.

---

## 4. How to Remove a Poem
1. Delete `poetry/poems/<poem-name>.txt`, `poetry/poems/<poem-name>.json`, `poetry/poems/<poem-name>.mp3` (if present), `poetry/<poem-name>.html`, and its cover image in `assets/images/` *(unless that image is also used by a song in `music/`)*.
2. Double-click **`publish-poetry.bat`** to rebuild the pages and update `https://osmoticpoet.com`.

---

## 5. Comments & Reader Notes (Cloudflare Worker + D1)
- Every poem and song page has a **Leave a Note** form that posts to `/api/note`, handled by the `osmoticpoet-mailer` Cloudflare Worker (`mailer-worker/src/index.js`).
- Comments are emailed straight to `mgsnell201@gmail.com` via Cloudflare Email Sending (`notes@osmoticpoet.com`), with the poem or song title in the email subject.
- **Public vs. Private:**
  - If the visitor leaves **"Keep this note private (don't publish)"** unchecked (on poem/music pages), the note is saved as `pending` in the Cloudflare D1 database (`osmoticpoet-votes`, `notes` table) and your email includes one-click **Approve & Publish** and **Delete Note** links (`/api/note/moderate`).
  - If **"Keep this note private"** is checked (or on `about/index.html`), nothing is saved in D1 — it is only emailed to you.
  - Visitor email addresses are **never** stored in D1 or shown publicly.
- **Display on pages:** Approved notes load via `/api/notes?id=<piece_id>` above **Leave a Note** (showing the 5 newest notes plus a **Show older notes** button if there are more than 5; hidden when 0).
- **Worker deploy / D1 backup commands (if rebuilding from scratch):**
  - Redeploy Worker: `npx --prefix mailer-worker wrangler deploy --config mailer-worker\wrangler.toml`
  - Export D1 votes & comments backup: `npx wrangler d1 export osmoticpoet-votes --remote --output=d1-backup.sql`

---

## 6. Future Ideas — Reader Discovery & Reading List (Brainstorm / Planned)
How readers can narrow down ~500 poems and build their own reading session:

1. **Cover Checkboxes → "My Reading List"**
   - Each cover card on `/poetry/` (and `/music/`) has a subtle checkbox / bookmark icon in the corner.
   - Selected poems are saved in `localStorage` so they persist across visits.
   - A **`View Selected (N)`** + **`Clear`** bar lets readers filter the archive to only their checked poems.
   - Inside that Reading List, **`← Previous Poem`** / **`Next Poem →`** steps through only their selected poems, and **`← Previous page`** returns to their Reading List.
2. **Broad Category / Style Pills (Coarse Filter)**
   - 6–10 broad buckets at the top of `/poetry/` (for example: `All`, `Nature & Seasons`, `Holidays & Celebrations`, `Love & Longing`, `Humor & Wit`, `Faith & Reflection`, `Life & Memory`, `Short Reads`) stored in each poem's `poetry/poems/<stem>.json` file.
   - Shrinks ~500 poems down to ~30–60 in one click before readers check off favorites.
3. **"Surprise Me" (Random Poem) Button**
   - One-click button on `/poetry/` that opens a random poem for visitors who don't know where to start.
4. **"Start Here / Poet's Picks" Collection**
   - A small curated tab or shelf of 8–12 flagship poems so first-time visitors immediately experience your best work.
5. **Optional 1–2 Line Opening Teaser**
   - A brief preview of the poem's opening lines on hover or in a list view.

---

## 7. Automated Backups & Disaster Recovery
### Daily Automated Backup
- **`backup-site.bat`** (runs `scripts/backup_site.py`):
  1. Exports Cloudflare D1 (`osmoticpoet-votes` — both `votes` and `notes` tables) to `d1-backup.sql`.
  2. Zips the entire site (including `d1-backup.sql`, `HOW_TO_USE.md`, `mailer-worker/`, `scripts/`, poems, MP3s, and images, while skipping `.wrangler/`, `unsloth-tmp/`, `music/youtube-maker/`, and `backups/`) to Google Drive (`My Drive\Poetry-Website-Backups\osmoticpoet-YYYY-MM-DD.zip`).
  3. Keeps the **7 newest daily zips** and deletes older ones.
- **Schedule:** Windows Task Scheduler task **`OsmoticPoet Daily Backup`** runs daily at **8:30 PM** (with `StartWhenAvailable` enabled to catch up if the PC was off).
- `d1-backup.sql` and `backups/` are listed in `.gitignore` and `.cfignore` so they stay out of GitHub and public Cloudflare Pages deploys.

### Full Restore Checklist (Any PC / Any LLM)
1. Unzip the latest `osmoticpoet-YYYY-MM-DD.zip` into your project folder (e.g. `F:\Poetry Website\`).
2. Authenticate Wrangler (if on a new PC):
   `npx wrangler login`
3. Restore Cloudflare D1 (`votes` + `notes`):
   - *(If recreating the D1 database from scratch: run `npx wrangler d1 create osmoticpoet-votes` and update `database_id` in `mailer-worker\wrangler.toml`.)*
   - Import the backup: `npx wrangler d1 execute osmoticpoet-votes --remote --file=d1-backup.sql`
4. Deploy the backend Worker (`osmoticpoet-mailer`):
   `npx --prefix mailer-worker wrangler deploy --config mailer-worker\wrangler.toml`
5. Deploy the Cloudflare Pages site (`osmoticpoet`):
   `npx wrangler pages deploy . --project-name osmoticpoet`
6. *(Optional)* Push the restored folder to GitHub (`git push`).

---

## 8. SEO, Clean URLs & Poetry Collections
- **Clean extensionless URLs:** All internal links, `<link rel="canonical">`, `og:url`, JSON-LD `url`, and `sitemap.xml` use clean extensionless URLs (for example, `https://osmoticpoet.com/poetry/what-the-morning-gives` and `https://osmoticpoet.com/privacy`) to match Cloudflare Pages' automatic `.html` stripping and avoid Search Console "Page with redirect" warnings.
- **8 Themed Collection Pages (auto-generated by `publish_poetry.py`):**
  - `/poetry/childrens-halloween-poems`
  - `/poetry/christmas-poems`
  - `/poetry/funny-poems`
  - `/poetry/grief-and-memory-poems`
  - `/poetry/love-poems`
  - `/poetry/faith-poems`
  - `/poetry/nature-poems`
  - `/poetry/short-poems`
- **Individual Poem SEO:** Each poem page includes a theme-aware `<title>`, a word-boundary-trimmed `<meta name="description">` (prioritizing the opening of its **Author's Note** if present), `CreativeWork` JSON-LD with `genre` and `keywords`, clickable collection pills, and a **More ...** section linking to 3 related poems in its primary collection.
