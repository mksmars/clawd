# Changelog

All notable changes to Clawd are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] - 2026-12-04

### Added

- Wall running: the pet grabs the vertical edge of a window, rotates 90° and runs up or down it. Reaching the top or bottom makes it let go and fall.
- Screen-edge running: the left and right borders of the desktop are climbable surfaces too.
- Window riding with spring physics: when a window is dragged under the pet, it follows with a damped lag, leans and leaves wind particles.
- Desktop Golf integrated into the desktop, with no separate game window:
  - A flag is planted on a real window or on the taskbar.
  - The pet is launched with a drag, with a power bar and direction arrow in the HUD.
  - The hole counts when the pet lands next to the flag on the same surface.
  - Confetti, hearts and a short victory dance on a hole-in.
- Golf holes follow their target window and relocate when the window is moved or closed.
- Persistent golf stats: holes played, best hole and total strokes.
- Multi-monitor support: platforms and the taskbar are detected for every monitor's work area.
- Cached window scanning (12 Hz) and cached monitor layout to keep the frame rate stable.
- State fallback to `%APPDATA%\Clawd` when the program folder is not writable, with `.bak` backups.
- `--smoke` launch flag for a short self-test run.
- New pixel-art sprites for the golf flag, hole, wind, dust, confetti and the lost-window alert.

### Changed

- Sprite rendering now goes through a shared grid builder, so the same pixel art is rotated for wall running.
- The stats window shows holes played and the best hole instead of games played and best score.
- The context menu contains Desktop golf / End golf instead of Mini-games.
- The pet waits for a shot while a golf hole is active instead of walking around the desktop.

### Removed

- The separate mini-games window.
- The Catch the cookies and Jumping mini-games.
- The `games` and `best` stats, replaced by `holes`, `best_hole` and `golf_strokes`.
- The non-functional "Move here" context-menu item.
