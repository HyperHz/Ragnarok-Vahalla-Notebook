#!/system/bin/sh
# Ragnarok Vahalla Thermal Guard
# Runs as a KernelSU late_start service. Polls every thermal zone and reboots
# the device when the hottest zone reaches TEMP_THRESHOLD.

MODDIR=${0%/*}
[ -f "$MODDIR/config.sh" ] && . "$MODDIR/config.sh"

TEMP_THRESHOLD="${TEMP_THRESHOLD:-115000}"
POLL_INTERVAL="${POLL_INTERVAL:-2}"
GUARD_ENABLED="${GUARD_ENABLED:-1}"
LOG_TO_KMSG="${LOG_TO_KMSG:-1}"

TAG="RagnarokThermalGuard"
LOCK="/data/adb/ragnarok_thermal_guard.rebooted"

log() {
  echo "$TAG: $1"
  [ "$LOG_TO_KMSG" = "1" ] && echo "$TAG: $1" > /dev/kmsg 2>/dev/null
}

do_reboot() {
  log "thermal limit ${TEMP_THRESHOLD} mC reached (max=$1 mC) - rebooting"
  touch "$LOCK"
  sync
  # /system/bin/reboot is the clean path; sysrq 'b' is the fallback.
  if command -v reboot >/dev/null 2>&1; then
    reboot
  elif [ -w /proc/sysrq-trigger ]; then
    echo b > /proc/sysrq-trigger
  else
    # last resort: ask init to restart
    setprop sys.powerctl reboot 2>/dev/null
  fi
}

[ "$GUARD_ENABLED" = "1" ] || { log "disabled by config"; exit 0; }

# Never boot-loop: if we just rebooted because of heat, wait 60 s first.
if [ -f "$LOCK" ]; then
  rm -f "$LOCK"
  sleep 60
fi

log "guard started, threshold=${TEMP_THRESHOLD} mC, interval=${POLL_INTERVAL}s"

while :; do
  max=0
  for z in /sys/class/thermal/thermal_zone*/temp; do
    [ -r "$z" ] || continue
    t=$(cat "$z" 2>/dev/null)
    case "$t" in
      ''|*[!0-9]*) continue ;;
    esac
    [ "$t" -gt "$max" ] && max=$t
  done

  if [ "$max" -ge "$TEMP_THRESHOLD" ]; then
    do_reboot "$max"
    sleep 5
  fi

  sleep "$POLL_INTERVAL"
done
