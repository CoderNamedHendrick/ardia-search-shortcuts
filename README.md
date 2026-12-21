# ⚙️ Ardia Search Shortcuts Manager

Manage address-bar shortcuts in an Ardia tab. Give a site a shorthand like `pub`, type it in the address bar, press Space or Tab, and enter a query.

## Install

Use Ardia 0.2.52 or later in Applications on macOS. The installer and optional Arc import use `/usr/bin/python3` (3.9 or later). If it’s missing, install Apple’s Command Line Tools with `xcode-select --install`.

Run this command in Terminal.

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.2.0/install.sh | sh
```

1. Open **Ardia → Settings → Plugins** and turn on **Search Shortcuts**. Restart Ardia if the entry hasn’t appeared.
2. Open **Manage Search Shortcuts** in the command bar or paste `ardia://plugin/ardia-search/manage` into the address bar.
3. Expand **Manage native shortcuts** to add a search. Use `%s` where the query belongs, for example `https://pub.dev/packages?q=%s`.

The Manifest 3 plugin runs inside Ardia. It requires no separate app, browser extension, background companion or Ardia CLI. **Scan history** runs only when selected. **Import from Arc** imports compatible site searches from Arc’s Default profile and skips existing shorthands. [Privacy and permissions](PRIVACY.md)

## Update

Quit the old standalone manager if it’s running, close any open manager tabs and rerun the install command. The installer checks the ZIP checksum, backs up a previous Manifest 2 plugin, removes the earlier standalone app and retires the old launch agent. Your native searches stay in Ardia. The plugin reads earlier ownership records on first use. Enable the updated plugin in Settings if prompted, then reopen the manager.

## Uninstall

Turn off Search Shortcuts in Ardia, then run this command.

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.2.0/install.sh | sh -s -- --uninstall
```

Restart Ardia to finish unloading the plugin. The command moves the plugin folder out of Ardia’s plugin directory and retains your shortcuts and local data.

## Interface

The v0.1.1 examples below use sample data. Version 0.2.0 follows this layout with native Ardia controls, so icons, fields and spacing vary with the browser theme.

![Manager with saved shortcuts, shared search field and inactive sites](docs/screenshots/search-shortcuts.png)

Choose **Activate** to review the site name, shorthand and query URL before adding a site.

![Activation dialog for GitHub with an editable shorthand and query URL](docs/screenshots/activate-shortcut.png)

## Development

Ardia loads the TypeScript and TSX sources directly from `ardia-search/`. Run `python3 tools/build_release.py` with Node.js and the Ardia CLI installed to test and package the plugin. See [release checks](RELEASE_CHECKS.md) and [changes](CHANGELOG.md).
