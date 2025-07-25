#!/bin/sh
set -e

# This script is run as root. It will fix file permissions for the mounted
# volume and then execute the main container command as the non-root 'appuser'.

# 1. Fix Permissions
# The '/app/logs' directory is mounted as a volume. We need to ensure
# the 'appuser' has write permissions to it.
echo "Entrypoint: Fixing permissions for /app/logs..."
chown -R appuser:appuser /app/logs
chown -R appuser:appuser /app

# 2. Fix permissions for celery beat scheduler
echo "Entrypoint: Fixing permissions for celery beat..."
chown -R appuser:appuser /app

# 3. Execute Command
# Now, drop privileges and execute the command passed to this script (the CMD)
# as the 'appuser'. The 'exec' command replaces the shell process with
# the command's process, allowing the main application to receive signals
# like SIGTERM correctly from Docker.
echo "Entrypoint: Executing command as appuser: $@"
# This correctly passes the command AND its arguments to the new shell.
exec su appuser -s /bin/sh -c 'exec "$0" "$@"' -- "$@" 