# Local data and permissions

Search Shortcuts runs in Ardia. It has no telemetry, network permission, bundled extension or persistent background helper. The installer downloads the release from GitHub. Using a shortcut sends your query to the site you chose.

- Browser access reads native search definitions and manages shortcuts you add with this plugin. Other engines are read-only here. Tab and interface permissions register the manager page and command.
- **Scan history** reads up to 20,000 entries locally. The plugin keeps inferred site names, search URL templates, cached icons and scan metadata in Ardia’s local plugin storage. It removes query terms before saving suggestions. Review each URL before activation. A saved suggestion may persist after clearing browser history. Scan again to replace the snapshot.
- File access supports migration from `~/Library/Application Support/ArdiaSearchCompanion/`. Existing ownership records and earlier snapshots can contain personal sites and URL templates. Native searches and plugin data stay on your machine when the installer moves the plugin to a backup folder.
- **Import from Arc** runs the included reader with `/usr/bin/python3` on demand. It reads a temporary private copy of Arc’s Default profile Web Data database and its write-ahead log. The copy can contain other database tables. The reader deletes the copy after use and returns compatible site search definitions. Import saves those definitions in Ardia. No export is sent to a server.

Ardia’s Manifest 3 plugins run as trusted code when enabled. Review the source before enabling. The installer leaves the plugin switch under your control.
