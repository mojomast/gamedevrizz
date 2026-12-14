# Game architecture that parallel agents can build

The workflow only works if the game lets many workers add things without touching the same files. These are the
patterns that made [roguelike-slice](https://github.com/mojomast/roguelike-slice) (Godot 4, GDScript, GUT tests)
buildable by a swarm. They apply to any engine.

## 1. One system per folder, tests per folder

```
src/core/      event bus, fixed-step world, run controller, run state, seeded RNG, score
src/enemies/   EnemyDef + factory that composes components from data
src/boss/      BossDef, phases, brain
src/bullets/   bullet field, pattern defs and runner
src/weapons/   weapon defs, power bar, fusion
src/stage/     stage and wave defs, director, track streamer
src/levels/    LevelDef, palettes, background layers, level library
src/audio/     audio director, music director (data-driven)
src/vfx/       VFX library behind one autoload
src/ui/        HUD, draft picker, title, end screen (EventBus only)
tests/<same folder names>/
```

A ticket's lease is usually one folder plus its test folder, so leases rarely collide.

## 2. Content is data

Every enemy, boss, weapon, upgrade, pattern, stage, level and music cue is a resource file (`.tres`) loaded by id.
Adding an enemy is "add a `.tres` and a test", not "edit the spawner".

- **LevelDef** bundles a level: stage, art set, protagonist, palette, VFX tint, background layers, music.
- **MusicDef**-style resources name the tracks a level uses (stage track, boss track). A level that names no boss
  track falls back to a shared one, which is exactly the kind of gap the orchestrator turns into tickets.
- Art goes through a key table (art worker names to game keys), so art tickets and code tickets meet at a key, not
  at a file.

## 3. Composition over inheritance

Entities are a node plus components (`Health`, `Hitbox`, `Mover`, `Emitter`, `DropOnDeath` ...). Factories compose
them from data. New behaviour is a new component or a new data kind, both of which are new files.

## 4. Two autoloads, everything else talks through signals

An event bus carries facts (`enemy_destroyed`, `score_changed` ...). HUD, audio and VFX react to the bus and never
call gameplay. Workers adding cosmetic features never touch the simulation.

## 5. Determinism

- The simulation advances only in a fixed 1/60 s step.
- Randomness comes from seeded RNG streams derived from the run seed with salts.
- Physics query results are sorted.
- Cosmetic systems run outside the simulation step and never feed back.

Determinism is what makes the next two possible.

## 6. Autopilot and simulation tests

An autopilot plays the game (moves, fires, buys power-ups, drafts upgrades). Tests replay seeded runs headless and
assert outcomes: a sector replayed twice gives the same score; every level's seeds clear; a balance change moves
clears and lives lost the intended way. Balance tickets change one field and prove its effect with these sims.

## 7. Module first, wire later

New systems land as standalone modules (`RefCounted`, static functions, injectable time and RNG) with their own
tests. A separate WIRE ticket registers them. This is what lets ten workers run without conflicts.

## 8. A test runner every worker can call

One script runs the whole suite headless and can select a single file or directory
(`tools/run_tests.sh`, `tools/run_tests.sh -gselect=test_x.gd`). Workers use the selected form; CI and the chain build use the whole suite. Pin the engine version and let the script find or
download it, so every sandbox runs the same thing.

## 9. One cloud-GPU feature, with a CPU fallback

The case study has one GPU compute feature (a particle field) with a CPU backend that runs everywhere. Headless CI
and sandboxes without a GPU still run and film the game; clips made on the fallback say so.

## 10. Docs workers read

`AGENTS.md` (worker rules, quick start, flags), `ARCHITECTURE.md` (module map, data flow), an asset contract for art,
and per-topic docs (levels, music, balance, testing, adding content). Every ticket's READ FIRST points into these.
