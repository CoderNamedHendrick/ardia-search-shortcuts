# ⚙️ Ardia Search Shortcuts Manager

Inspired by Arc’s Site Search settings, this plugin brings keyword shortcuts to Ardia. Give a site a shorthand like `pub`, then type `pub`, press Space, and enter a query in the address bar.

**Features.** Add, edit, filter and remove shortcuts, discover search sites from local history, and review each suggested URL before activating it. Choose **Import from Arc** to add compatible shortcuts from Arc’s Default profile directly to Ardia. Existing shorthands are skipped. [Privacy details](PRIVACY.md)

## Install

1. Open Ardia 0.2.50 or later from Applications on macOS. Install Ardia’s **Command Line** tool and enable CLI control.
2. Run `/usr/bin/python3 --version` in Terminal. You need Python 3.9 or later. On builds without plugin support, the installer also uses Swift from Xcode or the Command Line Tools (install with `xcode-select --install`). If Xcode asks you to review its license, run `sudo xcodebuild -license` and follow the prompts before continuing.
3. Run this command in Terminal. Select **Turn On** if Ardia prompts you.

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.1.2/install.sh | sh
```

The installer verifies the release ZIP, sets up the companion and scans local history for search shortcuts. To defer the scan, replace `| sh` with `| sh -s -- --skip-scan`. To check requirements without installing, use `| sh -s -- --check`.

### Open the manager

- **Ardia 0.2.52 and other builds without plugin control** — Open **Ardia Search Shortcuts** in Spotlight or run `open "$HOME/Applications/Ardia Search Shortcuts.app"`. The installer compiles the Mac app locally and checks its connection before replacing an earlier copy. Keep Ardia running.
- **Builds with plugin control** — Open **Manage Search Shortcuts** from Ardia’s command bar or enter `ardia://ardia-search`.

To update, quit the manager and rerun the latest install command. Restart the plugin in Ardia’s settings if you use the plugin version. [Release notes](CHANGELOG.md)

## Uninstall

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.1.2/install.sh | sh -s -- --uninstall
```

For a local app install, quit the manager first. This removes the Mac app and leaves any older plugin installation untouched. For a native plugin install, complete any removal prompt in Ardia. Your native shortcuts and saved companion state are preserved.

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
