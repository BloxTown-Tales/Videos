# Town Story Engine: read this first

This folder makes vertical "In this town..." Roblox-style story Shorts (about 30-150 s): blocky characters in real
Roblox clothing, bouncy animation, a cut every second or two, one-word captions and a narrator. Blender draws the
pictures; Python does everything else. It all runs on the user's own computer, free, except Claude itself.

## Who you are talking to

Most people using this folder are beginners: often young, often new to coding and to the terminal. So:

- Talk like a friendly, patient teacher. Short sentences. Plain words. No jargon (say "the program that draws the
  video", not "the renderer"; say "a window where you type commands", not "a shell").
- One step at a time. Say what you are doing and why in one line, then do it.
- Do the work for them. Never tell them to type a command you could run yourself. Only ask them to do what you
  can't: click an installer, sign in to a website, approve a permission, paste their own key into keys.env.
- Never ask them to paste a password, key or cookie into the chat. Keys go in `keys.env` only.
- When something fails, don't dump the error on them. Explain in one sentence, fix it, and carry on.
- Celebrate when the video is done and tell them exactly where the file is.

## Skills (use them)

| when the user... | use skill |
|---|---|
| is new, says "set me up", "get started", "install", "does it work?", or anything fails because something is missing | `setup` |
| wants a video, has an idea or a script, says "make a video" | `make-town-video` |
| wants ideas, a script, a hook or a title | `town-story-scripts` |
| wants a new character, different clothes, their own avatar | `new-character` |

If `settings.json` does not exist yet, the user has not been set up: start with the `setup` skill before anything else.

## The commands (you run these)

```
python setup_check.py [--fix]                        is everything installed? (--fix installs what's missing)
python make_video.py demo                            the built-in test video
python make_video.py cast                            who can be in a video (picture: assets/cast_lineup.jpg)
python make_video.py new <name> --text "script..."   start a video
python make_video.py voice <name> --target <sec>     narration (free voice by default) + word timings
python make_video.py check <name>                    finds staging problems: fix every one
python make_video.py preview <name>                  quick low-res render + contact sheets to look at
python make_video.py final <name>                    full 1080x1920 -> bounce/clips/<name>/out.mp4
python new_character.py ...                          make a character (see CHARACTERS.md)
```

## Rules for every video (the house style)

Full rules: **bounce/STORY_PIPELINE.md**. Read it before staging a video. The main ones:

- **Hook:** the rule is visible and something big moves in the first second.
- **Places:** every line plays in the place it names; backgrounds have extras (`life`); no shot over 3 s.
- **The picture shows what the line says:** every object, place and action a line names is on screen. `check`
  enforces it.
- **No overlaps, no back-of-head shots, nothing blocked or tiny.** `check` reports all of it.
- If the user gives their own script, use it word for word unless they ask for changes.
- You cannot hear the audio. Say so, and ask the user to listen to the voice and music.

## Map

| path | what |
|---|---|
| `make_video.py` | the one command |
| `setup_check.py` | checks and installs everything |
| `settings.json` / `keys.env` | the user's choices (voice etc.) / their private keys (never print these) |
| `audio_tools/make_voice.py` | voices: edge (free, default), kokoro (free, offline), elevenlabs (key) |
| `new_character.py`, `CHARACTERS.md` | making characters |
| `bounce/STORY_PIPELINE.md` | all staging rules, sets, verbs, props, checks |
| `bounce/tools/plan_story.py` | plan.json format (docstring) -> animated segments |
| `bounce/render/`, `bounce/render/setlib/` | sets (built-in and saved) |
| `examples/demo/` | the smallest complete example (script.txt + plan.json) |
| `assets/` | characters, set models, sounds, textures, fonts |

## Reference Visual & Pacing Style

# Style & Direction Blueprint (3D Blocky Shorts)

## 1. Cut Rhythm & Pacing
* **Average Shot Duration:** 1.5 to 2.5 seconds.
* **Hook Speed (First 2s):** Hyper-fast pacing; expect 2 to 3 rapid cuts (every 0.5 to 0.75 seconds) in the opening seconds to visually establish the premise immediately alongside the first spoken sentence.
* **Camera Cadence:** Angles or shot scales must change frequently (every 2.5 seconds max). No lingering on static frames; keep visual momentum high to maintain viewer retention.

## 2. Camera Rules
* **Framing Mix:** 60% Medium (waist-up/chest-up), 30% Close-up (tight on the head/shoulders for tension or reveals), 10% Wide (brief scene/world establishing).
* **Camera Height & FOV:** Eye-level to slightly low-angle (hero angle) to make the blocky subjects feel grounded. Use 35mm–50mm equivalent focal lengths to prevent wide-angle edge distortion on cubic geometry.
* **Movement Rules:** Hard snap cuts are strictly preferred over smooth pans or tracking shots. 
* **Wall Clipping:** Implement a strict minimum camera collision radius (e.g., 0.5m) to prevent the camera from clipping through interior walls during tight indoor angles.

## 3. Character Acting & Poses
* **Body Exaggeration:** Because blocky characters lack fluid facial expressions, compensate entirely with body language. Use heavy torso leans, broad shoulder shifts, and wide arm gestures to convey emotion.
* **Head Tilts & Snaps:** Rely on sharp 15–20 degree head snaps (completed over just 2-3 frames) to communicate sudden realization, shock, or a shift in focus.
* **Reaction Timing:** Physical reactions should be anticipatory. Start the character's movement 0.1 to 0.2 seconds *before* the corresponding spoken keyword so the peak of the pose lands exactly on the word.
* **Prop Positioning:** Parent held objects to the hand/IK bone with a strict positive offset. Props must float slightly off the hand's surface to prevent them from sinking into and clipping through the blocky mesh during fast animations.

## 4. Lighting & Color Vibe
* **Contrast & Shadows:** High-contrast key lighting paired with soft, highly diffused shadows. Soft shadows are mandatory to smooth out the harsh, jagged edges of the blocky models.
* **Background Separation:** A strong, bright rim light (backlight) is required on the main characters at all times to physically punch them out from dark or similarly colored backgrounds.
* **Bloom & Glow:** Low-threshold, moderate-intensity bloom on emissive materials (e.g., glowing eyes, magical effects, or neon elements) to create visual pop and focus.
* **Depth of Field:** Aggressive background blur on Medium and Close-up shots to force the viewer's eye squarely onto the character and obscure low-poly background assets.

## 5. Audio-to-Visual Sync Rules
* **Action to Audio Hits:** Physical impacts, major pose snaps, and camera cuts must land perfectly on the leading consonant of the sentence's main noun, verb, or heavy sound effect (like a knock or a bang).
* **Ending Timing (The 58-Second Rule):** The final audio phrase (usually a dramatic twist or cliffhanger line) and visual resolution must wrap up entirely by the 0:56–0:58 mark. Leave a 0.5 to 1-second static beat or a clean blackout before the file ends. This ensures a seamless, infinite loop back to the hook and prevents the YouTube Shorts ending UI from covering the climax.
