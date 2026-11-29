import html
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "music" / "inbox"
PROCESSED = INBOX / "processed"
TRACKS = ROOT / "music" / "tracks"
MUSIC_DIR = ROOT / "music"
IMAGES = ROOT / "assets" / "images"
FFMPEG = r"C:\ffmpeg\bin\ffmpeg.exe"

AUDIO_EXTS = {".wav", ".mp3", ".flac", ".m4a"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".webm"}

TAG_MAP = {
    "vocal": "Vocal",
    "vocals": "Vocal",
    "instrumental": "Instrumental",
    "calm": "Calm & Reflective",
    "reflective": "Calm & Reflective",
    "calm & reflective": "Calm & Reflective",
    "upbeat": "Upbeat & Groove",
    "groove": "Upbeat & Groove",
    "upbeat & groove": "Upbeat & Groove",
    "personal": "Personal & Romantic",
    "romantic": "Personal & Romantic",
    "personal & romantic": "Personal & Romantic",
    "heart": "Heart & Humanity",
    "humanity": "Heart & Humanity",
    "heart & humanity": "Heart & Humanity",
}


def extract_youtube_id(raw: str) -> str:
    val = raw.strip()
    m = re.search(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))([A-Za-z0-9_-]{11})", val)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", val):
        return val
    return ""


def parse_music_text(raw: str) -> tuple[str, str, list[str], bool, str]:
    lines = raw.splitlines()
    title = lines[0].strip() if lines else ""
    yt_id = ""
    tags: list[str] = []
    instrumental = False
    idx = 1
    while idx < len(lines):
        ln = lines[idx].strip()
        if re.match(r"^youtube\s*:", ln, re.I):
            yt_id = extract_youtube_id(re.sub(r"^youtube\s*:\s*", "", ln, flags=re.I))
            idx += 1
        elif re.match(r"^tags\s*:", ln, re.I):
            tag_str = re.sub(r"^tags\s*:\s*", "", ln, flags=re.I)
            for part in re.split(r"[,;|]+", tag_str):
                key = part.strip().lower()
                if key in TAG_MAP and TAG_MAP[key] not in tags:
                    tags.append(TAG_MAP[key])
            idx += 1
        elif re.match(r"^instrumental\s*:", ln, re.I):
            val = re.sub(r"^instrumental\s*:\s*", "", ln, flags=re.I).strip().lower()
            instrumental = val in ("true", "yes", "1")
            idx += 1
        elif ln == "" and idx == 1:
            break
        elif ln == "":
            idx += 1
            break
        else:
            break
    lyrics = "\n".join(lines[idx:]).strip()
    if instrumental or "Instrumental" in tags:
        instrumental = True
        if "Instrumental" not in tags:
            tags.insert(0, "Instrumental")
    elif lyrics and "Vocal" not in tags:
        tags.insert(0, "Vocal")
    return title, yt_id, tags, instrumental, lyrics


def fetch_youtube_thumbnail(yt_id: str, dest: Path) -> bool:
    import urllib.request
    tmp = dest.with_name(f"_tmp_{dest.name}")
    downloaded = False
    for res in ("maxresdefault", "hqdefault"):
        try:
            data = urllib.request.urlopen(f"https://i.ytimg.com/vi/{yt_id}/{res}.jpg", timeout=15).read()
            if len(data) > 5000:
                tmp.write_bytes(data)
                downloaded = True
                break
        except Exception:
            continue
    if not downloaded:
        return False
    try:
        proc = subprocess.run(
            [FFMPEG, "-loop", "1", "-t", "0.5", "-i", str(tmp), "-vf", "cropdetect=24:2:0", "-f", "null", "-"],
            capture_output=True, text=True, timeout=20,
        )
        crops = re.findall(r"crop=(\d+:\d+:\d+:\d+)", proc.stderr)
        if crops:
            run_ffmpeg(["-i", str(tmp), "-vf", f"crop={crops[-1]}", "-q:v", "2", str(dest)])
            tmp.unlink(missing_ok=True)
            return True
    except Exception:
        pass
    tmp.replace(dest)
    return True


def get_track_tags(stem: str) -> list[str]:
    meta_path = TRACKS / f"{stem}.json"
    if meta_path.exists():
        try:
            tags = json.loads(meta_path.read_text(encoding="utf-8")).get("tags", [])
            if isinstance(tags, list):
                return [str(t) for t in tags if t]
        except Exception:
            pass
    return []


SMALL_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "nor", "of", "on", "or", "the", "to", "with"}


def slugify(stem: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-") or "untitled"


def title_from_stem(stem: str) -> str:
    words = [w for w in re.split(r"[-_]+", stem) if w]
    return " ".join(
        w.capitalize() if (i == 0 or i == len(words) - 1 or w.lower() not in SMALL_WORDS) else w.lower()
        for i, w in enumerate(words)
    )


def detect_motion_in_video(video_path: Path) -> bool:
    """Return True if the video has real motion, False if it is a still image."""
    try:
        cmd = [
            FFMPEG, "-hide_banner", "-nostats",
            "-i", str(video_path),
            "-t", "6",
            "-vf", "mpdecimate,showinfo",
            "-f", "null", "-",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        kept_frames = res.stderr.count("n:")
        return kept_frames > 2
    except Exception:
        return True


def run_ffmpeg(args: list[str]) -> None:
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args]
    subprocess.run(cmd, check=True)


def process_inbox() -> int:
    INBOX.mkdir(parents=True, exist_ok=True)
    TRACKS.mkdir(parents=True, exist_ok=True)
    IMAGES.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)

    by_stem: dict[str, dict[str, Path]] = {}
    for p in INBOX.iterdir():
        if not p.is_file() or p.name.startswith("_"):
            continue
        ext = p.suffix.lower()
        entry = by_stem.setdefault(slugify(p.stem), {})
        if ext in AUDIO_EXTS:
            entry["audio"] = p
        elif ext in IMAGE_EXTS:
            entry["image"] = p
        elif ext in VIDEO_EXTS:
            entry["video"] = p
        elif ext == ".txt":
            entry["lyrics"] = p

    count = 0
    for stem, files in sorted(by_stem.items()):
        audio = files.get("audio")
        video = files.get("video")
        image = files.get("image")
        lyrics_file = files.get("lyrics")

        yt_id = ""
        parsed_title = ""
        parsed_tags: list[str] = []
        instrumental = False
        cleaned_lyrics = ""
        if lyrics_file:
            raw_txt = lyrics_file.read_text(encoding="utf-8", errors="ignore")
            parsed_title, yt_id, parsed_tags, instrumental, cleaned_lyrics = parse_music_text(raw_txt)

        out_mp4 = TRACKS / f"{stem}.mp4"
        out_mp3 = TRACKS / f"{stem}.mp3"

        if yt_id and not audio and not video:
            print(f"Importing YouTube track {stem} ({yt_id})...")
            if image:
                shutil.copy2(image, IMAGES / f"{stem}{image.suffix.lower()}")
                shutil.move(str(image), str(PROCESSED / image.name))
            else:
                fetch_youtube_thumbnail(yt_id, IMAGES / f"{stem}.jpg")
            meta_obj: dict[str, object] = {"youtube_id": yt_id, "added_at": time.time()}
            if parsed_title:
                meta_obj["title"] = parsed_title
            if parsed_tags:
                meta_obj["tags"] = parsed_tags
            if instrumental:
                meta_obj["instrumental"] = True
            (TRACKS / f"{stem}.json").write_text(json.dumps(meta_obj, indent=2), encoding="utf-8")
            if cleaned_lyrics:
                (TRACKS / f"{stem}.txt").write_text(cleaned_lyrics + "\n", encoding="utf-8")
            if lyrics_file:
                shutil.move(str(lyrics_file), str(PROCESSED / lyrics_file.name))
            count += 1
            continue

        if video and not audio:
            # Standalone MP4/video: auto-detect whether it has real motion or is a still image
            has_video = detect_motion_in_video(video)
            print(f"Importing {video.name} directly (no video re-encode needed)...")
            if video.suffix.lower() == ".mp4":
                shutil.copy2(video, out_mp4)
            else:
                run_ffmpeg(["-i", str(video), "-c:v", "libx264", "-c:a", "aac", "-b:a", "192k", str(out_mp4)])
            run_ffmpeg(["-i", str(video), "-vn", "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)])
            if image:
                shutil.copy2(image, IMAGES / f"{stem}{image.suffix.lower()}")
                shutil.move(str(image), str(PROCESSED / image.name))
            else:
                run_ffmpeg(["-i", str(video), "-ss", "00:00:01", "-vframes", "1", str(IMAGES / f"{stem}.jpg")])
            shutil.move(str(video), str(PROCESSED / video.name))
        elif audio and (video or image):
            visual = video or image
            has_video = visual.suffix.lower() in VIDEO_EXTS
            print(f"Building {out_mp4.name} from {visual.name} + {audio.name}...")
            if not has_video:
                run_ffmpeg([
                    "-loop", "1",
                    "-i", str(visual),
                    "-i", str(audio),
                    "-c:v", "libx264",
                    "-tune", "stillimage",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-pix_fmt", "yuv420p",
                    "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                    "-shortest",
                    str(out_mp4),
                ])
                shutil.copy2(visual, IMAGES / f"{stem}{visual.suffix.lower()}")
            else:
                run_ffmpeg([
                    "-stream_loop", "-1",
                    "-i", str(visual),
                    "-i", str(audio),
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    "-c:v", "libx264",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-pix_fmt", "yuv420p",
                    "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                    "-shortest",
                    str(out_mp4),
                ])
                if image:
                    shutil.copy2(image, IMAGES / f"{stem}{image.suffix.lower()}")
                    shutil.move(str(image), str(PROCESSED / image.name))
                else:
                    run_ffmpeg(["-i", str(visual), "-ss", "00:00:01", "-vframes", "1", str(IMAGES / f"{stem}.jpg")])

            if audio.suffix.lower() == ".mp3":
                shutil.copy2(audio, out_mp3)
            else:
                run_ffmpeg(["-i", str(audio), "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)])

            shutil.move(str(audio), str(PROCESSED / audio.name))
            shutil.move(str(visual), str(PROCESSED / visual.name))
        else:
            continue

        meta_obj = {"has_video": has_video, "added_at": time.time()}
        if parsed_tags:
            meta_obj["tags"] = parsed_tags
        if instrumental:
            meta_obj["instrumental"] = True
        (TRACKS / f"{stem}.json").write_text(
            json.dumps(meta_obj, indent=2), encoding="utf-8"
        )

        if "lyrics" in files:
            if cleaned_lyrics:
                (TRACKS / f"{stem}.txt").write_text(cleaned_lyrics + "\n", encoding="utf-8")
            shutil.move(str(files["lyrics"]), str(PROCESSED / files["lyrics"].name))

        count += 1

    return count


def optimize_existing_pngs() -> None:
    originals = IMAGES / "originals"
    originals.mkdir(parents=True, exist_ok=True)
    for png in list(IMAGES.glob("*.png")):
        if png.name.startswith("_"):
            continue
        jpg = IMAGES / f"{png.stem}.jpg"
        run_ffmpeg(["-i", str(png), "-vf", "scale='min(896,iw)':-2", "-q:v", "3", str(jpg)])
        shutil.move(str(png), str(originals / png.name))


def find_cover(stem: str, prefix: str) -> str:
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        if (IMAGES / f"{stem}{ext}").exists():
            return f"{prefix}assets/images/{stem}{ext}"
    return ""


def track_has_video(stem: str, has_mp4: bool, has_cover: bool) -> bool:
    meta_path = TRACKS / f"{stem}.json"
    if meta_path.exists():
        try:
            return bool(json.loads(meta_path.read_text(encoding="utf-8")).get("has_video", False))
        except Exception:
            pass
    return has_mp4 and not has_cover


def write_track_pages() -> list[str]:
    mp4s = {p.stem: p for p in sorted(TRACKS.glob("*.mp4"))}
    mp3s = {p.stem: p for p in sorted(TRACKS.glob("*.mp3"))}
    yt_ids: dict[str, str] = {}
    instrumentals: set[str] = set()
    for jp in sorted(TRACKS.glob("*.json")):
        try:
            meta = json.loads(jp.read_text(encoding="utf-8"))
            if meta.get("youtube_id"):
                yt_ids[jp.stem] = str(meta["youtube_id"])
            if meta.get("instrumental"):
                instrumentals.add(jp.stem)
        except Exception:
            pass

    def sort_key(stem: str) -> float:
        meta_path = TRACKS / f"{stem}.json"
        if meta_path.exists():
            try:
                added = json.loads(meta_path.read_text(encoding="utf-8")).get("added_at")
                if added is not None:
                    return float(added)
            except Exception:
                pass
        f = mp3s.get(stem) or mp4s.get(stem)
        return f.stat().st_mtime if f else 0.0

    stems = sorted(set(mp4s) | set(mp3s) | set(yt_ids), key=sort_key, reverse=True)

    for idx, stem in enumerate(stems):
        title = title_from_stem(stem)
        title_esc = html.escape(title)
        prev_stem = stems[idx - 1] if idx > 0 else None
        next_stem = stems[idx + 1] if idx + 1 < len(stems) else None
        prev_nav = (
            f'<a class="piece-nav-btn" href="{prev_stem}.html" title="{html.escape(title_from_stem(prev_stem))}">&larr; Previous Track</a>'
            if prev_stem
            else '<span class="piece-nav-btn is-disabled" aria-disabled="true">&larr; Previous Track</span>'
        )
        next_nav = (
            f'<a class="piece-nav-btn" href="{next_stem}.html" title="{html.escape(title_from_stem(next_stem))}">Next Track &rarr;</a>'
            if next_stem
            else '<span class="piece-nav-btn is-disabled" aria-disabled="true">Next Track &rarr;</span>'
        )
        desc_esc = html.escape(f"Listen to {title} by Marvin Snell (OsmoticPoet).")
        cover = find_cover(stem, "../")
        og_img = f"https://osmoticpoet.com/{cover.removeprefix('../')}" if cover else "https://osmoticpoet.com/assets/images/the-rooms-we-leave.jpg"
        mp4_src = f"tracks/{stem}.mp4" if stem in mp4s else ""
        mp3_src = f"tracks/{stem}.mp3" if stem in mp3s else ""
        has_video = track_has_video(stem, bool(mp4_src), bool(cover))

        lyrics_path = TRACKS / f"{stem}.txt"
        if lyrics_path.exists():
            lyrics_html = html.escape(lyrics_path.read_text(encoding="utf-8").strip())
            lyrics_cls = "poem-stanza"
        elif stem in instrumentals:
            lyrics_html = "Instrumental track — no lyrics."
            lyrics_cls = "poem-stanza muted"
        else:
            lyrics_html = "Lyrics not added yet."
            lyrics_cls = "poem-stanza muted"

        ld_json = json.dumps({
            "@context": "https://schema.org",
            "@type": "MusicRecording",
            "name": title,
            "url": f"https://osmoticpoet.com/music/{stem}.html",
            "image": og_img,
            "description": html.unescape(desc_esc),
            "byArtist": {"@type": "Person", "name": "Marvin Snell", "alternateName": "OsmoticPoet"},
        }, ensure_ascii=False)

        yt_id = yt_ids.get(stem, "")
        if yt_id:
            visual_html = f"""          <div class="video-embed">
            <iframe src="https://www.youtube-nocookie.com/embed/{html.escape(yt_id)}" title="{title_esc}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen loading="lazy"></iframe>
          </div>"""
            audio_html = ""
        elif has_video and mp4_src:
            poster = f' poster="{cover}"' if cover else ""
            visual_html = f"""          <video class="piece-video" controls controlsList="nodownload" oncontextmenu="return false;" preload="metadata"{poster}>
            <source src="{mp4_src}" type="video/mp4">
          </video>"""
            audio_html = ""
        else:
            visual_html = f'          <img class="piece-cover" src="{cover}" alt="{title_esc} cover art">' if cover else ""
            audio_src = mp3_src or mp4_src
            audio_html = f"""          <div class="audio-box">
            <div class="audio-box-label">Listen to Track (MP3)</div>
            <audio controls controlsList="nodownload" oncontextmenu="return false;" preload="metadata">
              <source src="{audio_src}" type="audio/mpeg">
            </audio>
          </div>""" if audio_src else ""

        page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title_esc} — OsmoticPoet</title>
  <meta name="description" content="{desc_esc}">
  <link rel="canonical" href="https://osmoticpoet.com/music/{stem}.html">
  <meta property="og:type" content="music.song">
  <meta property="og:title" content="{title_esc} — OsmoticPoet">
  <meta property="og:description" content="{desc_esc}">
  <meta property="og:url" content="https://osmoticpoet.com/music/{stem}.html">
  <meta property="og:image" content="{og_img}">
  <link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
  <link rel="icon" href="../assets/favicon-48x48.png" sizes="48x48" type="image/png">
  <link rel="icon" href="../favicon.ico" sizes="any">
  <link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
  <link rel="stylesheet" href="../css/styles.css?v=3">
  <script type="application/ld+json">{ld_json}</script>
</head>
<body>
  <header class="site-header">
    <div class="nav-inner">
      <a class="brand" href="../index.html">
        <img class="brand-logo" src="../assets/logo.svg" alt="" width="26" height="26" aria-hidden="true">
        <span>OsmoticPoet</span>
      </a>
      <button class="menu-toggle" type="button" aria-label="Toggle navigation">Menu</button>
      <ul class="nav-links">
        <li><a href="../index.html">Home</a></li>
        <li><a href="../poetry/index.html">Poetry</a></li>
        <li><a href="index.html" class="active">Music</a></li>
        <li><a href="../about/index.html">About</a></li>
          <li><a href="../privacy.html">Privacy</a></li>
      </ul>
    </div>
  </header>

  <main class="container">
    <section class="section">
      <a class="breadcrumb" href="index.html">&larr; Previous page</a>
      <div class="card piece-layout{' piece-layout--video' if yt_id else ''}">
        <div class="piece-media">
{visual_html}
{audio_html}
        </div>
        <div>
          <h1 class="piece-title">{title_esc}</h1>
          <p class="{lyrics_cls}">{lyrics_html}</p>
          <div class="vote-bar" data-vote-id="music/{stem}">
            <div class="vote-actions">
              <button class="vote-btn" type="button" data-vote="up" aria-label="Like"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg><span class="vote-count">0</span></button>
              <button class="vote-btn" type="button" data-vote="down" aria-label="Dislike"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/></svg><span class="vote-count">0</span></button>
            </div>
            <nav class="piece-nav" aria-label="Track navigation">
              {prev_nav}
              {next_nav}
            </nav>
          </div>
        </div>
      </div>
    </section>

    <section class="section" id="comments">
      <div class="section-head">
        <h2 class="section-title">Leave a Note</h2>
        <span class="section-link">Moderated before posting</span>
      </div>
      <div class="card">
        <form class="comment-form" id="comment-form" action="/api/note" method="POST">
          <input type="hidden" name="subject" value="Comment on Track: {title_esc}">
          <input type="checkbox" name="botcheck" style="display: none;" tabindex="-1" autocomplete="off">

          <div class="form-row">
            <div class="form-field">
              <label for="comment-name">Name</label>
              <input id="comment-name" name="name" type="text" placeholder="Your name" required>
            </div>
            <div class="form-field">
              <label for="comment-email">Email (optional)</label>
              <input id="comment-email" name="email" type="email" placeholder="you@example.com">
            </div>
          </div>

          <div class="form-field">
            <label for="comment-message">Comment</label>
            <textarea id="comment-message" name="message" placeholder="Share a thought..." required></textarea>
          </div>

          <label class="form-checkbox">
            <input type="checkbox" name="private" value="1">
            <span>Keep this note private (don&#x27;t publish)</span>
          </label>

          <div class="form-actions">
            <button class="btn btn-primary" type="submit">Send Comment</button>
            <span class="form-status" id="comment-status" aria-live="polite"></span>
          </div>
          <p class="form-disclaimer">Your email is optional, used only to reply to your note, and never shared or added to any mailing list. Prefer not to use the form? Email <a href="mailto:marvin@osmoticpoet.com">marvin@osmoticpoet.com</a> directly. &middot; <a href="../privacy.html">Privacy Policy</a></p>
        </form>
      </div>
    </section>

    <footer class="site-footer">
      <div>
        <p class="footer-brand">OsmoticPoet</p>
        <p class="footer-tagline">Words written for quiet hours, paired with sound.</p>
        <span class="footer-copy">&copy; 2026 Marvin Snell (OsmoticPoet). All rights reserved.</span>
      </div>
      <div>
        <p class="footer-heading">Explore</p>
        <ul class="footer-links">
          <li><a href="../index.html">Home</a></li>
          <li><a href="../poetry/index.html">Poetry</a></li>
          <li><a href="../music/index.html">Music</a></li>
          <li><a href="../about/index.html">About</a></li>
          <li><a href="../privacy.html">Privacy</a></li>
        </ul>
      </div>
    </footer>
  </main>

  <script src="../js/main.js?v=5" defer></script>
</body>
</html>
"""
        (MUSIC_DIR / f"{stem}.html").write_text(page, encoding="utf-8")

    return stems


def build_track_cards(stems: list[str], prefix: str, href_prefix: str, include_controls: bool = False) -> str:
    if not stems:
        return '        <p class="poem-stanza muted">No tracks yet.</p>'

    cards = []
    for idx, stem in enumerate(stems, start=1):
        title = html.escape(title_from_stem(stem))
        cover = find_cover(stem, prefix)
        img_html = f'\n          <img class="media-card-img" loading="lazy" decoding="async" src="{cover}" alt="{title} cover">' if cover else ""
        if include_controls:
            tags_attr = html.escape("|".join(get_track_tags(stem)))
            attrs = f' data-stem="{stem}" data-tags="{tags_attr}"'
            select_html = f'\n          <span class="card-select" role="checkbox" tabindex="0" aria-checked="false" aria-label="Save {title} to listening list" title="Save to Listening List">&#10003;</span>'
        else:
            attrs = ""
            select_html = ""
        cards.append(
            f"""        <a class="media-card" href="{href_prefix}{stem}.html"{attrs}>{select_html}{img_html}
          <div class="media-card-body">
              <h3 class="media-card-title">{title}</h3>
          </div>
        </a>"""
        )
    return "\n".join(cards)


def write_sitemap() -> None:
    base = "https://osmoticpoet.com"
    urls = [
        f"{base}/",
        f"{base}/poetry/",
        f"{base}/music/",
        f"{base}/about/",
        f"{base}/privacy.html",
    ]
    for folder in ("poetry", "music"):
        for p in sorted((ROOT / folder).glob("*.html")):
            if p.name != "index.html":
                urls.append(f"{base}/{folder}/{p.name}")
    entries = "\n".join(f"  <url><loc>{html.escape(u)}</loc></url>" for u in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{entries}\n</urlset>\n'
    (ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")


def replace_section(path: Path, start_marker: str, end_marker: str, new_body: str) -> None:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"({re.escape(start_marker)}\s*)(.*?)(\s*{re.escape(end_marker)})",
        re.DOTALL,
    )
    if not pattern.search(text):
        raise RuntimeError(f"Markers not found in {path}")
    path.write_text(pattern.sub(rf"\1{new_body}\3", text, count=1), encoding="utf-8")


def deploy_cloudflare() -> None:
    if not shutil.which("wrangler.cmd") and not shutil.which("wrangler"):
        return
    cmd_bin = "wrangler.cmd" if shutil.which("wrangler.cmd") else "wrangler"
    print("Deploying to https://osmoticpoet.com ...")
    subprocess.run([cmd_bin, "pages", "deploy", str(ROOT), "--project-name", "osmoticpoet", "--branch", "main"], check=True)


def git_push_if_configured() -> None:
    if not (ROOT / ".git").exists():
        print("Note: Git is not initialized here yet. Once you connect GitHub/Netlify/Cloudflare Pages, this script will auto-upload.")
        return
    remotes = subprocess.run(["git", "-C", str(ROOT), "remote"], capture_output=True, text=True)
    if not remotes.stdout.strip():
        print("Note: No git remote configured yet. Skipping upload.")
        return
    subprocess.run(["git", "-C", str(ROOT), "add", "."], check=True)
    status = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True)
    if status.stdout.strip():
        subprocess.run(["git", "-C", str(ROOT), "commit", "-m", "Update music tracks"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "pull", "--rebase"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "push"], check=True)
        print("Uploaded changes to remote website.")
    else:
        print("No changes to upload.")


if __name__ == "__main__":
    created = process_inbox()
    optimize_existing_pngs()
    stems = write_track_pages()
    replace_section(MUSIC_DIR / "index.html", "<!-- TRACKS_START -->", "<!-- TRACKS_END -->", build_track_cards(stems, "../", "", include_controls=True))
    replace_section(ROOT / "index.html", "<!-- HOME_TRACKS_START -->", "<!-- HOME_TRACKS_END -->", build_track_cards(stems[:4], "", "music/"))
    write_sitemap()
    print(f"Done. Processed {created} new track(s), generated {len(stems)} track page(s), and updated index.html + music/index.html.")
    git_push_if_configured()
    deploy_cloudflare()
