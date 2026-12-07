# ⚙️ Ardia Search Shortcuts Manager

Inspired by Arc’s Site Search settings, this plugin brings keyword shortcuts to Ardia. Give a site a shorthand like `pub`, then type `pub`, press Space, and enter a query in the address bar.

**Features.** Add, edit, filter and remove shortcuts, discover search sites from local history, and review each suggested URL before activating it. Choose **Import from Arc** to add compatible shortcuts from Arc’s Default profile directly to Ardia. Existing shorthands are skipped. [Privacy details](PRIVACY.md)

## Install

On macOS, open Ardia 0.2.50 or later from Applications, enable its Command Line plugin and CLI control, and ensure `/usr/bin/python3` is Python 3.9 or later. Run this command in Terminal, then select **Turn On** in Ardia. The installer sets up the companion and scans local history. To defer the scan, append `-s -- --skip-scan` after `sh`.

```sh
curl -fsSL https://raw.githubusercontent.com/CoderNamedHendrick/ardia-search-shortcuts/v0.1.1/install.sh | sh
```

Open **Manage Search Shortcuts** from Ardia’s command bar or enter `ardia://ardia-search`. To update, run the new version’s curl command and restart Search Shortcuts in Ardia’s plugin settings. To uninstall, append `-s -- --uninstall` after `sh` in the command above. Your native shortcuts are preserved. [Release notes](CHANGELOG.md)
