import os
import shutil
import site
import subprocess
import sys
from pathlib import Path
import numpy as np

for _sp in [*site.getsitepackages(), site.getusersitepackages()]:
    _nv = Path(_sp) / "nvidia"
    if _nv.is_dir():
        for _bin in _nv.glob("*/bin"):
            if _bin.is_dir():
                os.add_dll_directory(str(_bin))
                os.environ["PATH"] = f"{_bin};{os.environ.get('PATH', '')}"

from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parent.parent
WORK_DIR = Path.home() / "Desktop" / "Lyrics-Extractor"
AUDIO_EXTS = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".mp4", ".webm"}
FFMPEG = r"C:\ffmpeg\bin\ffmpeg.exe"
LINE_GAP_SEC = 0.35
SECTION_GAP_SEC = 1.35


def title_from_stem(stem: str) -> str:
    cleaned = stem.replace("-", " ").replace("_", " ").strip()
    return cleaned.title() if cleaned else "Song Title Here"


def decode_audio_ffmpeg(audio_path: Path) -> np.ndarray:
    ffmpeg = FFMPEG if Path(FFMPEG).is_file() else (shutil.which("ffmpeg") or "ffmpeg")
    res = subprocess.run(
        [ffmpeg, "-nostdin", "-threads", "0", "-i", str(audio_path), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(res.stdout, dtype=np.float32)


def load_model(force_cpu: bool = False) -> WhisperModel:
    if not force_cpu:
        try:
            print("Loading Whisper large-v3 on GPU (first run downloads model if not cached)...")
            return WhisperModel("large-v3", device="cuda", compute_type="float16")
        except Exception as exc:
            print(f"GPU init failed ({exc}), falling back to CPU...")
    print("Loading Whisper large-v3 on CPU (int8)...")
    return WhisperModel("large-v3", device="cpu", compute_type="int8")


def transcribe_file(model: WhisperModel, audio_path: Path, out_txt: Path) -> None:
    print(f"\nTranscribing {audio_path.name}...")
    audio_data = decode_audio_ffmpeg(audio_path)
    segments, info = model.transcribe(
        audio_data,
        language="en",
        beam_size=5,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400},
        condition_on_previous_text=False,
    )

    lines: list[str] = [
        title_from_stem(audio_path.stem),
        "YouTube: https://youtu.be/VIDEO_ID",
        "Tags: Vocal, Calm & Reflective",
        "",
    ]

    cur_words: list[str] = []
    prev_end: float | None = None

    def flush_line() -> None:
        if not cur_words:
            return
        line = " ".join(cur_words).strip()
        if line:
            line = line[0].upper() + line[1:]
            lines.append(line)
        cur_words.clear()

    for seg in segments:
        words = getattr(seg, "words", None) or []
        if not words:
            text = seg.text.strip()
            if not text:
                continue
            if prev_end is not None and (seg.start - prev_end) >= SECTION_GAP_SEC:
                flush_line()
                if lines and lines[-1] != "":
                    lines.append("")
            elif prev_end is not None and (seg.start - prev_end) >= LINE_GAP_SEC:
                flush_line()
            cur_words.append(text)
            prev_end = seg.end
            continue

        for w in words:
            token = w.word.strip()
            if not token:
                continue
            gap = (w.start - prev_end) if prev_end is not None else 0.0
            if prev_end is not None and gap >= SECTION_GAP_SEC:
                flush_line()
                if lines and lines[-1] != "":
                    lines.append("")
            elif prev_end is not None and gap >= LINE_GAP_SEC and len(cur_words) >= 3:
                flush_line()

            cur_words.append(token)
            prev_end = w.end

            if token.endswith((".", "?", "!")) and len(cur_words) >= 4:
                flush_line()
            elif token.endswith(",") and len(cur_words) >= 9:
                flush_line()

    flush_line()

    out_txt.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    lyric_lines = len([l for l in lines[4:] if l])
    print(f"Saved: {out_txt.name} ({lyric_lines} lyric lines)")


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    force = "--force" in sys.argv[1:]

    audio_files = sorted(
        p for p in WORK_DIR.iterdir()
        if p.is_file() and not p.name.startswith("_") and p.suffix.lower() in AUDIO_EXTS
    )
    if not audio_files:
        print(f"No audio/vocal stem files found in {WORK_DIR}")
        print("Drop your vocal stem .wav or .mp3 files there and run extract-lyrics.bat again.")
        return

    model = load_model()
    processed = 0
    for audio in audio_files:
        out_txt = audio.with_suffix(".txt")
        if out_txt.exists() and not force:
            print(f"Skipping {audio.name} ({out_txt.name} already exists; delete it to re-run).")
            continue
        try:
            transcribe_file(model, audio, out_txt)
        except RuntimeError as exc:
            if "cublas" in str(exc).lower() or "cudnn" in str(exc).lower() or "cuda" in str(exc).lower():
                print(f"GPU runtime library missing ({exc}); switching to CPU...")
                model = load_model(force_cpu=True)
                transcribe_file(model, audio, out_txt)
            else:
                raise
        processed += 1

    print(f"\nDone! Transcribed {processed} file(s) in {WORK_DIR}.")
    print("Review the .txt file(s), then copy to music\\tracks\\<song-slug>.txt and run publish-music.bat.")


if __name__ == "__main__":
    main()
