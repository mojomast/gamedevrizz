<!-- Phase 0 template. Give it to the planner; check the plan against it at the gate. -->
# Constraints checklist

Tick each item, or write "not applicable" with a reason. An unticked item blocks the phase 0 gate.

## Platform and showing it
- [ ] Runs natively on: <operating systems>, with one command or click
- [ ] Filming: a capture command with a fixed seed and an autoplay bot; capture method named (for example the engine's movie writer)
- [ ] Clips are labelled when they are previews, use placeholders or ran on a fallback renderer

## The one hard feature
- [ ] Named: <feature> · built and verified on: <special hardware or service>
- [ ] Has a module boundary, an interface, an honest stub and a fallback that runs everywhere
- [ ] A section says exactly what the special session must build and how it is verified

## Built for parallel workers
- [ ] One folder is one system with one owner and its own tests
- [ ] Content is data (resources), systems talk through signals, new files first and wiring later
- [ ] Headless tests run on every shipping operating system, and CI runs them on each pull request
- [ ] A contract for art (names, sizes, orientation, frame counts) exists before art is made

## Visual bar
- [ ] What "visually complex enough" means for this project: <for example layered parallax, glow, particles, screen shake>
- [ ] Research doc for effects and rendering limits written and cited

## Hygiene and gates
- [ ] Repository visibility: <private | public> and who authorised it
- [ ] No secrets, hosts, usernames, absolute paths or private URLs in any file; scans run before every push
- [ ] Nothing is published, pushed outside the project repository, or paid for without the decider's yes
- [ ] Human gates written down: merges, tags, releases, deploys, closes, settings, spend, restarts
