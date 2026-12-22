processes='openmw|openmw_vr'
if pgrep -u "$UID" -x "$processes" >/dev/null; then
  pkill -TERM -u "$UID" -x "$processes" || test "$?" = 1
  for _ in {1..50}; do
    pgrep -u "$UID" -x "$processes" >/dev/null || break
    sleep 0.1
  done
  if pgrep -u "$UID" -x "$processes" >/dev/null; then
    pkill -KILL -u "$UID" -x "$processes" || test "$?" = 1
  fi
fi
exec 8<"$user_data"
flock -w 2 8
