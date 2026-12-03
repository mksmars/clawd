# Changelog

All notable changes to Clawd are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-03

### Added

- Stats window opened from the context menu, with a dark card layout, pet avatar, level and XP progress.
- Stat tracking for pettings, throws, feedings, sleep time, total time together, distance walked, games played and best score.
- Pet renaming directly from the stats window. The default name is `clawd`.
- Persistent state in `clawd_state.json`: name, position, counters and accumulated time are restored on launch.
- Periodic autosave and save-on-exit.
- Cursor-based petting: moving the mouse back and forth over the pet spawns hearts and increases the pettings counter.
- Vertical gaze tracking: the pet's eyes now follow the cursor up and down as well as left and right.
- Feeding action: a cookie drops onto the pet, hearts appear and the feedings counter increases.
- Two mini-games:
  - **Catch the cookies** — move the mouse to catch falling cookies for 30 seconds.
  - **Jumping** — click or press Space to jump over obstacles.
- Mini-game score tracking, games-played counter and a persistent best score.
- Level and XP progression based on interactions and mini-game results.
- Distance walked counter displayed in metres.
- Autostart toggle in the context menu, registered under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
- Application icon support for the stats and mini-game windows.
- One-file PyInstaller build support with the icon embedded in the executable.
- State file is stored next to the executable when running as a frozen build.

### Changed

- Dance animation moves the pet's attached side arm blocks up and down instead of moving its legs.
- Legs remain static during the dance.
- The UI is fully translated to English.
- Context menu reorganized into Feed, Dance, Throw, Mini-games, Stats, Move here, Sleep / Wake, Always on top, Autostart and Exit.
- Single clicks no longer count as petting; petting is now based on cursor movement.
- Sleep and total play time are tracked continuously and included in the stats window.
- The stats window refreshes live while open.
- Original body sprites, palette and pixel proportions are preserved.

### Removed

- Click-to-pet behaviour.
- Leg movement during the dance animation.
- Eating mouth animation.
- The old `Pet` context-menu entry.
- Russian UI strings.

### Fixed

- State persistence when running as a PyInstaller one-file executable.
- Autostart command generation for both source runs and frozen builds.
- Duplicate stats and mini-game windows are now focused instead of reopened.
- Safer stats-window refresh after the window is closed.
- Window icon loading with a fallback when the icon file is unavailable.
