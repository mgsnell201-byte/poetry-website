import html
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "poetry" / "inbox"
PROCESSED = INBOX / "processed"
POEMS_DIR = ROOT / "poetry"
POEMS_DATA = POEMS_DIR / "poems"
IMAGES = ROOT / "assets" / "images"
FFMPEG = r"C:\ffmpeg\bin\ffmpeg.exe"
KOKORO_PYTHON = Path(r"F:\kokoro-tts\.venv\Scripts\python.exe")
KOKORO_SCRIPT = Path(r"F:\kokoro-tts\narrate_all.py")

TEXT_EXTS = {".txt", ".md"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac"}

TAG_MAP = {
    "nature": "Nature & Seasons",
    "seasons": "Nature & Seasons",
    "nature & seasons": "Nature & Seasons",
    "nature & seasons poems": "Nature & Seasons",
    "holiday": "Holidays & Celebrations",
    "holidays": "Holidays & Celebrations",
    "celebrations": "Holidays & Celebrations",
    "holidays & celebrations": "Holidays & Celebrations",
    "christmas & holiday poems": "Holidays & Celebrations",
    "christmas": "Holidays & Celebrations",
    "halloween": "Holidays & Celebrations",
    "childrens halloween": "Holidays & Celebrations",
    "children's halloween": "Holidays & Celebrations",
    "childrens halloween poems": "Holidays & Celebrations",
    "children's halloween poems": "Holidays & Celebrations",
    "love": "Love & Longing",
    "longing": "Love & Longing",
    "love & longing": "Love & Longing",
    "love & longing poems": "Love & Longing",
    "humor": "Humor & Wit",
    "wit": "Humor & Wit",
    "humor & wit": "Humor & Wit",
    "funny & humorous poems": "Humor & Wit",
    "faith": "Faith & Reflection",
    "reflection": "Faith & Reflection",
    "faith & reflection": "Faith & Reflection",
    "faith & reflection poems": "Faith & Reflection",
    "life": "Life & Memory",
    "memory": "Life & Memory",
    "life & memory": "Life & Memory",
    "grief": "Life & Memory",
    "loss": "Life & Memory",
    "poems on grief & memory": "Life & Memory",
    "short": "Short Reads",
    "short reads": "Short Reads",
    "short poems": "Short Reads",
}

RAW_COLLECTION_TAGS = {
    "halloween": "childrens-halloween-poems",
    "childrens halloween": "childrens-halloween-poems",
    "children's halloween": "childrens-halloween-poems",
    "childrens halloween poems": "childrens-halloween-poems",
    "children's halloween poems": "childrens-halloween-poems",
    "christmas": "christmas-poems",
    "christmas & holiday poems": "christmas-poems",
    "holiday": "christmas-poems",
    "holidays & celebrations": "christmas-poems",
    "funny & humorous poems": "funny-poems",
    "humor & wit": "funny-poems",
    "humor": "funny-poems",
    "grief": "grief-and-memory-poems",
    "loss": "grief-and-memory-poems",
    "poems on grief & memory": "grief-and-memory-poems",
    "love & longing poems": "love-poems",
    "love & longing": "love-poems",
    "love": "love-poems",
    "faith & reflection poems": "faith-poems",
    "faith & reflection": "faith-poems",
    "faith": "faith-poems",
    "nature & seasons poems": "nature-poems",
    "nature & seasons": "nature-poems",
    "nature": "nature-poems",
    "short poems": "short-poems",
    "short reads": "short-poems",
    "short": "short-poems",
}

HALLOWEEN_RX = re.compile(
    r"\b(halloween|trick[- ]or[- ]treat|trick or tree-eat|ghoul|witch|witches|witching|witchfool|pumpkin|spooky|elfula|october 31st|hollow house)\b",
    re.I,
)
CHRISTMAS_RX = re.compile(
    r"\b(christmas|christmases|manger|santa|claus|bethlehem|yuletide|reindeer|humbug|christ.?s mass)\b",
    re.I,
)
GRIEF_RX = re.compile(
    r"\b(grief|mourn|mourning|funeral|grave|graves|coffin|widow|bereave|passed away|empty chair|empty rooms|long goodbye)\b",
    re.I,
)

COLLECTIONS = [
    {
        "slug": "childrens-halloween-poems",
        "title": "Children's Halloween Poems",
        "short": "Halloween",
        "meta_title": "Children's Halloween Poems | OsmoticPoet",
        "description": "Fun, spooky, and kid-friendly Halloween poems by Marvin Snell (OsmoticPoet) — witches, ghosts, trick-or-treating, and October nights.",
        "intro": "A collection of playful, spooky, and kid-friendly Halloween poems — from witches and ghosts to trick-or-treating adventures.",
    },
    {
        "slug": "christmas-poems",
        "title": "Christmas & Holiday Poems",
        "short": "Christmas",
        "meta_title": "Christmas & Holiday Poems | OsmoticPoet",
        "description": "Heartfelt, reflective, and humorous Christmas and holiday poems by Marvin Snell (OsmoticPoet).",
        "intro": "Christmas, winter, and holiday poems exploring quiet wonder, memory, family traditions, and seasonal humor.",
    },
    {
        "slug": "funny-poems",
        "title": "Funny & Humorous Poems",
        "short": "Humor & Wit",
        "meta_title": "Funny & Humorous Poems | OsmoticPoet",
        "description": "Witty, lighthearted, and satirical poems about everyday life by Marvin Snell (OsmoticPoet).",
        "intro": "Lighthearted verse, wordplay, and dry observations on everyday absurdities.",
    },
    {
        "slug": "grief-and-memory-poems",
        "title": "Poems on Grief & Memory",
        "short": "Grief & Memory",
        "meta_title": "Poems on Grief, Loss & Memory | OsmoticPoet",
        "description": "Reflective poems on grief, loss, remembrance, and the quiet rooms we leave behind by Marvin Snell (OsmoticPoet).",
        "intro": "Quiet, honest poems about loss, remembrance, and holding onto what endures after someone is gone.",
    },
    {
        "slug": "love-poems",
        "title": "Love & Longing Poems",
        "short": "Love & Longing",
        "meta_title": "Love & Longing Poems | OsmoticPoet",
        "description": "Poems about love, devotion, longing, and quiet intimacy by Marvin Snell (OsmoticPoet).",
        "intro": "Poems of devotion, longing, and the quiet moments that bind two lives together.",
    },
    {
        "slug": "faith-poems",
        "title": "Faith & Reflection Poems",
        "short": "Faith & Reflection",
        "meta_title": "Faith & Reflection Poems | OsmoticPoet",
        "description": "Spiritual and contemplative poems on faith, prayer, doubt, and grace by Marvin Snell (OsmoticPoet).",
        "intro": "Contemplative verse on faith, prayer, quiet doubt, and searching for grace.",
    },
    {
        "slug": "nature-poems",
        "title": "Nature & Seasons Poems",
        "short": "Nature & Seasons",
        "meta_title": "Nature & Seasons Poems | OsmoticPoet",
        "description": "Poems inspired by nature, changing seasons, rivers, forests, and twilight skies by Marvin Snell (OsmoticPoet).",
        "intro": "Verse rooted in the natural world — shifting seasons, quiet woods, and open skies.",
    },
    {
        "slug": "short-poems",
        "title": "Short Poems",
        "short": "Short Reads",
        "meta_title": "Short Poems & Quick Reads | OsmoticPoet",
        "description": "Concise, memorable short poems you can read in under a minute by Marvin Snell (OsmoticPoet).",
        "intro": "Brief, concentrated poems written to be read in a single quiet breath.",
    },
]


def clean_snippet(body: str, max_len: int = 135) -> str:
    text = " ".join(ln.strip() for ln in body.splitlines() if ln.strip())
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}..."


def get_poem_collections(stem: str, title: str, body: str, tags: list[str], raw_tags: list[str] | None = None) -> list[dict[str, str]]:
    haystack = f"{stem.replace('-', ' ')} {title} {body}"
    title_text = f"{stem.replace('-', ' ')} {title}"
    matched: list[dict[str, str]] = []
    explicit_slugs = {RAW_COLLECTION_TAGS[k] for k in (raw_tags or []) if k in RAW_COLLECTION_TAGS}

    def add(slug: str) -> None:
        c = next(col for col in COLLECTIONS if col["slug"] == slug)
        if c not in matched:
            matched.append(c)

    if explicit_slugs:
        for slug in explicit_slugs:
            add(slug)
        if "Short Reads" in tags:
            add("short-poems")
        return matched

    if HALLOWEEN_RX.search(title_text) or len(HALLOWEEN_RX.findall(haystack)) >= 2:
        add("childrens-halloween-poems")
    if CHRISTMAS_RX.search(title_text) or len(CHRISTMAS_RX.findall(haystack)) >= 2:
        add("christmas-poems")
    if "Humor & Wit" in tags:
        add("funny-poems")
    if GRIEF_RX.search(title_text) or len(GRIEF_RX.findall(haystack)) >= 2:
        add("grief-and-memory-poems")
    if "Love & Longing" in tags:
        add("love-poems")
    if "Faith & Reflection" in tags:
        add("faith-poems")
    if "Nature & Seasons" in tags:
        add("nature-poems")
    if "Short Reads" in tags:
        add("short-poems")
    return matched


def parse_poem_file(raw: str, default_title: str = "") -> tuple[str, bool, list[str], str, str]:
    """Parse a template-format poem .txt into (title, has_tags_line, tags, body, inline_note)."""
    lines = raw.strip().splitlines()
    title = lines[0].strip() if lines else default_title
    rest = lines[1:] if len(lines) > 1 else []

    has_tags_line = False
    tags: list[str] = []
    raw_tags: list[str] = []
    if rest and re.match(r"^\s*tags\s*:", rest[0], re.I):
        has_tags_line = True
        tag_str = re.sub(r"^\s*tags\s*:\s*", "", rest[0], flags=re.I)
        for part in re.split(r"[,;|]+", tag_str):
            key = part.strip().lower()
            if key:
                raw_tags.append(key)
            if key in TAG_MAP and TAG_MAP[key] not in tags:
                tags.append(TAG_MAP[key])
        rest = rest[1:]

    body_lines: list[str] = []
    note_lines: list[str] = []
    in_note = False
    for ln in rest:
        if ln.lstrip().startswith("#"):
            continue
        if not in_note and re.match(r"^\s*(categories|pills)\s*:\s*$", ln, re.I):
            has_tags_line = True
            continue
        if not in_note:
            chk = re.match(r"^\s*\[([^\]]*)\]\s*(.+?)\s*$", ln)
            if chk:
                has_tags_line = True
                mark = chk.group(1).strip().lower()
                if mark in ("x", "✓", "✔", "1", "yes"):
                    key = chk.group(2).strip().lower()
                    if key:
                        raw_tags.append(key)
                    if key in TAG_MAP and TAG_MAP[key] not in tags:
                        tags.append(TAG_MAP[key])
                continue
        if not in_note and (re.match(r"^\s*---\s*$", ln) or re.match(r"^\s*author'?s?\s*note\s*:", ln, re.I)):
            in_note = True
            if re.match(r"^\s*author'?s?\s*note\s*:", ln, re.I):
                after = re.sub(r"^\s*author'?s?\s*note\s*:\s*", "", ln, flags=re.I).strip()
                if after:
                    note_lines.append(after)
            continue
        if in_note:
            if not note_lines and re.match(r"^\s*author'?s?\s*note\s*:", ln, re.I):
                after = re.sub(r"^\s*author'?s?\s*note\s*:\s*", "", ln, flags=re.I).strip()
                if after:
                    note_lines.append(after)
            else:
                note_lines.append(ln)
        else:
            body_lines.append(ln)

    body = "\n".join(body_lines).strip()
    non_empty_body = [ln for ln in body_lines if ln.strip()]
    if len(non_empty_body) <= 14 and "Short Reads" not in tags:
        tags.append("Short Reads")
    inline_note = "\n".join(note_lines).strip()
    return title, has_tags_line, tags, body, inline_note


def parse_raw_tags_from_text(raw: str) -> list[str]:
    lines = raw.strip().splitlines()
    out: list[str] = []
    if len(lines) >= 2 and re.match(r"^\s*tags\s*:", lines[1], re.I):
        tag_str = re.sub(r"^\s*tags\s*:\s*", "", lines[1], flags=re.I)
        out.extend(part.strip().lower() for part in re.split(r"[,;|]+", tag_str) if part.strip())
    for ln in lines[1:]:
        if re.match(r"^\s*---\s*$", ln):
            break
        chk = re.match(r"^\s*\[([^\]]*)\]\s*(.+?)\s*$", ln)
        if chk and chk.group(1).strip().lower() in ("x", "✓", "✔", "1", "yes"):
            out.append(chk.group(2).strip().lower())
    return out


def sync_poem_json(stem: str, tags: list[str]) -> None:
    meta_path = POEMS_DATA / f"{stem}.json"
    meta: dict[str, object] = {}
    if meta_path.exists():
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        except Exception:
            pass
    if "added_at" not in meta:
        meta["added_at"] = time.time()
    deduped = list(dict.fromkeys(tags))
    if deduped:
        meta["tags"] = deduped
    elif "tags" in meta:
        del meta["tags"]
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def title_from_stem(stem: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", stem) if w)


def run_ffmpeg(args: list[str]) -> None:
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *args]
    subprocess.run(cmd, check=True)


def process_inbox() -> int:
    INBOX.mkdir(parents=True, exist_ok=True)
    POEMS_DATA.mkdir(parents=True, exist_ok=True)
    IMAGES.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)

    by_stem: dict[str, dict[str, Path]] = {}
    for p in INBOX.iterdir():
        if not p.is_file() or p.name.startswith("_"):
            continue
        ext = p.suffix.lower()
        entry = by_stem.setdefault(p.stem, {})
        if ext in TEXT_EXTS:
            entry["text"] = p
        elif ext in IMAGE_EXTS:
            entry["image"] = p
        elif ext in AUDIO_EXTS:
            entry["audio"] = p

    count = 0
    for stem, files in sorted(by_stem.items()):
        text_file = files.get("text")
        if not text_file:
            continue

        raw_text = text_file.read_text(encoding="utf-8", errors="ignore")
        _title, _has_tags, parsed_tags, _body, _note = parse_poem_file(raw_text, title_from_stem(stem))
        (POEMS_DATA / f"{stem}.txt").write_text(raw_text.strip() + "\n", encoding="utf-8")
        shutil.move(str(text_file), str(PROCESSED / text_file.name))

        if "image" in files:
            img = files["image"]
            shutil.copy2(img, IMAGES / img.name)
            shutil.move(str(img), str(PROCESSED / img.name))

        if "audio" in files:
            aud = files["audio"]
            out_mp3 = POEMS_DATA / f"{stem}.mp3"
            if aud.suffix.lower() == ".mp3":
                shutil.copy2(aud, out_mp3)
            else:
                run_ffmpeg(["-i", str(aud), "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)])
            shutil.move(str(aud), str(PROCESSED / aud.name))

        sync_poem_json(stem, parsed_tags)
        count += 1

    return count


def poem_txt_files() -> list[Path]:
    """Return sorted poem .txt files, excluding companion *.note.txt files."""
    return [p for p in sorted(POEMS_DATA.glob("*.txt")) if not p.name.endswith(".note.txt")]


def narrate_missing_poems() -> None:
    missing = [p for p in poem_txt_files() if not (POEMS_DATA / f"{p.stem}.mp3").exists()]
    if not missing:
        return
    if not KOKORO_PYTHON.exists() or not KOKORO_SCRIPT.exists():
        print("Note: Kokoro TTS not found; skipping auto-narration.")
        return
    print(f"Narrating {len(missing)} poem(s) via Kokoro TTS...")
    subprocess.run([str(KOKORO_PYTHON), str(KOKORO_SCRIPT)], check=True)


def optimize_existing_pngs() -> None:
    originals = IMAGES / "originals"
    originals.mkdir(parents=True, exist_ok=True)
    for png in list(IMAGES.glob("*.png")):
        if png.name.startswith("_"):
            continue
        jpg = IMAGES / f"{png.stem}.jpg"
        run_ffmpeg(["-i", str(png), "-vf", "scale='min(896,iw)':-2", "-q:v", "3", str(jpg)])
        shutil.move(str(png), str(originals / png.name))


def format_note_html(raw_note: str) -> str:
    paras = [p.strip() for p in re.split(r"\n\s*\n", raw_note.strip()) if p.strip()]
    out = []
    for p in paras:
        esc = html.escape(" ".join(p.splitlines()))
        esc = re.sub(r"\*(.+?)\*", r"<em>\1</em>", esc)
        out.append(f'        <p style="margin: 0 0 14px; line-height: 1.7; color: var(--text);">{esc}</p>')
    if out:
        out[-1] = out[-1].replace("margin: 0 0 14px;", "margin: 0;")
    return "\n".join(out)


def get_poem_tags(stem: str) -> list[str]:
    meta_path = POEMS_DATA / f"{stem}.json"
    if meta_path.exists():
        try:
            tags = json.loads(meta_path.read_text(encoding="utf-8")).get("tags", [])
            if isinstance(tags, list):
                return [str(t) for t in tags if t]
        except Exception:
            pass
    return []


def find_cover(stem: str, prefix: str) -> str:
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        if (IMAGES / f"{stem}{ext}").exists():
            return f"{prefix}assets/images/{stem}{ext}"
    if (IMAGES / "_poem-default.png").exists():
        return f"{prefix}assets/images/_poem-default.png"
    return ""


def write_poem_pages() -> list[tuple[str, str]]:
    txt_files = {p.stem: p for p in poem_txt_files()}

    def sort_key(stem: str) -> float:
        meta_path = POEMS_DATA / f"{stem}.json"
        if meta_path.exists():
            try:
                added = json.loads(meta_path.read_text(encoding="utf-8")).get("added_at")
                if added is not None:
                    return float(added)
            except Exception:
                pass
        return txt_files[stem].stat().st_mtime

    stems = sorted(txt_files.keys(), key=sort_key, reverse=True)
    parsed: list[tuple[str, str, str, list[str], list[dict[str, str]], str]] = []
    collection_map: dict[str, list[tuple[str, str]]] = {c["slug"]: [] for c in COLLECTIONS}
    for stem in stems:
        raw = txt_files[stem].read_text(encoding="utf-8").strip()
        title, has_tags_line, parsed_tags, body, inline_note = parse_poem_file(raw, title_from_stem(stem))
        if has_tags_line:
            sync_poem_json(stem, parsed_tags)
            tags = parsed_tags
        else:
            tags = get_poem_tags(stem)
        raw_tags = parse_raw_tags_from_text(raw)
        cols = get_poem_collections(stem, title, body, tags, raw_tags)
        for c in cols:
            collection_map[c["slug"]].append((stem, title))
        parsed.append((stem, title, body, tags, cols, inline_note))

    results: list[tuple[str, str]] = []

    for idx, (stem, title, body, tags, cols, inline_note) in enumerate(parsed):
        title_esc = html.escape(title)
        body_esc = html.escape(body)
        prev_poem = parsed[idx - 1] if idx > 0 else None
        next_poem = parsed[idx + 1] if idx + 1 < len(parsed) else None
        prev_nav = (
            f'<a class="piece-nav-btn" href="{prev_poem[0]}" title="{html.escape(prev_poem[1])}">&larr; Previous Poem</a>'
            if prev_poem
            else '<span class="piece-nav-btn is-disabled" aria-disabled="true">&larr; Previous Poem</span>'
        )
        next_nav = (
            f'<a class="piece-nav-btn" href="{next_poem[0]}" title="{html.escape(next_poem[1])}">Next Poem &rarr;</a>'
            if next_poem
            else '<span class="piece-nav-btn is-disabled" aria-disabled="true">Next Poem &rarr;</span>'
        )
        note_path = POEMS_DATA / f"{stem}.note.txt"
        raw_note = inline_note or (note_path.read_text(encoding="utf-8").strip() if note_path.exists() else "")
        snippet = clean_snippet(body, 125)
        primary_col = cols[0] if cols else None
        if raw_note:
            note_plain = re.sub(r"\*(.+?)\*", r"\1", " ".join(raw_note.splitlines()))
            desc_raw = clean_snippet(note_plain, 155)
        elif primary_col:
            cand_title = f"{title} — {primary_col['short']} Poem | OsmoticPoet"
            desc_raw = f"{title} — A {primary_col['short'].lower()} poem by OsmoticPoet. {snippet}" if snippet else f"{title} — A {primary_col['short'].lower()} poem by Marvin Snell (OsmoticPoet)."
        else:
            desc_raw = f"{title} — {snippet}" if snippet else f"{title} by Marvin Snell (OsmoticPoet)."

        if primary_col:
            cand_title = f"{title} — {primary_col['short']} Poem | OsmoticPoet"
            page_title = cand_title if len(cand_title) <= 68 else f"{title} | OsmoticPoet"
        else:
            page_title = f"{title} | OsmoticPoet"
        page_title_esc = html.escape(page_title)
        desc_esc = html.escape(desc_raw[:160].rsplit(" ", 1)[0] if len(desc_raw) > 160 else desc_raw)
        cover = find_cover(stem, "../")
        og_img = f"https://osmoticpoet.com/{cover.removeprefix('../')}" if cover else "https://osmoticpoet.com/assets/images/_poem-default.png"
        mp3_exists = (POEMS_DATA / f"{stem}.mp3").exists()
        genres = [c["title"] for c in cols] or tags or ["Poetry"]
        ld_json = json.dumps({
            "@context": "https://schema.org",
            "@type": "CreativeWork",
            "name": title,
            "url": f"https://osmoticpoet.com/poetry/{stem}",
            "image": og_img,
            "description": desc_raw[:160],
            "inLanguage": "en",
            "genre": genres,
            "keywords": ", ".join(dict.fromkeys([*genres, *tags, "poetry", "poem"])),
            "author": {"@type": "Person", "name": "Marvin Snell", "alternateName": "OsmoticPoet"},
        }, ensure_ascii=False)

        img_html = f'          <img class="piece-cover" src="{cover}" alt="{title_esc} illustration">' if cover else ""
        if mp3_exists:
            audio_html = f"""          <div class="audio-box">
            <div class="audio-box-label">Listen to Poem (MP3)</div>
            <audio controls controlsList="nodownload" oncontextmenu="return false;" preload="metadata">
              <source src="poems/{stem}.mp3" type="audio/mpeg">
            </audio>
          </div>"""
        else:
            audio_html = f"""          <div class="audio-box">
            <div class="audio-box-label">Listen to Poem (MP3)</div>
            <p class="audio-note">Audio reading slot ready for <code>poetry/poems/{stem}.mp3</code>.</p>
          </div>"""

        theme_pills = ""
        if cols:
            links = "\n              ".join(
                f'<a class="filter-pill" href="{c["slug"]}">{html.escape(c["title"])}</a>'
                for c in cols
            )
            theme_pills = f'\n          <div class="filter-bar" style="margin: 18px 0 0;" aria-label="Poem collections">\n              {links}\n          </div>'

        author_note_section = ""
        if raw_note:
            note_body = format_note_html(raw_note)
            author_note_section = f"""
    <section class="section" aria-label="Author's Note">
      <div class="section-head">
        <h2 class="section-title">Author&#x27;s Note</h2>
      </div>
      <div class="card">
{note_body}
      </div>
    </section>
"""

        related_section = ""
        if primary_col:
            related_items = [(s, t) for s, t in collection_map[primary_col["slug"]] if s != stem][:3]
            if related_items:
                rel_cards = build_poem_cards(related_items, "../", "")
                related_section = f"""
    <section class="section">
      <div class="section-head">
        <h2 class="section-title">More {html.escape(primary_col["title"])}</h2>
        <a class="section-link" href="{primary_col["slug"]}">View all &rarr;</a>
      </div>
      <div class="media-grid media-grid--compact">
{rel_cards}
      </div>
    </section>
"""

        page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{page_title_esc}</title>
  <meta name="description" content="{desc_esc}">
  <link rel="canonical" href="https://osmoticpoet.com/poetry/{stem}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{page_title_esc}">
  <meta property="og:description" content="{desc_esc}">
  <meta property="og:url" content="https://osmoticpoet.com/poetry/{stem}">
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
      <a class="brand" href="../">
        <img class="brand-logo" src="../assets/logo.svg" alt="" width="26" height="26" aria-hidden="true">
        <span>OsmoticPoet</span>
      </a>
      <button class="menu-toggle" type="button" aria-label="Toggle navigation">Menu</button>
      <ul class="nav-links">
        <li><a href="../">Home</a></li>
        <li><a href="./" class="active">Poetry</a></li>
        <li><a href="../music/">Music</a></li>
        <li><a href="../about/">About</a></li>
          <li><a href="../privacy">Privacy</a></li>
      </ul>
    </div>
  </header>

  <main class="container">
    <section class="section">
      <a class="breadcrumb" href="./">&larr; Previous page</a>
      <div class="card piece-layout">
        <div class="piece-media">
{img_html}
{audio_html}
        </div>
        <div>
          <h1 class="piece-title">{title_esc}</h1>
          <p class="poem-stanza">{body_esc}</p>
          <div class="vote-bar" data-vote-id="poetry/{stem}">
            <div class="vote-actions">
              <button class="vote-btn" type="button" data-vote="up" aria-label="Like"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg><span class="vote-count">0</span></button>
              <button class="vote-btn" type="button" data-vote="down" aria-label="Dislike"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/></svg><span class="vote-count">0</span></button>
            </div>
            <nav class="piece-nav" aria-label="Poem navigation">
              {prev_nav}
              {next_nav}
            </nav>
          </div>{theme_pills}
        </div>
      </div>
    </section>
{author_note_section}{related_section}
    <section class="section" id="comments">
      <div class="section-head">
        <h2 class="section-title">Leave a Note</h2>
        <span class="section-link">Moderated before posting</span>
      </div>
      <div class="card">
        <form class="comment-form" id="comment-form" action="/api/note" method="POST">
          <input type="hidden" name="subject" value="Comment on Poem: {title_esc}">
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
          <p class="form-disclaimer">Your email is optional, used only to reply to your note, and never shared or added to any mailing list. Prefer not to use the form? Email <a href="mailto:marvin@osmoticpoet.com">marvin@osmoticpoet.com</a> directly. &middot; <a href="../privacy">Privacy Policy</a></p>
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
          <li><a href="../">Home</a></li>
          <li><a href="../poetry/">Poetry</a></li>
          <li><a href="../music/">Music</a></li>
          <li><a href="../about/">About</a></li>
          <li><a href="../privacy">Privacy</a></li>
        </ul>
      </div>
    </footer>
  </main>

  <script src="../js/main.js?v=5" defer></script>
</body>
</html>
"""
        (POEMS_DIR / f"{stem}.html").write_text(page, encoding="utf-8")
        results.append((stem, title))

    write_collection_pages(collection_map)
    return results


def build_collections_bar(collection_map: dict[str, list[tuple[str, str]]]) -> str:
    links = []
    for col in COLLECTIONS:
        count = len(collection_map.get(col["slug"], []))
        if count:
            links.append(
                f'        <a class="filter-pill" href="{col["slug"]}">{html.escape(col["title"])} ({count})</a>'
            )
    return "\n".join(links)


def write_collection_pages(collection_map: dict[str, list[tuple[str, str]]]) -> None:
    for col in COLLECTIONS:
        slug = col["slug"]
        items = collection_map.get(slug, [])
        if not items:
            continue
        title_esc = html.escape(col["title"])
        meta_title_esc = html.escape(col["meta_title"])
        desc_esc = html.escape(col["description"])
        intro_esc = html.escape(col["intro"])
        cards_html = build_poem_cards(items, "../", "")
        other_links = "\n        ".join(
            f'<a class="filter-pill" href="{c["slug"]}">{html.escape(c["title"])}</a>'
            for c in COLLECTIONS
            if c["slug"] != slug and collection_map.get(c["slug"])
        )
        ld_json = json.dumps({
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": col["title"],
            "url": f"https://osmoticpoet.com/poetry/{slug}",
            "description": col["description"],
            "inLanguage": "en",
            "author": {"@type": "Person", "name": "Marvin Snell", "alternateName": "OsmoticPoet"},
        }, ensure_ascii=False)
        page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{meta_title_esc}</title>
  <meta name="description" content="{desc_esc}">
  <link rel="canonical" href="https://osmoticpoet.com/poetry/{slug}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{meta_title_esc}">
  <meta property="og:description" content="{desc_esc}">
  <meta property="og:url" content="https://osmoticpoet.com/poetry/{slug}">
  <meta property="og:image" content="https://osmoticpoet.com/assets/images/_poem-default.png">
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
      <a class="brand" href="../">
        <img class="brand-logo" src="../assets/logo.svg" alt="" width="26" height="26" aria-hidden="true">
        <span>OsmoticPoet</span>
      </a>
      <button class="menu-toggle" type="button" aria-label="Toggle navigation">Menu</button>
      <ul class="nav-links">
        <li><a href="../">Home</a></li>
        <li><a href="./" class="active">Poetry</a></li>
        <li><a href="../music/">Music</a></li>
        <li><a href="../about/">About</a></li>
        <li><a href="../privacy">Privacy</a></li>
      </ul>
    </div>
  </header>

  <main class="container">
    <section class="hero">
      <span class="eyebrow">Poetry Collection &middot; {len(items)} Poems</span>
      <h1>{title_esc}</h1>
      <p class="hero-lead">{intro_esc}</p>
      <div class="filter-bar" style="margin-top: 20px;" aria-label="Other poetry collections">
        <a class="filter-pill" href="./">&larr; All Poems</a>
        {other_links}
      </div>
    </section>

    <section class="section">
      <div class="media-grid media-grid--compact">
{cards_html}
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
          <li><a href="../">Home</a></li>
          <li><a href="../poetry/">Poetry</a></li>
          <li><a href="../music/">Music</a></li>
          <li><a href="../about/">About</a></li>
          <li><a href="../privacy">Privacy</a></li>
        </ul>
      </div>
    </footer>
  </main>

  <script src="../js/main.js?v=5" defer></script>
</body>
</html>
"""
        (POEMS_DIR / f"{slug}.html").write_text(page, encoding="utf-8")

    if (POEMS_DIR / "index.html").exists():
        text = (POEMS_DIR / "index.html").read_text(encoding="utf-8")
        if "<!-- COLLECTIONS_START -->" in text:
            replace_section(
                POEMS_DIR / "index.html",
                "<!-- COLLECTIONS_START -->",
                "<!-- COLLECTIONS_END -->",
                build_collections_bar(collection_map),
            )


def build_poem_cards(items: list[tuple[str, str]], prefix: str, href_prefix: str, include_controls: bool = False) -> str:
    if not items:
        return '        <p class="poem-stanza muted">No poems yet.</p>'

    cards = []
    for num, (stem, title) in enumerate(items, start=1):
        title_esc = html.escape(title)
        cover = find_cover(stem, prefix)
        img_html = f'\n          <img class="media-card-img" loading="lazy" decoding="async" src="{cover}" alt="{title_esc} cover">' if cover else ""
        if include_controls:
            tags_attr = html.escape("|".join(get_poem_tags(stem)))
            attrs = f' data-stem="{stem}" data-tags="{tags_attr}"'
            select_html = f'\n          <span class="card-select" role="checkbox" tabindex="0" aria-checked="false" aria-label="Save {title_esc} to reading list" title="Save to Reading List">&#10003;</span>'
        else:
            attrs = ""
            select_html = ""
        cards.append(
            f"""        <a class="media-card" href="{href_prefix}{stem}"{attrs}>{select_html}{img_html}
          <div class="media-card-body">
              <h3 class="media-card-title">{title_esc}</h3>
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
        f"{base}/privacy",
    ]
    for folder in ("poetry", "music"):
        for p in sorted((ROOT / folder).glob("*.html")):
            if p.name != "index.html":
                urls.append(f"{base}/{folder}/{p.stem}")
    entries = "\n".join(f"  <url><loc>{html.escape(u)}</loc></url>" for u in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{entries}\n</urlset>\n'
    (ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")


def _strip_html_text(raw_html: str) -> str:
    main_m = re.search(r"<main[^>]*>(.*?)</main>", raw_html, re.DOTALL | re.I)
    chunk = main_m.group(1) if main_m else raw_html
    chunk = re.sub(r"<(script|style|svg)[^>]*>.*?</\1>", " ", chunk, flags=re.DOTALL | re.I)
    chunk = re.sub(r"<[^>]+>", " ", chunk)
    return " ".join(html.unescape(chunk).split())


def write_search_index() -> None:
    entries: list[dict[str, object]] = []

    # 1. Core site pages (so words like "email", "privacy", "about", etc. match)
    core_pages = [
        ("Home", "/", ROOT / "index.html"),
        ("Poetry Archive", "/poetry/", ROOT / "poetry" / "index.html"),
        ("Music", "/music/", ROOT / "music" / "index.html"),
        ("About & Contact", "/about/", ROOT / "about" / "index.html"),
        ("Privacy Policy", "/privacy", ROOT / "privacy.html"),
    ]
    for title, url, path in core_pages:
        if path.exists():
            txt = _strip_html_text(path.read_text(encoding="utf-8", errors="ignore"))
            entries.append({"title": title, "url": url, "type": "Page", "tags": [], "text": txt[:2500]})

    # 2. Themed Collection pages
    for col in COLLECTIONS:
        entries.append({
            "title": col["title"],
            "url": f"/poetry/{col['slug']}",
            "type": "Collection",
            "tags": [],
            "text": f"{col['description']} {col['intro']}",
        })

    # 3. All Poems (title, full text, Author's Note, tags/collections)
    for p in poem_txt_files():
        stem = p.stem
        raw = p.read_text(encoding="utf-8", errors="ignore")
        title, has_t, parsed_tags, body, inline_note = parse_poem_file(raw, title_from_stem(stem))
        tags = parsed_tags if has_t else get_poem_tags(stem)
        raw_tags = parse_raw_tags_from_text(raw)
        cols = get_poem_collections(stem, title, body, tags, raw_tags)
        all_tags = list(dict.fromkeys([*tags, *(c["title"] for c in cols)]))
        full_text = " ".join(f"{body} {inline_note}".split())
        entries.append({
            "title": title,
            "url": f"/poetry/{stem}",
            "type": "Poem",
            "tags": all_tags,
            "text": full_text,
        })

    # 4. All Music tracks
    music_dir = ROOT / "music"
    tracks_dir = music_dir / "tracks"
    col_slugs = {c["slug"] for c in COLLECTIONS}
    for p in sorted(music_dir.glob("*.html")):
        if p.name == "index.html":
            continue
        stem = p.stem
        title = title_from_stem(stem)
        html_raw = p.read_text(encoding="utf-8", errors="ignore")
        h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", html_raw, re.DOTALL | re.I)
        if h1_m:
            title = html.unescape(re.sub(r"<[^>]+>", "", h1_m.group(1)).strip())
        lyrics_path = tracks_dir / f"{stem}.txt"
        if lyrics_path.exists():
            import publish_music as pm
            _mt, _my, _mht, _mtags, _minst, m_lyrics, m_note = pm.parse_music_text(lyrics_path.read_text(encoding="utf-8", errors="ignore"))
            lyrics = " ".join(f"{m_lyrics} {m_note}".split())
        else:
            lyrics = ""
        tags: list[str] = []
        meta_p = tracks_dir / f"{stem}.json"
        if meta_p.exists():
            try:
                tlist = json.loads(meta_p.read_text(encoding="utf-8")).get("tags", [])
                if isinstance(tlist, list):
                    tags = [str(t) for t in tlist if t]
            except Exception:
                pass
        entries.append({
            "title": title,
            "url": f"/music/{stem}",
            "type": "Music",
            "tags": tags,
            "text": lyrics,
        })

    (ROOT / "search-index.json").write_text(
        json.dumps(entries, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )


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
        subprocess.run(["git", "-C", str(ROOT), "commit", "-m", "Update poems"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "pull", "--rebase"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "push"], check=True)
        print("Uploaded changes to remote website.")
    else:
        print("No changes to upload.")


if __name__ == "__main__":
    created = process_inbox()
    narrate_missing_poems()
    optimize_existing_pngs()
    items = write_poem_pages()
    replace_section(POEMS_DIR / "index.html", "<!-- POEMS_START -->", "<!-- POEMS_END -->", build_poem_cards(items, "../", "", include_controls=True))
    replace_section(ROOT / "index.html", "<!-- HOME_POEMS_START -->", "<!-- HOME_POEMS_END -->", build_poem_cards(items[:4], "", "poetry/"))
    write_sitemap()
    write_search_index()
    print(f"Done. Processed {created} new poem(s), generated {len(items)} poem page(s), and updated index.html + poetry/index.html.")
    git_push_if_configured()
    deploy_cloudflare()
