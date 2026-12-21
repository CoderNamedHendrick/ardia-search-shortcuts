# ⚙️ Ardia Search Shortcuts Manager

Inspired by Arc’s Site Search settings, this plugin brings keyword shortcuts to Ardia. Give a site a shorthand like `pub`, then type `pub`, press Space, and enter a query in the address bar.

**Features.** Add, edit, filter and remove shortcuts, discover search sites from local history, and review each suggested URL before activating it. Choose **Import from Arc** to add compatible shortcuts from Arc’s Default profile directly to Ardia. Existing shorthands are skipped. [Privacy details](PRIVACY.md)

## Install

1. Open Ardia 0.2.50 or later from Applications on macOS. Enable the **Command Line** plugin and CLI control.
2. Run `/usr/bin/python3 --version` in Terminal. You need Python 3.9 or later. If Xcode asks you to review its license, run `sudo xcodebuild -license` and follow the prompts before continuing.
3. Run this command in Terminal, then select **Turn On** in Ardia.

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.1.1/install.sh | sh
```

The installer verifies the release ZIP, sets up the companion and scans local history for search shortcuts. To defer the scan, replace `| sh` with `| sh -s -- --skip-scan`. To check requirements without installing, use `| sh -s -- --check`.

Open **Manage Search Shortcuts** from Ardia’s command bar or enter `ardia://ardia-search`. To update, run the install command from the latest README and restart Search Shortcuts in Ardia’s plugin settings. [Release notes](CHANGELOG.md)

## Uninstall

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.1.1/install.sh | sh -s -- --uninstall
```

Complete any removal prompt in Ardia. This removes the companion launcher and asks Ardia to remove the plugin. Your native shortcuts and saved companion state are preserved.

## Screenshots

The manager shows saved shortcuts and sites you can activate. These examples use sample data.

![Shortcut manager showing pub.dev and three suggested site searches](docs/screenshots/search-shortcuts.png)

Choose **Activate** to review the shorthand and query URL before adding a site.

![Activation dialog for GitHub with an editable shorthand and query URL](docs/screenshots/activate-shortcut.png)

## Build the plugin entry point

The TypeScript source is in `src/main.ts`. The release includes the compiled JavaScript. Only contributors rebuilding the entry point need Node.js, esbuild, and the Ardia SDK source. From the repository root, point `ARDIA_SDK` at `packages/plugin-sdk` in an Ardia v0.2.50 checkout and run:

```sh
npx --yes esbuild@0.27.3 src/main.ts --bundle --target=safari16 --format=iife \
  --minify-whitespace --alias:@ardia/plugin-sdk="$ARDIA_SDK/src/index.ts" \
  --banner:js='/* Includes @ardia/plugin-sdk. Copyright 2026 Mantra Patel. See SDK-LICENSE.txt. */' \
  --outfile=ardia-search/main.js
```
