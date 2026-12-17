# Changelog

All notable changes to kettyl are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- `kettyl start` launches a background timer. Running `kettyl` without a command still keeps the timer in the foreground.
- `--json` for detached startup, pause, resume and stop. Startup reports the timer ID and whether controls are available.
- `kettyl extend 5m [timer]` adds time to a running, paused or still-open completed session. Use `--json` for the updated status.

### Fixed

- Numeric timer IDs no longer fall back to matching a different timer's label. Empty selectors are rejected.
- Desktop notification commands time out instead of blocking indefinitely. macOS sound cues no longer inherit terminal streams.
- Unexpected timer errors preserve session history and send cancellation events for unfinished sessions.

## [0.1.0] - 2026-12-15

### Added

- Terminal focus timer for macOS and Linux with completion alerts, reminders and a configurable heads-up cue.
- Optional macOS menu bar and Linux tray controls for viewing and adjusting the countdown. Pause or resume from the terminal or the menu.
- Detached timers with commands to check status, pause, resume and stop them.
- Local session history and configurable webhooks for timer events.

[Unreleased]: https://github.com/kingo55/kettyl/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/kingo55/kettyl/releases/tag/v0.1.0
