# Media pipeline: contact sheets and autopilot clips

Show the decider real output as soon as it exists, and label it honestly.

## Art

1. **Render from a script.** Art tickets ship a build script (for example a headless Blender `build.py`) plus its
   output PNGs, so any art can be re-rendered and reviewed as code.
2. **Strips, not loose frames.** Animated sprites are horizontal strips with a fixed frame count; a test checks
   the count and size.
3. **Contact sheet.** Tile every new frame (and a scaled-down version at game size) onto one image. A human or a
   reviewer looks at it before the ticket is `verified`. Tests cannot see palette drift.
4. **Look at the game, not just the sheet.** Contact sheets judge assets alone; capture real screenshots and short clips
   with the HUD on and a fixed seed, and check readability ([assets.md](assets.md#6-readability-review-look-at-the-game-not-the-tests)).
5. **Palette rules are data.** If a level must avoid a colour family, write it in the level's art spec and check
   it on the contact sheet.

See [assets.md](assets.md) for the contract, auditions, deterministic builds and the art-versus-wiring split.

Example contact sheets from the case study (made headless with Blender, reviewed by eye):

![Boss weak-point core strips](img/contact-boss-cores.png)
![Parallax backdrop layers for a boss arena](img/contact-boss-backdrop.png)

Make one with ImageMagick:

```sh
montage assets/level1/bosses/cores/*.png -tile 6x -geometry +8+8 -background '#0b0e14' contact.png
```

## Gameplay clips

The game needs an **autopilot** (a bot that flies, picks upgrades and restarts) and **seeded runs**, so any
build can film itself.

Godot's movie writer gives frame-perfect captures at a fixed frame rate, independent of how fast the machine is:

```sh
godot --path . --resolution 1920x1080 --write-movie captures/run.avi --fixed-fps 60 -- --autoplay --seed=7 --film
```

Then encode for every player and phone:

```sh
ffmpeg -i captures/run.avi -ss 30 -t 60 \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -color_range tv \
  -c:a aac -b:a 160k -movflags +faststart clip.mp4
ffprobe -v error -show_entries stream=codec_name,pix_fmt,color_range,width,height,r_frame_rate -of compact clip.mp4
```

Check the ffprobe output: `h264`, `yuv420p`, `tv` range, the size and the frame rate you expect.

## Honesty rules

- Say when a clip is a **preview** (from a chain tip, not main), uses **placeholder** art, or ran on a **fallback
  renderer** (for example a CPU fallback on a machine without a GPU).
- Say when a clip was trimmed, and never splice or speed up without saying so.
- Say what the clip does **not** show (for example "the capture ends before the boss dies").
- Name the commit the clip was filmed from.

## Housekeeping

Raw captures are huge; delete them after encoding. Keep the commit sha in the file name.
