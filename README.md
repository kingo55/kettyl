# kettyl

A focus timer for macOS and Linux. Start a timer in your terminal or [ask your AI agent](#working-with-agents) to start one for you. Follow the countdown in your menu bar or desktop panel, pause it, or add a few minutes. You’ll get a notification when time’s up.

![An agent starts a 15-second timer. The user pauses, resumes and dismisses it from the macOS menu bar.](assets/kettyl-demo.gif)

## Quick start

Install with Homebrew, then start a 15-minute timer:

```sh
brew install kingo55/tap/kettyl
kettyl 15m "Review PR"
```

[No Homebrew? Use the release installer or run from a checkout.](docs/installation.md)

Leave the terminal open to see the countdown. Type `p` and press Enter to pause or resume. Press Ctrl-C to cancel, or Enter after the timer finishes to dismiss reminders.

Run `kettyl` on its own for 25 minutes by default. Use whole numbers for seconds (`90` or `90s`), minutes (`5m`) or hours (`1h`). To test notifications immediately, run `kettyl 0`.

## Run in the background

Want your prompt back? Start a detached timer instead:

```sh
kettyl --detach 15m "Review PR"
```

The timer keeps running after you close the terminal. Click the kettle to control it, or use these commands from another shell:

| Command | Action |
| --- | --- |
| `kettyl status` | List timers, including foreground timers. |
| `kettyl pause` | Pause the countdown and sounds. |
| `kettyl resume` | Continue with the same time left. |
| `kettyl stop` | Cancel a timer or dismiss one that’s already finished. |

If several timers are running, use the ID from `kettyl status`, for example `kettyl pause 48213`.

By default, kettyl repeats the alert twice, 30 seconds apart, then closes the session. You can also add time from **Done** without starting a separate history entry. Use `--no-menu` to skip the kettle without disabling alerts.

## Working with agents

Give an agent with terminal access on your computer this prompt:

> Read https://github.com/kingo55/kettyl#working-with-agents. Install kettyl if needed, then start a 25-minute background timer called “Review PR”. Tell me when it will finish and keep the timer ID so you can pause or stop it for me.

You can also ask, “Which task on my list could I finish in 15 minutes?” or “Pause my timer while I take this call.” The agent handles the task list. kettyl only tracks time.

**For agents:** Check `command -v kettyl` and `~/.local/bin/kettyl` before [installing](docs/installation.md). Use `kettyl --detach` so the tool call returns immediately. Save the ID printed at launch and check `kettyl status --json` before acting on it. Each timer gets one line of JSON; exit code 1 with no output means no timers. Never reuse IDs across sessions or retry a launch just because the timer isn’t listed.

<details>
<summary>Unreleased: extend a timer and use JSON controls from the current checkout</summary>

Add time with `./kettyl extend 5m` or target a specific timer with `./kettyl extend 30s 48213`. Paused timers stay paused. At **Done**, the added time starts a new countdown in the same session. Use a positive duration and a timer started with the updated executable.

The v0.1.0 release supports `--detach` and `status --json`. In the current checkout, `./kettyl start` also runs in the background and can return a JSON receipt:

```sh
./kettyl start 25m "Review PR" --json
# {"id": 48213, "name": "Review PR", "planned_seconds": 1500, "controls_available": true}
```

Use the returned `id` in place of `48213` below. If `controls_available` is false, the timer started but can’t be controlled from the CLI. **Don’t start another timer.**

```sh
./kettyl status --json 48213
./kettyl pause --json 48213
./kettyl extend 5m 48213 --json
./kettyl resume --json 48213
./kettyl stop --json 48213
# {"id": 48213, "name": "Review PR", "stopped": true}
```

`pause`, `extend` and `resume` return the updated status. If an extension isn’t confirmed, check `status` before retrying to avoid adding time twice. `pause` and `resume` fail if the timer is already in the requested state or at **Done**. `stop` confirms closure, not whether the session completed or was cancelled. Errors go to stderr with a nonzero exit code.

IDs are process IDs. In this checkout, digits only match IDs, never label prefixes. For numeric labels, list timers first and use the returned ID.

</details>

## Guides

- [Installation, desktop setup and troubleshooting](docs/installation.md)
- [Timer settings, reminders and session history](docs/configuration.md)
- [Webhooks and Home Assistant](docs/webhooks.md)
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[GNU General Public License, version 3 only](LICENSE) (`GPL-3.0-only`). Copyright © 2026 Robert Kingston.
