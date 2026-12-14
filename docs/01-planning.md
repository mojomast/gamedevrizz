# Phase 1: Planning (a decided concept becomes a plan, an art direction and a board)

Phase 0 ([00-ideation.md](00-ideation.md)) leaves you with a concept, a stack and a checklist. Phase 1 turns them into
the things the loop consumes: research, an architecture, worker rules, an art contract and style, and a **backlog of
small, leased tickets**. It ends with a first playable slice and a human yes. Then [workflow.md](workflow.md) takes over.

| Step | Output | Template |
|---|---|---|
| 1. Research | cited docs, one per topic | |
| 2. Architecture | `ARCHITECTURE.md` with a module map and owners | [architecture-outline.md](../templates/architecture-outline.md) |
| 3. Worker rules | `AGENTS.md` with routing tags | [AGENTS.md](../templates/AGENTS.md) |
| 4. Hard-feature slot | a module boundary and an honest stub | |
| 5. Art contract | `docs/ASSET_CONTRACT.md` | [asset-contract.md](../templates/asset-contract.md) |
| 6. Style audition | one chosen style per level | [style-audition.md](../templates/style-audition.md) |
| 7. Plan to tickets | `BACKLOG.md` and board cards | [backlog.md](../templates/backlog.md) |
| 8. First slice | a clip and a yes | |

## 1. Research first, in files

Before design, have the planner (or a separate research worker) write cited research into the repository, one file per
topic: genre best practice, implementation best practice for the engine, and how to make it look rich. Files, not chat:
later workers read them in their READ FIRST lists. In the case study there were two: a genre doc (power-up design,
readable bullet patterns, hitbox sizing, boss pacing, scoring) and an effects doc (glow, pooled spawners, bullets drawn in
batches, a stack of screen effects, which effects break on the lighter renderer). The effects doc was merged within
twelve minutes of the pivot and its 15 effect tickets went straight into the backlog.

## 2. Architecture: modular is a requirement, not a hope

When the human asks for something "as modular as possible", translate it into rules the tests can enforce:

- **Composition over inheritance.** Small reusable components (health, hitbox, mover, weapon, emitter, drop table).
- **Content as data.** Weapons, bullet patterns, enemies, waves, stages, bosses, upgrades, effects and skins are resource
  files, so new content needs no code ([godot-architecture.md](godot-architecture.md)).
- **Systems talk through signals** on one event bus and clear interfaces, never hard node paths.
- **One folder is one system with one owner and its own tests.**
- **An "extending the game" guide**: how to add a weapon, an enemy, a stage, an upgrade, an effect and a skin, each in a few
  steps. It doubles as the spec for gap tickets later.

The architecture doc holds the twist, what the slice plays like, the module map, frame and data flow, the extension guide,
the hard-feature plan, testing and a roadmap. Put the engine argument from phase 0 at the top.

## 3. Worker rules and routing tags

`AGENTS.md` is read by every worker before every ticket. The nine rules that the case study started with (kept short
on purpose) generalise to any project:

1. The planner writes the spec and high-level design, not line-by-line detail.
2. Every ticket has a contract before any code: the files it owns, what done looks like, and named tests.
3. Agents hand work off through files (the ticket, the backlog, a progress note), not chat history.
4. Each worker owns one subsystem; connect systems with signals.
5. Never hand-merge generated scene or resource conflicts: keep one side and redo the other change.
6. Commit engine metadata files with their sources, and move them together.
7. Code is never reviewed by the agent or model that wrote it.
8. A "done" message is not proof; the contract tests are.
9. A ticket moves up a tier after two failed tries, or when it spans systems.

Routing tags go on every backlog row (see [routing.md](routing.md)): a **planner** tier for specs, contracts and
cross-system review; an **architect** tier for multi-file work and the hard feature; a **fast implementer** tier for
small single-system tickets; and a **routine** tier for edits, tests and retries. Later rules grew out of use and are
in [lessons.md](lessons.md): targeted tests only, stop and quote when a pinned test blocks you, quota stops.

## 4. Give the one hard feature a slot now

If the brief names a feature that needs special hardware (the case study: a compute-shader particle field to be built
and verified on a cloud GPU), do not build it yet and do not fake it. Add its **module boundary**: an interface
(capacity, live count, supported, implemented, status), a stub that visibly does nothing, a CPU fallback that runs
everywhere, and a section saying exactly what the hardware session must build and how it will be verified. Mark every
clip made on the fallback as such ([media.md](media.md)).

## 5 and 6. Art contract, then style audition

Art is where agent swarms most often drift, so fix the contract (names, sizes, orientation, frame counts, fallback rules)
before any art is made, and let several styles compete on the same list. Both steps have their own guide:
[assets.md](assets.md). The case study rendered five Blender styles from one shared asset list with test-first
acceptance tests, reviewed them as contact sheets, picked one for the first level and assigned the others to later levels
as data.

## 7. Plan to tickets

The backlog is the plan in a form the loop can run. Turn each system in the module map into tickets like this:

1. **Split by system, then by concern.** One ticket owns one concern in one system, about one to six files.
2. **Disjoint ownership.** No two open tickets own the same file. Files several tickets need (the event bus, the main
   scene, the rule set) get **one owner** in a shared-contracts table; everyone else asks that owner through a progress note.
3. **Module first, wire later.** Each new system is a standalone module ticket (new files only). A separate WIRE ticket
   registers it after it lands, depends on it, and runs one or two at a time. See [tickets.md](tickets.md).
4. **Name the tests.** Every ticket lists the exact test names. "Write tests" is not a spec.
5. **Tag a route** from the routing tags above, and a status.
6. **Index it** in one table (id, title, route, status) so the human can read the whole plan on one screen.
7. **Import** the rows as cards: `gdr ticket add tickets.json`, then move the first wave to `ready`.

[backlog.md](../templates/backlog.md) is the layout. Do not try to write every ticket up front. The first backlog should
fill the first wave and the first WIRE tickets. The orchestrator writes gap tickets from the design docs as slots free
([tickets.md](tickets.md)), and audits for what was built but never used ([lessons.md](lessons.md), `gdr audit`).

## 8. First slice and the gate

The planner (or the first workers) deliver the first playable slice, with a filming command and a seeded autoplay bot.
Show the human a clip and the contact sheets, label them honestly, and get a yes on the plan. After that the board, not the planner, is
the source of truth.

## Case study: what phase 1 produced

The shooter's planning pull request landed at 4:37 PM on December 11, about 95 minutes after the pivot, and contained:

- two research docs, an architecture doc with a module map, an extension guide and the hard-feature plan, and a worker-rules
  file with the nine rules and routing tags;
- an asset contract with a test that fails if the game ever asks for a sprite key the contract does not list;
- a backlog index of **39 tickets** (24 small single-system, 7 routine, 5 multi-file architecture, 3 spec-writing), 15 of
  them the effect library from the research doc, with a shared-contracts table naming one owner for each shared file;
- five audition styles already merged, and the neon style's first-level asset table committed.

Workers then started the loop, and the first merged feature pull requests landed within about two hours.

Previous: [phase 0: ideation](00-ideation.md). Next: [the build loop](workflow.md).
