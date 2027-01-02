# Handoff, 2027-01-02: M3 is closed

Read in the order [AGENTS.md](../AGENTS.md) gives ("Start of every session"), then [project.md](project.md) (it wins where the two differ), then this, then the last three entries of [log.md](log.md). Record Edward's decisions and playtest answers in the log, not in agent memory.

## Where things stand

- **M3 (shell and session flow) is closed.** Edward, 2027-01-02, after the exit check on the iPad with only the Lite 2: "It passes: close M3". All sixteen pieces of [m3-plan.md](m3-plan.md) are merged and live.
- Nothing is half built, and no pull request of this work is open.

## Next: Edward's choice

| Option | What it is | Start with |
|---|---|---|
| [#274](https://github.com/meadestreet/surrender/issues/274) Two-part music | At least two parts in every piece that plays during the game, built as Anthem is | `TITLE` in `scripts/cut-music-loops.py`; clips to him in the chat before anything goes in |
| [#272](https://github.com/meadestreet/surrender/issues/272) The teaching demo | The ship sits still with many locks on enemies | `src/attract-pilot.ts` has the steering to borrow |
| 0.2.0 | M2 and M3 as a release. `CHANGELOG.md`, the version and a tag | Only on his word |
| M4 | One finished stage: section 6 of [game-review-2026-12-25.md](game-review-2026-12-25.md) | A plan, which asks first for frame rates measured on the iPad |

## Deferred

- **Two tabs** each save the whole list of high scores, so a score entered in one can be lost to the other (`enterList` and `stepInitials` in `src/main.ts`). Edward is the only player, on one iPad. The fix: read the saved list again just before entering, and fall back to the one in memory.
- **No music until all nine files have loaded,** 2.9 MB (`play` in `src/music.ts`). #274 will add to it; letting a section play once its own file is in would help.
- **Defects 6 and 9 of the review,** the patrol Warden's exit and the boss meter inside the HUD band: never put to Edward. Check them against today's code first.
- **AGENTS.md** differs from the template at `cc14cb2` only in the order of two lines in section 12, and project.md still names `a3a01a0` as its source.
- The five wording corrections in project.md under "These come from the repository" wait for his word.
- From M2: the Lite 2's Select report (piece 4b), and proposal P13 of that plan.

## The music

- **The stems:** `https://deadagent.s3.amazonaws.com/` lists the bucket and serves the packs with no sign-in. Subsystem is `stems/Fight Like A Robot V2/Dead Agent - Subsystem (2020 Remaster) - 110bpm.zip`, 685 MB.
- **Cutting one piece:** `python3 scripts/cut-music-loops.py "<unpacked folder>" title`. Needs numpy and ffmpeg. With no name it writes every file; the ones that should not change differ only by rounding, so restore them with `git checkout`.
- **Fills:** `TITLE_FILLS` holds patterns, a sixteenth to a letter. The song's own fills are in bars 28, 36, 52, 76, 100 and 108, a clean hit to each sixteenth in most of them.
- The agent cannot listen. Level by the sixteenth, and the share under 120 Hz, show kicks, snares and gaps well.

## Working in this kind of workspace

The notes in the handoffs of 2027-01-01 still hold. More:

- **`git add -A` in a worktree took its `node_modules` link into a commit** (#275, removed in #276). `.gitignore` now ignores links of that name too.
- To hear what plays on each screen without ears: run the game on the real clock and read `musicPlayer.current.section` from `combatAudio` (`/src/game-audio.ts`).
- Attract mode's demo at a chosen stop: `__game.scene.getScene("title").scene.start("flight", { demo: true, attract: "demo", stop: "crown" })`, then `__game.step(time, 1000 / 60)`.
- CI takes about four minutes, and runs twice on a branch with a pull request. Attract mode's smoke step is about two of them.
