# Sourced by the pre-run and post-run hooks. Lists files that make something start by
# itself (path and sha256), so changes show even when strace can't tell who made them.
# shellcheck shell=bash
list_persistence() {
  local h="/home/$SANDBOX_USER" p paths=()
  for p in .bashrc .bash_profile .bash_login .bash_logout .bash_aliases .profile .zshrc .zshenv .zprofile .zlogin \
           .xprofile .xsessionrc .xsession .xinitrc .pam_environment .config/autostart .config/fish .config/environment.d \
           .config/plasma-workspace/env .config/systemd/user .local/share/systemd/user .local/share/applications; do
    paths+=("$h/$p")
  done
  # -type f and no -L: a symlink planted by the app is not followed
  sudo find "${paths[@]}" "/var/spool/cron/crontabs/$SANDBOX_USER" -xdev -type f -size -10M \
    -exec sha256sum {} + 2>/dev/null | LC_ALL=C sort -k2 || true
}
