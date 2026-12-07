#!/bin/zsh
install_dir=${0:A:h}
cd -- "$install_dir" || exit 1
/usr/bin/env python3 install.py --uninstall
install_status=$?
echo
read -r 'reply?Press Return to close this window… '
exit "$install_status"
