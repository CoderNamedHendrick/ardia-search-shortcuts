#!/bin/sh
# Bootstrap for the v0.1.1 GitHub Release.
install_release() (
    set -eu
    version=0.1.1
    package="ardia-search-shortcuts-manager-$version"
    digest=f7185e43375407d7b462a2931d17ef6b99764dfe73ccc672f6f527a5c0c3cc3d
    base="https://github.com/CoderNamedHendrick/ardia-search-shortcuts/releases/download/v$version"
    if [ "$(uname -s)" != Darwin ]; then
        echo 'Ardia Search Shortcuts requires macOS.' >&2
        exit 1
    fi
    work=$(mktemp -d "${TMPDIR:-/tmp}/ardia-search.XXXXXXXX")
    trap 'rm -rf "$work"' EXIT
    trap 'exit 1' HUP INT TERM
    curl --proto '=https' --proto-redir '=https' -fsSL "$base/$package.zip" -o "$work/release.zip"
    (cd "$work" && printf '%s  release.zip\n' "$digest" | /usr/bin/shasum -a 256 -c -)
    /usr/bin/ditto -x -k "$work/release.zip" "$work"
    /usr/bin/python3 "$work/$package/install.py" "$@"
)

install_release "$@"
