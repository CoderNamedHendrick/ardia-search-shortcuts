# Releasing Search Shortcuts

1. Update the version in `ardia-search/plugin.json`, `install.sh`, README URLs, changelog and release metadata.
2. With Python 3.9+, Node.js 20+ and the Ardia CLI, run `python3 tools/build_release.py`. It packages an explicit file list, verifies executable modes and checksums, checks a temporary plugin installation and runs the packaged tests. Use `--skip-native` on machines without Ardia.
3. Install with `/usr/bin/python3 install.py`. In Ardia, enable Search Shortcuts and open `ardia://plugin/ardia-search/manage`. Check search, five-row folding, history discovery, activation, editing and deletion using a temporary shortcut. Confirm earlier shortcuts are intact. Use a test profile for Arc imports.
4. Copy the printed SHA-256 into `digest` in the top-level `install.sh`, which is distributed separately. Commit and push a matching version tag. The Release workflow verifies the commit, manifest version, installer and rebuilt ZIP digest before publishing.
5. Verify the public download with the README command ending in `| sh -s -- --check`.
