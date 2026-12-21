# Release verification

Automated checks are run with:

```sh
python3 -m unittest discover -s tests -v
node --check ardia-search/page/app.js
zsh -n Install.command Uninstall.command
ardia plugins check ./ardia-search
python3 install.py --check
python3 tools/build_release.py
```

The build uses explicit file allowlists, extracts its ZIP into a temporary folder, checks every member and file hash, compiles the packaged Python sources and checks that both `.command` launchers retain executable permissions. Generated history snapshots, favicon caches, ownership state, logs, working notes and machine-specific launch-agent files are excluded.

Native workflows previously verified on Ardia 0.2.50: add → Space chip → search → edit → search → remove; activation from an inferred query URL; automatic companion startup and idle shutdown; gear icon correction. UI previews verified shared filtering, empty states, five-row folding, inactive-only filtering and favicon retention.

Version 0.1.1 adds a native installation check from the extracted release into a new temporary Ardia data directory. It validates the installed manifest and compares each installed file to the archive. The Python suite now contains 30 tests.

Earlier release preparation passed 26 automated tests, JavaScript and launcher syntax checks, Python 3.9 syntax compatibility, native plugin validation and the read-only installer preflight. The build also runs the tests from the extracted ZIP. The new queued history-scan operation was exercised against the installed Ardia version with output isolated to a temporary directory; it found 16 reusable candidates without changing installed shortcuts.

Before a public announcement, verify the extracted release on a separate clean Mac/user account with Python 3.9+ and Ardia's Command Line plugin installed. Enable the native plugin yourself, complete setup, open the manager, scan history, activate a temporary shortcut, use it in the address bar, edit and remove it, leave the view long enough for idle shutdown, then update and uninstall. A simulated install does not establish clean-machine macOS approval or Gatekeeper behavior.

This is a script/plugin ZIP, not a signed or notarized `.app` or `.pkg`. There is no app-store submission or publication in this preparation step.

## Publish a release

1. Update the manifest version, release metadata in `tools/build_release.py`, changelog, README URLs and installer version.
2. Run `python3 tools/build_release.py` on macOS with Ardia installed. Copy the printed SHA-256 into `digest` in `install.sh`. The bootstrap is distributed outside the ZIP.
3. Commit the changes and push a tag matching the manifest, such as `v0.1.1`. The Release workflow checks the tag, rebuilds the ZIP, runs the packaged tests and verifies the installer checksum before publishing the ZIP and checksum to GitHub Releases.
4. Test the tagged curl command with `sh -s -- --check`.

The hosted runner uses `--skip-native` because it lacks the Ardia CLI. Bridge tests also require ArdiaPluginHost. Keep the native checks in the local release process.
