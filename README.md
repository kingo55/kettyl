# kettyl

![kettyl — Start in Terminal. Keep time in the menu bar. Example: kettyl 15m "Review PR".](assets/kettyl-hero.svg)

kettyl is a focus timer for macOS and Linux. Run it in a terminal with `kettyl 15m "Review PR"` or in the background with `kettyl start 15m "Review PR"`. Both modes notify you when time is up. The optional menu bar or panel kettle shows progress and lets you control the session.

In this demo, an [agent](#working-with-agents) starts a 15-second timer, which is then paused, resumed and dismissed from the menu bar kettle:

![Demo: an agent runs kettyl --detach 15s Demo. The kettle counts down in the macOS menu bar, the timer is paused and resumed from the kettle’s menu, reaches Done and is dismissed.](assets/kettyl-demo.gif)

## Install and start

**With Homebrew** (includes Python):

```sh
brew install kingo55/tap/kettyl
```

**With the release installer** (requires Python 3.8 or later):

```sh
curl -fsSL https://github.com/kingo55/kettyl/releases/latest/download/install.sh | sh
```

The installer verifies the download against the release’s SHA-256 checksums. To install a specific version, use that release’s installer and set `KETTYL_VERSION`:

```sh
curl -fsSL https://github.com/kingo55/kettyl/releases/download/v0.1.0/install.sh | KETTYL_VERSION=0.1.0 sh
```

**From a checkout** (requires Python 3.8 or later):

```sh
git clone https://github.com/kingo55/kettyl.git
cd kettyl
./install.sh
```

The installer puts `kettyl` in `~/.local/bin`. No `sudo` is needed, and it doesn’t change your shell settings. If it prints a `PATH` hint, run the suggested `export` before starting the timer. Prefer not to install? Run `./kettyl 15m "Review PR"` directly from the checkout.

**To upgrade**, run `brew upgrade kettyl`, rerun the latest release installer, or update your checkout and rerun `./install.sh`, depending on how you installed it.

Start a timer with `kettyl 15m "Review PR"`.

The terminal prints the estimated finish time and counts down. Leave it running. On macOS, the menu bar shows the time remaining and a color dot. Each new timer starts with a random swatch; colors can repeat. Hover for the session name and finish time, or click for time left and time elapsed in the current countdown.

Run `kettyl` without arguments for the default 25 minutes. Durations are whole numbers: `90` or `90s` for seconds, `5m` for minutes, `1h` for an hour.

**Try notifications without waiting:** run `kettyl 0`. On macOS, kettyl creates a local `kettyl.app` notification helper. Allow notifications for **kettyl** when prompted, not Script Editor. If no banner appears, check **System Settings → Notifications → kettyl** and your Focus settings. If setup or delivery fails or times out after five seconds, kettyl warns once and skips further desktop notifications for this session. Terminal reminders, menu controls and logging still work.

### KDE Plasma and GNOME

Use the same install and timer commands. The countdown, `p` + Enter to pause/resume, reminders, and session history work without a panel icon or shell extension.

For banners, run kettyl in your logged-in graphical session and install `notify-send` if it’s missing (`libnotify-bin` on Debian/Ubuntu, `libnotify` on Fedora/Arch). Try `notify-send -a kettyl kettyl "Test notification"` first, then `kettyl 0 "Linux smoke test"`. Both request a banner attributed to **kettyl**; Do Not Disturb or desktop preferences can hide it. If the command is unavailable or fails, kettyl warns once and continues with terminal messages and any enabled sounds. Press Enter after completion to dismiss pending reminders.

**Optional panel kettle:** install GTK 3, PyGObject for the system Python, and either the `AyatanaAppIndicator3` or `AppIndicator3` typelib. On Arch, the packages are `python-gobject`, `gtk3`, and `libayatana-appindicator` (or `libappindicator`). Use Plasma’s System Tray or enable an AppIndicator-compatible GNOME Shell extension. The kettle and its progress ring are drawn in the session’s timer color; click it for remaining time, Pause/Resume, Add 5 Minutes, and End Session. If the panel menu is unavailable on your desktop, kettyl prints a one-line hint and continues in the terminal. Use `--no-menu` to skip the indicator and hint.

Timers started over SSH or by an agent have no display of their own. kettyl then looks up the desktop session’s display from the systemd user manager (`systemctl --user show-environment`) and shows the kettle on that desktop; no extra variables or flags are needed. Without a running desktop session it stays in the terminal.

## Running and finishing

macOS menu controls:

| Control | What it does |
| --- | --- |
| **Session name** (trailing pencil) | Select the name to edit it and choose a color swatch without interrupting the timer. Save an empty name to clear it. The color dot appears next to the menu bar kettle and the session name, and applies only to this timer. |
| **Pause Timer / Resume Timer** | Freeze the countdown, then continue with the same time left. |
| **Add 5 Minutes / Add 10 Minutes** | Add time without resetting elapsed time or unpausing. From **Done**, start a new countdown within the same session. |
| **Restart Timer…** | Confirm a restart at the original duration. The elapsed display resets, but previously spent active time stays in history. |
| **End Session / Dismiss** | Record a running or paused session as cancelled, or close a completed one. |

In an interactive terminal, type `p` and press Enter to pause or resume, including with `--no-menu`. While paused, elapsed time stops accumulating, and countdown sounds and alerts stop. Resume to get a new finish estimate or to use **Restart Timer…**. Keep kettyl running during the break; a paused session can’t be restored after quitting.

Ctrl-C cancels a running or paused timer. At zero, kettyl prints a completion message and requests a notification. By default it repeats the alert twice, 30 seconds apart. When visible, the menu stays at **Done** for 30 seconds or until the last reminder, whichever is later, unless you extend, restart, or dismiss it. Press Enter in Terminal to dismiss. Use `--no-menu` to skip the menu and its extra holding time, not the alerts.

## Working with agents

Ask an agent to pick one item from your task list and suggest a time limit. When you’re ready, the agent can start the timer for you while you do the work. Start one session at a time; kettyl doesn’t read the list or queue the next timer.

Agents should use `kettyl start` so the timer doesn’t depend on the agent’s terminal, tool-call time limit or SSH connection. It starts a detached timer and returns immediately. Omit the duration to use the configured default. `kettyl --detach` still works the same way.

```sh
kettyl start 50m "#21 · Errand run"      # prints: Started timer 48213: #21 · Errand run — finishes at 16:35:06 (3000s)
kettyl status                            # 48213  running  49:58 left, finishes at 16:35:06  #21 · Errand run
kettyl pause                             # 48213  paused  49:40 left  #21 · Errand run
kettyl resume                            # 48213  running  49:40 left, finishes at 16:40:12  #21 · Errand run
kettyl stop                              # end it early; recorded as cancelled
```

A detached timer behaves like a foreground one: menu bar or panel kettle, notifications, reminders, webhooks and history. It has no terminal, so control it with `kettyl pause`, `kettyl resume` and `kettyl stop`, or from the kettle’s menu; its messages and warnings go to `~/.local/state/kettyl/detached.log`. It exits by itself after the last reminder. A paused timer waits until it is resumed or stopped.

`kettyl status` lists every running timer, foreground ones included, and exits 1 when there are none. `kettyl status --json` prints one JSON object per timer, with an `id` and the same fields as a [webhook](#webhooks) request minus `event`. With several timers running, pass `status`, `pause`, `resume` or `stop` a timer id or the start of its label, such as `kettyl stop "#21"`. `pause` and `resume` work on foreground timers too, and fail if the timer is already in that state or at **Done**. `kettyl stop` waits until the timer has written its history entry; stopping a timer that is already **Done** dismisses it and keeps it recorded as completed.

### Machine-readable controls

Use `--json` to avoid parsing terminal text. Capture the `id` from startup and pass it on every command, even if only one timer is running:

```sh
kettyl start 25m "#21 Review PR" --json
# {"id": 48213, "name": "#21 Review PR", "planned_seconds": 1500, "controls_available": true}
kettyl status --json 48213
kettyl pause --json 48213
kettyl resume --json 48213
kettyl stop --json 48213
# {"id": 48213, "name": "#21 Review PR", "stopped": true}
```

The startup receipt confirms launch, not that the timer is still running. If `controls_available` is false, the timer started but couldn't register for control; **don't retry the launch**. `pause` and `resume` return a status object after the transition. `stop` confirms the timer closed, not whether it completed or was cancelled. Errors go to stderr with a nonzero exit code; an empty `status --json` result exits 1 with no output.

Digits alone always select an ID, never a label prefix. For numeric labels, list timers first and use the returned ID. IDs are process IDs; don't reuse them across sessions.

### Session examples

- **Sales follow-up:** `kettyl 5m "Email the prospect"` — spend five minutes writing to the buyer about an open opportunity. End the email with a concrete next step, such as proposing a call on Tuesday.
- **Client project:** Later, run `kettyl 30m "Brief agents on client launch"` to write the goal, constraints, and deliverable for each agent. Share the brief in chat.
- **Human review:** While other agents keep working, run `kettyl 5m "Check kettle in light and dark"` and inspect the menu bar yourself. Report which details are hard to see and in which mode.

**Done** means the time is up, not that the task is complete. Put your findings or next step back in chat or on the task list before moving on.

## Settings and history

Create `~/.config/kettyl/config.ini` to change the defaults (`$XDG_CONFIG_HOME/kettyl/config.ini` if set). All keys are optional:

```ini
[timer]
seconds = 1500
sound = yes
countdown_ticks = 5
heads_up_seconds = 0
reminders = 2
interval = 30
log_sessions = yes
```

`interval` is seconds between reminders; `reminders = 0` keeps only the completion alert. With sound on, each of the final `countdown_ticks` seconds gets a Pop on macOS or a short sound-theme cue on Linux; `countdown_ticks = 0` turns the ticks off without muting the alerts. Set `heads_up_seconds` for one earlier warning, such as `heads_up_seconds = 15`: a single quiet click on macOS (the countdown cue on Linux) when that much time is left. It is skipped for timers that start at or below the mark, and `0` disables it. Linux uses `paplay` or `pw-play` for countdown, completion, and reminder sounds, even when output is captured; without a player or sound file it falls back to the bell in an interactive terminal. `sound = no` mutes the cues and alerts.

History is local: `~/.local/state/kettyl/sessions.jsonl` (or `$XDG_STATE_HOME/kettyl/sessions.jsonl`). Each line records the final label, UTC start/end times, original planned seconds, accumulated active seconds and completed/cancelled status. Pauses don’t create separate entries or count as active time; neither does waiting at **Done**. Extensions and restarts share one entry, so active time can exceed planned time. End the current timer and start a new one when switching tasks so the time stays under the right label. Terminal output escapes control characters in labels without changing the saved label. Set `log_sessions = no` to stop writing new entries.

Kettyl writes the history entry when the session closes, so time added from **Done** is included in the same entry. A completed session closes on its own after the last reminder; nobody has to press Enter. An unexpected timer error or stopping kettyl with `SIGTERM` or `SIGHUP` (for example, closing its terminal) is recorded like Ctrl-C: `cancelled` while running or paused, `completed` once the time was up. A `SIGKILL` leaves no entry.

### Webhooks

kettyl can POST session events to one or more URLs. Add a `[webhook:<name>]` section per endpoint to the same config file; `url` is required (`http://` or `https://`) and `events` is an optional comma-separated list (default: all events):

```ini
[webhook:home-assistant]
url = https://example.org/api/webhook/<id>
events = started, paused, resumed, completed, cancelled
```

| Event | Sent when |
| --- | --- |
| `started` | The timer starts. |
| `paused` / `resumed` | The timer is paused or resumed. |
| `extended` | Time is added with **Add 5 Minutes / Add 10 Minutes**. |
| `restarted` | The timer is restarted at its original duration. |
| `renamed` | The session name or timer color is edited. |
| `completed` | The time is up. |
| `cancelled` | The session ends early: **End Session**, `kettyl stop`, Ctrl-C, `SIGTERM` or `SIGHUP`. |

Each request is a JSON object, sent with `Content-Type: application/json` and `User-Agent: kettyl`:

| Field | Value |
| --- | --- |
| `event` | One of the events above. |
| `state` | `running`, `paused`, `completed` or `cancelled`, after the event. |
| `name` | The session label with surrounding whitespace trimmed, or `null`. |
| `color` | Timer color: `blue`, `green`, `orange`, `purple`, `pink` or `teal`. Random per session; only editable from the macOS menu (**Edit Session**), where a change is sent as `renamed`. |
| `planned_seconds` | Original duration in seconds. |
| `elapsed_seconds` | Active seconds so far; pauses and waiting at **Done** don’t count. |
| `remaining_seconds` | Seconds left; `0` once completed. |
| `started_at` | UTC start time, ISO 8601. |
| `ends_at` | Projected UTC finish time while running, otherwise `null`. |
| `heads_up_seconds` | The configured `heads_up_seconds`, or `null` when it is `0`. A receiver can act at `ends_at` minus this to line up with the heads-up click. |

Delivery happens in the background and never slows the timer. Requests time out after 5 seconds and aren’t retried. If a webhook fails, kettyl prints one warning per webhook per session (naming the section, never the URL) and keeps sending later events. Quitting waits up to 5 seconds for pending events; a `cancelled` or `completed` event can still be lost if an endpoint is slower than that.

The URL is a secret, because webhook URLs usually contain an access id. Run `chmod 600 ~/.config/kettyl/config.ini`. Session labels are sent to the URL too, so don’t point a webhook at a service you wouldn’t trust with them.

**Home Assistant example:** create an automation trigger of type Webhook, then use `https://<host>/api/webhook/<webhook_id>` as the URL. A trigger-based template sensor can show the timer state:

```yaml
template:
  - trigger:
      - trigger: webhook
        webhook_id: <webhook_id>
        local_only: false
    sensor:
      - name: Focus timer
        state: "{{ trigger.json.state }}"
        attributes:
          name: "{{ trigger.json.name }}"
          ends_at: "{{ trigger.json.ends_at }}"
```

Home Assistant answers `200` even for an unknown webhook id, so kettyl can’t detect a wrong id; check that the sensor updates on the Home Assistant side.

## Uninstall

Stop the timer, then run `brew uninstall kettyl` if you installed it with Homebrew, or `rm "$HOME/.local/bin/kettyl"` if you used the installer. If you ran it directly from the checkout, there’s no separate command to uninstall.

**Optional local cleanup:** remove `~/Library/Application Support/kettyl` to discard the macOS helper. Delete the config file only if you want to reset your preferences, and the history file only if you want to erase your saved sessions. Removing the executable alone leaves these files intact.

## Contributing

From the repository root, run `./kettyl 5s "Test session"` to try the countdown, then `python3 -m unittest -v` to run the regression tests. No installation is needed.

For notification bugs, include your OS and Python versions, the command and relevant timer settings (replace private labels), and any terminal warning. Say whether completion and reminders appeared in Terminal, whether a banner or sound arrived, and whether `./kettyl 0 --no-menu` behaved differently. On macOS, include kettyl’s notification permission and Focus status; on Linux, note your desktop environment and whether `notify-send` works separately.

### Releasing

Bump `__version__` in `kettyl`, move the Unreleased changes into a new version section in `CHANGELOG.md`, and set that section’s date on the day you tag it. Commit the changes, then run `git tag vX.Y.Z` and `git push origin vX.Y.Z` with the matching version. GitHub Actions runs the tests and publishes the release. Set the optional `HOMEBREW_TAP_TOKEN` repository secret with Contents write access to `kingo55/homebrew-tap` to update the Homebrew formula automatically.

## License

kettyl is licensed under the [GNU General Public License, version 3 only](LICENSE) (`GPL-3.0-only`).

Copyright © 2026 Robert Kingston.
