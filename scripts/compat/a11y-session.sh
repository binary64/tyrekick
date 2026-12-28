#!/bin/sh
# Runs inside the app's D-Bus session: switch accessibility on the way a screen reader does,
# leave the bus address for a11y-dump.py, then become the app.
echo "$DBUS_SESSION_BUS_ADDRESS" > "$XDG_RUNTIME_DIR/bus-address"
for property in IsEnabled ScreenReaderEnabled; do
  gdbus call --session --timeout 10 --dest org.a11y.Bus --object-path /org/a11y/bus \
    --method org.freedesktop.DBus.Properties.Set org.a11y.Status "$property" '<true>' >/dev/null
done
exec "$@"
