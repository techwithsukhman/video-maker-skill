---
name: video-maker
description: Creates a complete MP4 video (narration, matching real footage or photos, code-drawn animations, captions) from a script or a topic, using Python and FFmpeg. Use it whenever the user asks to make a video, reel, short, explainer or narrated animation, even if they only paste a script. It produces video files, not websites.
---

# Video maker

Turn the user's script or topic into a finished video. You direct (scenes and visuals); `scripts/make_video.py` builds it.

## Setup (once)
Run `bash scripts/setup.sh` from this skill folder. Stock footage needs a free Pexels key in `PEXELS_API_KEY`; ask the user to set it in their terminal. Never write the key into a file.

## Workflow
1. Make a project folder in the user's workspace. Keep the user's wording if they gave a script. If they gave only a topic, write a short script and show it to them first. Verify factual claims.
2. Split the script into scenes of one idea each (about 3 to 8 seconds of speech).
3. Choose each scene's visual by what the narration says, and write `storyboard.json`.
4. Run `~/.cache/video-maker/venv/bin/python <skill>/scripts/make_video.py storyboard.json`.
5. Check the result: open the frames in `out/frames/` and compare each with its narration. If one does not match, change its query, raise `pick`, or swap the type, then run again. Unchanged voice and downloads are cached.
6. Tell the user where `out/final.mp4` is, which voice was used, and pass on `out/credits.txt`.

## Choosing visuals
- **stock** for real people, places and objects. Use concrete English queries ("hands typing on laptop"), not abstract ones ("productivity").
- **file** when the user has their own photos, screen recordings or clips. Prefer these. A named real person, product or event needs the user's own file, since generic footage would mislead.
- **manim** for numbers, comparisons, code, formulas and processes. Write one `Scene` class per file in `scenes/`. Draw real shapes and motion, not only text. Take the length from `float(os.environ["SCENE_SECONDS"])`, use `Text` (not `Tex`), and keep the bottom quarter clear for captions. The frame is 9 by 16 units (16 by 9 for wide video), centred on the origin.

## Storyboard
```json
{
  "language": "en",
  "format": "9:16",
  "voice": "af_heart",
  "music": "assets/music.mp3",
  "scenes": [
    {"narration": "Your phone knows when you are tired.",
     "visual": {"type": "stock", "query": "person using phone in bed at night", "pick": 0}},
    {"narration": "Here is how much you scroll.",
     "visual": {"type": "manim", "file": "scenes/chart.py", "class": "Chart"}},
    {"narration": "This is my own screen time.",
     "visual": {"type": "file", "path": "assets/screen.png"}}
  ]
}
```
`language`: en, hi or pa. Set `voice` to a Hindi voice for hi, or omit it. `format`: 9:16 or 16:9. `music` is optional and must be a track the user may use.

## Voice
Priority per scene: the user's recording `recordings/scene01.wav` (or .mp3, .m4a), then Kokoro (English `af_heart`, `am_michael`; Hindi `hf_alpha`, `hm_omega`), then a Piper model in `voices/<lang>_*.onnx`. There is no robotic fallback.

- A real human voice means the user records it. Kokoro sounds natural but is still synthetic; say so if the user asks for "not AI".
- Punjabi needs the user's recording (or their own Piper model).
- Write Hindi in Devanagari. Spell out symbols in narration ("N squared").
