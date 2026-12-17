# Timer settings and history

Create `~/.config/kettyl/config.ini` (or `$XDG_CONFIG_HOME/kettyl/config.ini` if set). Include only the settings you want to change. These are the defaults:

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

## Countdown and alerts

- `seconds` sets the duration when you run kettyl without specifying one.
- `sound = no` mutes countdown cues and alerts without disabling desktop notifications.
- `countdown_ticks` sets how many final seconds get a Pop on macOS or a short sound-theme cue on Linux. Set it to `0` to mute the ticks alone.
- `heads_up_seconds = 15` plays one quiet click on macOS or a countdown cue on Linux with 15 seconds left. Timers that start at or below the mark skip it. Set it to `0` to disable it.
- `reminders` sets how many times to repeat the completion alert. Set it to `0` for just the initial alert. `interval` is the number of seconds between reminders and must be at least `1`.

On Linux, kettyl uses `paplay` or `pw-play` for sounds, even when output is captured. If the player or sound file is unavailable, it falls back to the bell in an interactive terminal.

A paused timer waits until you resume or stop it. Quitting won’t preserve a paused countdown. At zero, a visible menu stays at **Done** for 30 seconds or until the last reminder, whichever is later. You can dismiss, extend or restart the timer during that time. `--no-menu` skips the menu’s extra waiting time, not the reminders.

## Session history

kettyl stores history in `~/.local/state/kettyl/sessions.jsonl` (or `$XDG_STATE_HOME/kettyl/sessions.jsonl` if set). Each line records the final label, UTC start and end times, original planned seconds, accumulated active seconds and `completed` or `cancelled` status. Set `log_sessions = no` to stop writing new entries.

- Pauses and time spent at **Done** don’t count as active time.
- Extensions and restarts share one entry, so active time can exceed planned time. When switching tasks, end the current timer and start another to keep time under the right label.
- Terminal output escapes control characters in labels without changing the saved label. If you configure [webhooks](webhooks.md), labels also go to those endpoints.

kettyl writes the entry when the session closes, so time added from **Done** counts toward the same session. A completed session closes automatically. `kettyl stop` waits for closure. Like Ctrl-C, it cancels a running or paused timer but leaves a finished timer marked `completed`.

In the current checkout, unexpected timer errors, `SIGTERM` and `SIGHUP` follow the same history rules as Ctrl-C. `SIGKILL` leaves no entry.

## Background timers

Detached timers use the same settings, menu, reminders, webhooks and history as foreground timers. Messages and warnings go to `detached.log` in the same state directory as `sessions.jsonl`.

`kettyl status`, `pause`, `resume` and `stop` accept a timer ID or the start of a label, for example `kettyl pause "Review"`. Use an ID when labels overlap. `kettyl status --json` prints one object per matching timer with an `id` and the [webhook fields](webhooks.md#request-body) except `event`.

In the current checkout, `kettyl extend 5m "Review"` adds five minutes to the matching foreground or background timer. It preserves the original planned duration, elapsed time and pause state. Add `--json` for the updated status. An extension from **Done** works only while the session is still open.
