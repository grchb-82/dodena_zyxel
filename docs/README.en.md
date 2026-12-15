# DODENA Zyxel

Read-only local SSH monitoring for Zyxel NWA50AX access points in Nebula Base mode. Requires Home Assistant 2026.11 or later. Add the public repository as a custom integration repository in Marketplace, install, restart, then add each AP via Devices & services. Verify SSH host fingerprints. The central entry is created automatically. Dashboard files are copied on startup; register the two JavaScript module URLs listed in the main README manually. Back up before upgrading. No IPv6 or active network management. Client traffic assumes TX/RX counters represent bytes. Live Marketplace validation is pending.

Repository: https://github.com/grchb-82/dodena_zyxel
License: MIT.

## New client discovery

Seven central sensors report the latest newly observed MAC address, its name, first detection timestamp, initial IPv4 and access point, and rolling 24-hour and 7-day counts. Tracking starts with v0.2.6; existing inventory and registered trackers are excluded, as is the initial baseline. Reconnects and roaming are not new discoveries. Randomized MAC addresses can appear as new clients.

## SSH connection health

SSH sessions are renewed at the next command batch after 25 minutes. A transient transport failure triggers at most one full replay of a known read-only command batch on a newly verified SSH session. Persistent polling failures use bounded backoff. Authentication and host-key failures are not retried immediately. A rejected CLI command with a valid prompt does not require reconnecting.

Five diagnostic sensors per AP report SSH status, transport failures, successful recoveries, last successful AP poll and last SSH error type. A central sensor sums transport failures of loaded APs. Counters are scoped to the current AP load and reset on reload; scheduled renewal is not counted as a failure. Transport connection failures and timeouts are included. Status is sampled at polling time. Traffic intervals crossing SSH session boundaries are discarded to avoid misleading readings, so some traffic may not be counted.
