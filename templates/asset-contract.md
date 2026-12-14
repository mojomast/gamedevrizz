<!-- Phase 1 template. Copy to docs/ASSET_CONTRACT.md. Code never hard-codes an art path. -->
# Asset contract: <project>

The contract between the game and the art workers. A test fails if the game asks for an art key that is not listed here.

## Where files go
- Level art: assets/level<N>/ (art workers own it). The level's art set lists folders to search, in order.
- Auditions and skins: assets/auditions/<style>/. Code workers never touch them.
- Anything missing falls back to the audition, then to a built-in placeholder, so the game always runs.

## Format
- Orthographic side view, subject facing right, PNG with alpha. Backgrounds tile horizontally.
- Animated art is a horizontal strip with a fixed frame count; a test checks count and size.

## Keys (one row per art key the game can ask for)
| Key | Kind | Size | Frames | Fallback aliases | Used by |
|---|---|---|---|---|---|
| player_ship | sprite | 128x64 | 1 | | player |
| enemy_<name> | sprite | 64x64 | 1 | enemy_drone | enemy data |
| boss_<name>_core | strip | 192x128 | 6 | boss_core | boss data |
| bg_<level>_far / mid / near | background | 1920x1080 | 1 | bg_layer_far / mid / near | level data |

## Rules
1. **A new art key needs a row here and fallback aliases for every level that can show it.** A wiring change that adds
   a key without a row, or without an alias, fails CI.
2. Art tickets add files only; a separate WIRE ticket switches data to the new key.
3. Every art ticket ships its build script, its output, a contact sheet and a small asset test.
4. Stand-in keys (a boss borrowing another boss's art) are listed under "Stand-ins" below, with the ticket that removes them.

## Stand-ins
| Key in use | Borrowed art | Removed by |
|---|---|---|
