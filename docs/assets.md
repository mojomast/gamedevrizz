# Art in a swarm: contract, audition, wiring, review

Art is where parallel workers drift fastest: file names disagree, sizes disagree, an asset exists that nothing uses, a
style looks wrong that no test can see. This guide is the art half of the method. The templates are
[asset-contract.md](../templates/asset-contract.md) and [style-audition.md](../templates/style-audition.md).

## 1. The asset contract

A contract is one document and one test. The document lists every art **key** the game can ask for (name, kind, size,
frame count, fallback aliases, who uses it). The test fails when the game asks for a key the document does not list.
Code never names a file path: data files map keys to folders, and missing art falls back to an audition and then to a
placeholder, so the game always runs.

**Every art key needs a contract row and fallback aliases.** The case study learned this the hard way: a wiring pull
request that pointed level data at new background keys failed CI on both operating systems because the keys had no row in
the contract and no alias to the base art. The fix, a small ticket that added the rows and aliases, had to merge before
the wiring pull requests could be re-run. Make "contract row plus aliases" part of every WIRE ticket's acceptance, or
give the first wiring ticket for a new level ownership of it.

Keep a **stand-ins** list. A boss that borrows another boss's sprite until its own art lands is fine, if the list says which
ticket removes it. A guard test that fails when level data uses keys from another level finds the ones you forgot.

## 2. Style auditions

When the look is undecided, let several styles compete on one asset list ([style-audition.md](../templates/style-audition.md)):

1. One shared table of names, kinds and sizes. Every style and every test reads it.
2. Acceptance tests first, so every worker is held to the same bar and nobody can edit it.
3. One art worker per style, each producing a build script, its PNGs and a short style note.
4. Re-render each one in a clean container and compare, then review the contact sheets at game size.
5. The decider picks a style for the first level and assigns the others to later levels as data. Runners-up stay as
   selectable skins so the human can flip between them in the running game.

The case study audited five styles (a pixel look, flat low-poly, organic biomech, neon synthwave and toon with outlines)
from one list of eleven files, and merged all five within about 50 minutes of starting them. The human
picked neon for level 1, and the plan assigned the other four styles to levels 2 to 5.

## 3. Art workers write deterministic builds

An art ticket is code that makes pictures. Every art ticket ships:

- a **build script** that regenerates every output from scratch with no network, addons or downloaded textures, and a
  fixed seed where randomness is used;
- the **output files**, committed;
- a **contact sheet** that tiles every new file, plus a game-size row, for the human or a reviewer to look at;
- a **small asset test** (exact size, alpha, frame count, tileable edges, slot positions that must line up with the base art).

The orchestrator **re-renders the script in a clean container** and compares it with what the worker committed. If the
two differ, the worker's output is not reproducible and the ticket goes back. On machines without the renderer the
asset tests can run against the committed files only; say so in the evidence.

## 4. Split art from wiring

**Art pull requests only add files.** They do not edit data, scenes or code. A separate WIRE ticket switches data to the
new key, adds the contract row and aliases, and updates any test that pinned the placeholder. Why:

- Art workers are slow and often held (quota, queue). Wiring should not wait for them or block on them.
- Art lands with no behaviour change, so its CI is quick and a revert is trivial.
- Leases stay disjoint: art owns folders, wiring owns the shared registry files.

## 5. Audit for built-but-never-wired

Module-first and art-split workflows have a failure mode: the work is merged and nothing uses it. In the case study an audit
found about **18 gameplay modules** merged "wiring deferred" with zero users in the game, **15 set-piece images** for three
levels sitting on main unused, and HUD art for four levels that had been verified earlier but never landed, so new
workers were briefed to make it again. Run the audit as a loop step ([workflow.md](workflow.md)):

```sh
gdr audit                 # unwired modules and art, verified-but-unlanded cards, duplicate leases
gdr audit --strict        # exit 1 on any finding, for CI or a routine
```

An audit finding becomes a WIRE ticket, a land-or-drop decision, or a deliberate "not yet" note. It also asks the
design-level question the tool cannot: **can a normal run reach this content?** (In the case study, two levels were
reachable only by a command-line flag because the run was three sectors long.)

## 6. Readability review: look at the game, not the tests

Tests cannot see "too busy". After art or effects land, capture real screenshots and short clips from the real
game with a fixed seed and look at them with the HUD on. Things the case study caught that way, and no test did:

- Two backgrounds were too bright and busy behind the bullets. The cause was not the background art but the scrolling
  **track layers** in front of it; the fix was a tint on those layers.
- A shop screen showed **blank cards**: a wrapped label had collapsed to zero width. A screenshot harness drove the real
  screen with real data, and a minimum card width fixed it.
- A results screen showed the same stats twice, because an old stats list stayed on screen next to the new panel
  (protected tests asserted the old list, so the fix could not touch them).

Make the harness a script that opens a screen with seeded data and writes a PNG, run it after each batch of merges,
and send the human the before and after. Dim, thicken, add negative space: ask art workers for "fewer, thicker lines
and clearer silhouettes" rather than "less busy".

## 7. Checklist for an art ticket
- [ ] Key, size and frames are in the contract; aliases exist for every level that can show it
- [ ] Build script re-renders identically in a clean container
- [ ] Contact sheet looked at by someone who is not the author
- [ ] Asset test passes; no data, scene or code files touched
- [ ] A WIRE ticket exists (or is not needed) and names the stand-in it removes
