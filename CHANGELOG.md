# Changelog

All notable changes to Clawd are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.5-beta] - 2026-12-14

### Added

- An Arcade section in the context menu with three games that run directly on the desktop instead of in a separate window. The wallpaper, the pet and every open program stay visible throughout a round.
  - Taskbar fishing: cast towards the taskbar, wait for a bite and hook it. 45 seconds, four fish with different weights and scores.
  - Window hopper: run and jump across the top edges of real windows, ride windows that move and collect cookies. 60 seconds.
  - Desktop golf: a ball with gravity, bounce, friction, wind and collision against window edges. Three holes, drag to aim with a trajectory preview, and one extra stroke for an out-of-bounds ball.
- A transparent playfield that spans the virtual desktop and lets clicks through everywhere except the pet, ball, cookies and HUD, so the programs underneath stay usable during a game.
- Global keyboard controls: the games keep responding after another window is clicked. Space, arrow keys and A/D play; Esc leaves at any time.
- Nine arcade achievements: first game, 25 games, all three games, 10 and 50 fish, 25 and 100 cookies, 1 and 9 holes. 40 achievements in total.
- Headphones, a new hat unlocked at 25 arcade games.
- An Arcade block in the stats window with the best fishing score, best hopper score, fewest golf strokes and games played.
- XP from finished games, counted in the level progression.
- `--smoke` now opens and closes each arcade game in addition to the windows, so a package can check the whole interface in one run.

### Changed

- The save format adds arcade counters and best results next to the existing stats; older saves load unchanged.
- The context menu groups the three games under Arcade, between Looks and the sleep options.
- The stats window is taller to fit the Arcade block between the counters and the achievements summary.
- Hats and glasses stay on the pet while it plays.
- The real pet waits in place off-screen during a round and returns to the same spot afterwards, instead of wandering behind the game.

## [1.3.0] - 2026-12-13

### Added

- 31 achievements built around the way the pet is used.
  - Interaction goals: first petting, 100 and 500 pettings, first feeding, 50 and 100 feedings, first throw, 50 and 200 throws.
  - Long-term goals: 100 metres and 1 kilometre walked, 1, 10 and 50 hours together, 1 and 10 hours of sleep, levels 5, 10 and 15.
  - Desktop goals: 10 and 50 dances, 1 and 25 wall climbs, 1 and 25 rides on moving windows, 1 and 5 renames.
  - Collection goals: try on a hat or glasses, and keep a 3, 7 or 30 day streak.
  - Every achievement keeps its unlock date and shows a progress bar until it is reached.
  - Unlocking one shows a toast above the pet and a burst of confetti.
- A dedicated achievements window with pixel badges, per-achievement progress and an overall counter, opened from the context menu or from the stats window.
- The achievements window filters entries by All, Unlocked and In progress, scrolls by wheel, PageUp/PageDown or the scrollbar, and keeps the list aligned to whole rows.
- Hats and glasses: a beanie, a cap, a top hat, a crown, round glasses, shades and a monocle, each unlocked by a specific achievement.
- A Looks window with a live preview of every item on the pet, showing locked items, their unlock condition and the current selection. The outfit is remembered between launches.
- Seasonal ambience with Off, Auto by month and explicit Winter, Spring, Summer and Autumn modes.
  - Winter brings small snowflakes, autumn brings falling leaves, spring brings drifting petals and summer brings warm pollen motes.
  - The effect is a click-through layer that sits behind normal windows, appears only over the wallpaper and never interferes with programs.
  - The pet does not interact with the effect in any way.
- A daily streak that counts days in a row and is shown as a flame in the stats window, with achievements at 3, 7 and 30 days.
- Three pet sizes, Small, Medium and Large, selected from the context menu and remembered between launches. Medium keeps the original size.
- Update notifications: Clawd checks the GitHub release feed on launch, shows a toast when a newer release exists, and adds an `Update to …` menu item that opens the release page.
- A `What's new` window that displays the changelog entry for the current version, with a link to the release page.
- A `Check for updates` menu item for an immediate check, plus a switch for automatic update notifications. Checks fail silently when offline.
- English and Russian localization for the whole interface, including achievements, the Look picker, update messages and the changelog viewer. English is the default.
- Single-instance guard: a second launch exits quietly instead of creating a duplicate pet and competing for the same save file.
- Crash protection: unexpected errors are written to `%APPDATA%\Clawd\errors.log`, and the animation loop keeps running after a failed frame.
- Persistent window behaviour: "Always on top", language, size, outfit, seasons and update preferences are remembered between launches.
- `--version` prints the release number, shown in a dialog in the packaged build.

### Changed

- The stats window is built around personal progress: level and XP, a day-streak flame, the pet with its current outfit, interaction counters, sleep and time together, distance, and an achievements summary that opens the full list.
- The achievements window is designed for a longer list: a counter and overall progress, filters, fixed-height rows and a scrollbar.
- The context menu is dark, matching the windows, and grouped into actions, appearance, help and startup options. Size and seasons live in submenus.
- Riding a moving window keeps a soft spring lag capped at 8 pixels; the sprite no longer skews or stretches while the window moves.
- Movement and gravity are time-based, so the pet keeps the same speed and behaviour at any frame rate.
- XP now comes from pettings, throws, feedings, dances, wall climbs, window rides and renames; golf no longer contributes.
- The interface scales with the system DPI, including the pet, the seasonal layer and every window.
- Saving writes both the portable copy and the `%APPDATA%\Clawd` mirror on every autosave; loading falls back through the live file, its `.bak`, the mirror and the mirror's `.bak`.
- Autostart keeps its `Run` command in sync when the program is moved.
- `--smoke` opens the stats, achievements, Looks and What's new windows plus a season before exiting, so the whole interface can be checked in one run.
- The pet sprite is cached per pose, size and outfit, and redrawn only when its appearance changes, which keeps the animation light.
- Window and taskbar scanning runs less often while the pet sleeps, reducing the idle footprint.
- Autosave runs every two minutes and on exit, so progress survives an unexpected shutdown without constant disk writes.
- On multi-monitor desktops the pet lands on the ground of the monitor it fell over.
- Wind particles follow the direction in which a window is dragged.

### Removed

- The Desktop Golf minigame, including the flag window, drag launch, power bar and aim arrow.
- The `holes`, `best_hole` and `golf_strokes` stats and their cards in the stats window.
