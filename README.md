# kettyl

A foreground focus timer for macOS (Python 3.8+) or Linux (also requires `notify-send` and a desktop notification service).

Run `./kettyl` for the configured duration, `./kettyl 5m` for five minutes, or `./kettyl 90` for 90 seconds. Durations accept whole numbers with an optional `s`, `m`, or `h` suffix. For a command on your PATH, copy the executable into a PATH directory, e.g. `install -m 755 kettyl ~/.local/bin/kettyl` if that directory exists and is on your PATH.

Name a session with `./kettyl 15m "Review PR"`. The terminal shows the estimated local finish time. On macOS, a ring fills clockwise around the kettle as the countdown progresses. The menu bar shows time remaining and a dot if the session has a label. Hover for the label and finish time, or click the kettle to also see exact elapsed and total time for the current countdown. Adding time increases the total; restarting or resuming after **Done** starts a new progress ring without erasing logged work.

The kettle menu has these controls:

- **+5 min / +10 min:** Add time to the countdown, or resume a finished session for that long.
- **Start Over:** Reset the countdown to its original duration without losing time already worked.
- **Edit Label…:** Rename the session, or clear the field and save to remove the label and dot.
- **End Timer:** Stop a running session early and log it as cancelled. After completion, **Dismiss** closes the session and logs it as completed.

Sessions are logged locally to `~/.local/state/kettyl/sessions.jsonl` (or `$XDG_STATE_HOME/kettyl/sessions.jsonl`). Each JSON line records the final label, UTC start/end timestamps, original planned seconds, accumulated active seconds, and whether the session completed or was cancelled. Extensions and restarts stay in one entry; time spent waiting at **Done** does not count. Set `log_sessions = no` under `[timer]` to disable history.

With sound enabled, kettyl plays a short Pop at 5, 4, 3, 2, and 1 seconds remaining on macOS. Linux uses the interactive terminal bell. Set `sound = no` to mute both countdown cues and notification sounds.

Ctrl-C cancels a running timer. At completion kettyl requests a desktop notification and, by default, sends two reminders 30 seconds apart. On macOS, **Done** stays in the menu bar for at least 30 seconds, or until the last reminder if that is later. Resume the session to stop those reminders, or dismiss it from the menu or by pressing Enter in the terminal. The finished session is logged when it closes. Use `--no-menu` for terminal-only controls without the extra 30-second window. Notification permissions, Focus settings and desktop sound policy control actual delivery.

On macOS, completion and reminders come from a local `kettyl.app` helper with the kettle icon. Allow notifications for **kettyl** when prompted; its permission is separate from Script Editor’s.

To customize, create `~/.config/kettyl/config.ini` (or `$XDG_CONFIG_HOME/kettyl/config.ini`). All keys are optional. Built-in settings:

```ini
[timer]
seconds = 1500
sound = yes
reminders = 2
interval = 30
```

Set `reminders = 0` for a single alert or `sound = no` for quiet notifications. The interval is in seconds. Try `./kettyl 0` to check notification permissions without waiting.
