# Installing kettyl

Choose one installation method. The terminal timer works without a menu bar or panel icon. For desktop notifications and controls, see [macOS](#macos) or [KDE Plasma and GNOME](#kde-plasma-and-gnome).

## Homebrew

Homebrew installs Python for you.

```sh
brew install kingo55/tap/kettyl
```

## Release installer

With Python 3.8 or later installed, run:

```sh
curl -fsSL https://github.com/kingo55/kettyl/releases/latest/download/install.sh | sh
```

The installer checks the downloaded executable against the release’s SHA-256 checksums. To pin a version, use that release’s installer and set `KETTYL_VERSION`:

```sh
curl -fsSL https://github.com/kingo55/kettyl/releases/download/v0.1.0/install.sh | KETTYL_VERSION=0.1.0 sh
```

## From a checkout

With Python 3.8 or later, you can run kettyl directly without installing it:

```sh
git clone https://github.com/kingo55/kettyl.git
cd kettyl
./kettyl 15m "Review PR"
```

To install the checkout, run `./install.sh` from the repository root.

## Find the installed command

Both installers put `kettyl` in `~/.local/bin` without `sudo` or changes to your shell settings. When installing from the current checkout, `./install.sh` checks Python and runs the new command with `--version` before replacing an existing installation. If the installer prints a `PATH` hint, use `~/.local/bin/kettyl` directly or run this in your current shell:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

Run `kettyl --version` to check which executable your shell finds. To request a notification immediately, run `kettyl 0`. Press Enter after completion to dismiss pending reminders.

## macOS

On first use, kettyl creates a local `kettyl.app` notification helper. Allow notifications for **kettyl**, not Script Editor. If no banner appears, check **System Settings → Notifications → kettyl** and your Focus settings. If setup or delivery fails, kettyl warns once and skips further desktop notifications for this session. Terminal reminders, menu controls and logging still work.

Hover over the menu bar kettle for the session name and finish time. Click it to see remaining and elapsed time for the current countdown. Each timer starts with a random color; colors can repeat.

| Control | Action |
| --- | --- |
| **Session name** (pencil) | Edit the name or choose a color for this timer. Save an empty name to clear it. |
| **Pause Timer / Resume Timer** | Freeze the countdown or continue with the same time left. |
| **Add 5 Minutes / Add 10 Minutes** | Extend without unpausing or resetting elapsed time. From **Done**, begin another countdown in the same session. |
| **Restart Timer…** | Restart at the original duration. Resume first if paused. The elapsed display resets, but history retains earlier active time. |
| **End Session / Dismiss** | Cancel a running or paused session, or close a completed one. |

## KDE Plasma and GNOME

### Notifications

Run kettyl in your logged-in graphical session. Install `notify-send` if it’s missing (`libnotify-bin` on Debian/Ubuntu, `libnotify` on Fedora/Arch). Test the desktop first, then kettyl:

```sh
notify-send -a kettyl kettyl "Test notification"
kettyl 0 "Linux smoke test"
```

Both request a banner attributed to **kettyl**. Do Not Disturb or desktop preferences can hide it. If `notify-send` is missing or fails, kettyl warns once and continues with terminal messages and any enabled sounds.

### Optional panel kettle

Install GTK 3, PyGObject for the system Python, and either the `AyatanaAppIndicator3` or `AppIndicator3` typelib. On Arch, install `python-gobject`, `gtk3` and `libayatana-appindicator` (or `libappindicator`). Use Plasma’s System Tray or enable an AppIndicator-compatible GNOME Shell extension.

Click the kettle to see time remaining, pause or resume, add five minutes, or end the session. If the panel menu is unavailable, kettyl prints a hint and continues without it. Use `--no-menu` to skip the indicator and hint.

When an SSH or agent session has no display, kettyl looks for the desktop display in `systemctl --user show-environment`. Without a running desktop session, use the [terminal controls](../README.md#run-in-the-background).

## Upgrade or uninstall

| Installation | Upgrade | Uninstall after stopping timers |
| --- | --- | --- |
| Homebrew | `brew upgrade kettyl` | `brew uninstall kettyl` |
| Release installer | Rerun the [latest installer](#release-installer). | `rm "$HOME/.local/bin/kettyl"` |
| Installed checkout | Update the checkout and rerun `./install.sh`. | `rm "$HOME/.local/bin/kettyl"` |
| Direct checkout | Update the checkout. | No separate installation to remove. |

Removing the executable leaves your [settings and history](configuration.md) intact. To discard the macOS helper, remove `~/Library/Application Support/kettyl`. Delete the config file only to reset preferences, and the history file only to erase saved sessions.
