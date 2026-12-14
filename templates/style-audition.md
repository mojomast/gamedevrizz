<!-- Phase 1 template. One audition round: several styles, one asset list, one pick. -->
# Style audition: <project>

**Styles:** <style 1>, <style 2>, ... (aim for 4 to 6 that look different at game size)
**Workers:** one art worker per style, same tier · **Reviewer:** a person or a different model

## 1. The shared asset list (single source of truth)
One table of file names, kinds and pixel sizes that every style renders and every acceptance test reads.

| Name | Kind | Size | Frames | Notes |
|---|---|---|---|---|
| player_ship | sprite | 128x64 | | faces right, orthographic side view, transparent |
| enemy_drone | sprite | 64x64 | | |
| boss_core | sprite | 384x256 | | |
| bullet_player | sprite | 32x16 | | |
| bg_layer_far / mid / near | background | 1920x1080 | | tile horizontally; only the far layer may be opaque |
| contact_sheet | sheet | 1280x720 min | | every asset, plus a scaled-down game-size row |

## 2. Rules every build script follows
- One script per style that rebuilds everything from scratch, with no network, addons or external textures.
- A single style config block at the top (palette, materials, outline, render settings, camera).
- One builder function per asset, registered by name; a new asset is a table row plus a function.
- Output next to the script, or into a folder named by an environment variable.
- A short STYLE.md: palette, silhouette rules, what to avoid.

## 3. Test first
Acceptance tests exist before any art: file exists, size is exact, PNG with alpha, transparency rules, tileable edges.
Workers cannot weaken them. They re-render the style in a clean container and compare, so a result is reproducible.

## 4. Review
Look at each style's contact sheet at game size. Score 0 to 2.

| Style | Readable at game size | Distinct from the others | Fits the twist | Cost to extend | Total |
|---|---|---|---|---|---|

## 5. Pick and assign
- Level or area 1: <style> (the decider's pick)
- Later levels: <style>, <style>, ... assigned as data (an art-set file per level), not code
- Runner-up styles stay as selectable skins so they can be auditioned live.
