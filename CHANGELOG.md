# Release notes

## 0.2.0 — 21 December 2026

- Open the manager in Ardia 0.2.52 with Manifest 3 and the built-in browser API.
- Restore the v0.1.1 layout, shared filtering, collapsible lists and activation dialog with native controls.
- Retire the standalone app and launch agent. Preserve native shortcuts and migrate ownership data.
- Run history discovery on demand. Only the installer and optional Arc reader need Python.

## 0.1.3 — 21 December 2026

- Fix release checkout for SHA-256 repositories after the v0.1.2 build failed.
- Install a local Mac manager when Ardia lacks plugin control, including Ardia 0.2.52.
- Verify the manager can display the current shortcut list before replacing an installed app.
- Keep the native plugin on supported builds and show CLI errors when Ardia is unreachable.

## 0.1.1 — 7 December 2026

- Import compatible Arc shortcuts directly into Ardia, skipping existing shorthands.
- Register fresh installations with Ardia’s native plugin installer. Updates preserve existing snapshots, shortcuts and ownership records.
- Verify the packaged plugin by installing it into an empty Ardia data directory and checking the installed files with the Ardia CLI.
- Protect discovery files and companion state with owner-only permissions, including during upgrades. Replace installer and companion files atomically.
- Reject malformed shortcut IDs, bound operation receipts and preserve ownership checks when recovering interrupted adds.
- Exclude nonstandard ports from history discovery.

## 0.1.0 — 7 December 2026

First release of Ardia Search Shortcuts Manager for macOS.

- Add, use, edit and remove native address-bar search shortcuts.
- Discover reusable query URLs from local history and activate them with a chosen shorthand.
- Show saved shortcuts first, retaining cached website icons.
- Show only inactive candidates; fold additional sites after the first five.
- Search shortcuts and domains from a shared browser-style title bar.
- Start the outside-sandbox companion when the manager opens; stop it after about 12 idle seconds.
- Apply the gear icon automatically to manager tabs.
- Scan history from the page without keeping a terminal open.
- Provide guided install/update and uninstall commands, dependency checks and a clean distributable archive.

Compatibility: macOS, standard `/Applications/Ardia.app` installation, Ardia 0.2.50 or newer with Command Line installed, Python 3.9+. The live browser workflow was verified on Ardia 0.2.50; newer versions have not been tested.

Known limits: discovery uses at most 20,000 default-profile history entries per scan, infers conventional URL patterns, and cannot discover POST-only or JavaScript-only search flows. Separate legacy profile-level site searches are not enumerated by this release. Existing unmanaged and default engines remain read only.

Shorthand compatibility includes domain names and `@` prefixes used by Arc site searches.

- Added Export from Arc in the manager, saving active Default-profile search definitions to Downloads.
- Folded Your shortcuts after five entries while keeping search across all entries.
