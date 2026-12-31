#!/usr/bin/env python3
"""Build a narrated video from storyboard.json."""
import hashlib, json, math, os, shutil, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

HOME = Path.home() / ".cache" / "video-maker"
VOICES = {"en": ("af_heart", "en-us"), "hi": ("hf_alpha", "hi")}
IMAGES = {".jpg", ".jpeg", ".png", ".webp"}
_kokoro = None

def run(cmd, **kw):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if p.returncode:
        sys.exit(f"Command failed: {cmd[0]}\n{p.stderr[-2500:]}")
    return p.stdout

def length(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))

def key(*parts):
    return hashlib.sha1(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:12]

def voice(n, scene, board, root, work):
    for ext in (".wav", ".mp3", ".m4a"):
        own = root / "recordings" / f"scene{n:02}{ext}"
        if own.is_file():
            return own, "your recording"
    lang, text = board.get("language", "en"), scene["narration"]
    models = sorted((root / "voices").glob(f"{lang}_*.onnx"))
    name = board.get("voice") or VOICES.get(lang, ("", ""))[0]
    if lang in VOICES and (HOME / "kokoro-v1.0.onnx").is_file():
        out = work / f"voice-{key(lang, name, text)}.wav"
        if not out.exists():
            global _kokoro
            import soundfile
            from kokoro_onnx import Kokoro
            _kokoro = _kokoro or Kokoro(str(HOME / "kokoro-v1.0.onnx"), str(HOME / "voices-v1.0.bin"))
            samples, rate = _kokoro.create(text, voice=name, speed=1.0, lang=VOICES[lang][1])
            soundfile.write(out, samples, rate)
        return out, f"Kokoro {name}"
    if models:
        out = work / f"voice-{key(str(models[0]), text)}.wav"
        if not out.exists():
            run([sys.executable, "-m", "piper", "--model", models[0], "--output_file", out], input=text)
        return out, f"Piper {models[0].stem}"
    sys.exit(f"No natural voice for '{lang}'. Run setup.sh, or record recordings/scene{n:02}.wav")

def fetch(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "video-maker/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

def stock(visual, wide, work, credits):
    query, pick = visual["query"], int(visual.get("pick", 0))
    stem = work / f"stock-{key(query, pick, wide)}"
    note = stem.with_suffix(".txt")
    for f in (stem.with_suffix(".mp4"), stem.with_suffix(".jpg")):
        if f.exists() and note.exists():
            credits.append(note.read_text())
            return f
    token = os.environ.get("PEXELS_API_KEY")
    if not token:
        sys.exit("Set PEXELS_API_KEY, or change this scene to a 'file' or 'manim' visual.")
    q = urllib.parse.urlencode({"query": query, "per_page": pick + 1,
                                "orientation": "landscape" if wide else "portrait"})
    auth = {"Authorization": token}
    hits = json.loads(fetch(f"https://api.pexels.com/videos/search?{q}", auth))["videos"]
    if len(hits) > pick:
        item = hits[pick]
        files = sorted((f for f in item["video_files"] if f.get("height") and f.get("width")),
                       key=lambda f: f["width"] * f["height"])
        good = [f for f in files if min(f["width"], f["height"]) >= 1080]
        link, out = (good[0] if good else files[-1])["link"], stem.with_suffix(".mp4")
    else:
        photos = json.loads(fetch(f"https://api.pexels.com/v1/search?{q}", auth))["photos"]
        if len(photos) <= pick:
            sys.exit(f"No stock result for '{query}'. Try simpler words.")
        item = photos[pick]
        link, out = item["src"]["original"], stem.with_suffix(".jpg")
    out.write_bytes(fetch(link))
    note.write_text(f"{query}: {item['url']} (Pexels)")
    credits.append(note.read_text())
    return out

def manim(visual, root, work, seconds, w, h):
    script = (root / visual["file"]).resolve()
    media = work / f"manim-{script.stem}"
    shutil.rmtree(media, ignore_errors=True)
    env = {**os.environ, "SCENE_SECONDS": f"{seconds:.2f}"}
    env.pop("PEXELS_API_KEY", None)
    cfg = work / "manim.cfg"
    fw, fh = (16, 9) if w > h else (9, 16)
    cfg.write_text(f"[CLI]\nframe_width = {fw}\nframe_height = {fh}\n")
    run([sys.executable, "-m", "manim", "render", "--config_file", cfg, "-r", f"{w},{h}", "--fps", "30",
         "--media_dir", media, "-o", "clip", script, visual["class"]], env=env, cwd=root)
    return next(p for p in media.rglob("clip.mp4") if "partial" not in str(p))

def captions(text, seconds, path):
    words = text.split()
    chunks = [" ".join(words[i:i + 6]) for i in range(0, len(words), 6)]
    total, start = sum(map(len, chunks)) or 1, 0.0
    stamp = lambda t: f"00:{int(t // 60):02}:{int(t % 60):02},{int(t * 1000 % 1000):03}"
    lines = []
    for i, c in enumerate(chunks, 1):
        end = start + seconds * len(c) / total
        lines.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{c}\n")
        start = end
    path.write_text("\n".join(lines), encoding="utf-8")

def main():
    board_path = Path(sys.argv[1]).resolve()
    root = board_path.parent
    board = json.loads(board_path.read_text(encoding="utf-8"))
    out, work = root / "out", root / "out" / "work"
    frames = out / "frames"
    work.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir()
    wide = board.get("format") == "16:9"
    w, h = (1920, 1080) if wide else (1080, 1920)
    credits, segments = [], []
    for n, scene in enumerate(board["scenes"], 1):
        audio, engine = voice(n, scene, board, root, work)
        seconds = math.ceil((length(audio) + 0.35) * 30) / 30
        v = scene["visual"]
        if v["type"] == "stock":
            src = stock(v, wide, work, credits)
        elif v["type"] == "file":
            src = (root / v["path"]).resolve()
        elif v["type"] == "manim":
            src = manim(v, root, work, seconds, w, h)
        else:
            sys.exit(f"Scene {n}: unknown visual type {v['type']}")
        fill = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        if src.suffix.lower() in IMAGES:  # slow zoom so photos are not frozen
            source = ["-i", src]
            vf = (f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
                  f"zoompan=z='1+0.08*on/{seconds * 30:.0f}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
                  f"d={seconds * 30:.0f}:s={w}x{h}:fps=30")
        elif v["type"] == "manim":
            source, vf = ["-i", src], f"{fill},tpad=stop_mode=clone:stop_duration={seconds:.3f}"
        else:
            source, vf = ["-stream_loop", "-1", "-i", src], fill
        captions(scene["narration"], seconds - 0.35, work / f"s{n:02}.srt")
        size = 18 if wide else 10
        vf += (f",fps=30,format=yuv420p,subtitles=s{n:02}.srt:force_style="
               f"'FontName=Noto Sans,FontSize={size},Outline=1.5,MarginV=45'")
        seg = work / f"s{n:02}.mkv"
        run(["ffmpeg", "-y", *source, "-i", audio.resolve(), "-map", "0:v:0", "-map", "1:a:0",
             "-vf", vf, "-af", "loudnorm=I=-16:TP=-1.5,apad", "-ar", "48000", "-ac", "2",
             "-t", f"{seconds:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "pcm_s16le", seg.name], cwd=work)
        run(["ffmpeg", "-y", "-ss", f"{seconds / 2:.2f}", "-i", seg, "-frames:v", "1",
             frames / f"scene{n:02}.png"])
        segments.append(seg.name)
        print(f"Scene {n}: {seconds:.1f}s, voice: {engine}, visual: {v['type']}", flush=True)
    (work / "list.txt").write_text("".join(f"file '{s}'\n" for s in segments))
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt"]
    if board.get("music"):
        cmd += ["-stream_loop", "-1", "-i", (root / board["music"]).resolve(), "-filter_complex",
                "[1:a]volume=0.10[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                "-map", "0:v", "-map", "[a]"]
    run(cmd + ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
               out / "final.mp4"], cwd=work)
    (out / "credits.txt").write_text("\n".join(credits) or "No stock media used.", encoding="utf-8")
    print("Done:", out / "final.mp4")

if __name__ == "__main__":
    main()
