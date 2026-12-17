# Contributing to kettyl

## Run locally

From the repository root, try a short countdown and run the regression tests. No installation is needed.

```sh
./kettyl 5s "Test session"
python3 -m unittest -v
```

## Demo updates

Keep the existing README demo unless the workflow changes. For new recordings, link to a hosted video or GIF rather than committing another large binary to Git history.

## Report a notification bug

Include your OS and Python versions, the command, relevant timer settings and any terminal warning. Replace private labels and omit webhook URLs.

- Did completion and reminders appear in the terminal? Did a banner or sound arrive?
- Did `./kettyl 0 --no-menu` behave differently?
- On macOS, include kettyl’s notification permission and Focus status.
- On Linux, note your desktop environment and whether `notify-send` works separately.

## Releasing

Bump `__version__` in `kettyl`, move the Unreleased changes into a new version section in [CHANGELOG.md](CHANGELOG.md), and set that section’s date on the day you tag it. Commit the changes, then run `git tag vX.Y.Z` and `git push origin vX.Y.Z` with the matching version. GitHub Actions runs the tests and publishes the release. Set the optional `HOMEBREW_TAP_TOKEN` repository secret with Contents write access to `kingo55/homebrew-tap` to update the Homebrew formula automatically.
