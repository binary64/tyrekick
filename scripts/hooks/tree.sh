# Sourced by the pre-run and post-run hooks. Lists everything in the app's home, and its
# user's files in /tmp, as NUL-terminated "type<TAB>size<TAB>mtime<TAB>path" (names may
# contain anything). The sandbox's own folders are left out. Read by checks/leftovers.py.
# shellcheck shell=bash
list_tree() {
  {
    sudo find "/home/$SANDBOX_USER" -xdev -mindepth 1 -printf '%y\t%s\t%T@\t%p\0'
    sudo find /tmp -xdev -mindepth 1 \( -path "$(dirname "$APP")" -o -path /tmp/kicker-run -o -name 'dbus-*' \) -prune \
      -o -user "$SANDBOX_USER" -printf '%y\t%s\t%T@\t%p\0'
  } 2>/dev/null || true
}
