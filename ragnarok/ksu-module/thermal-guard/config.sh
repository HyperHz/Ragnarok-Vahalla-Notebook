# Ragnarok Vahalla Thermal Guard - runtime configuration
#
# TEMP_THRESHOLD : millidegrees Celsius. 115000 = 115.0 C
#                  Any thermal zone at or above this value triggers a reboot.
# POLL_INTERVAL  : seconds between checks.
# GUARD_ENABLED  : 1 = active, 0 = module installed but idle.
# LOG_TO_KMSG    : 1 = also write a line to the kernel log before rebooting.

TEMP_THRESHOLD=115000
POLL_INTERVAL=2
GUARD_ENABLED=1
LOG_TO_KMSG=1
