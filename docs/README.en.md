# DODENA Zyxel

Read-only local SSH monitoring for Zyxel NWA50AX access points in Nebula Base mode. Requires Home Assistant 2026.11 or later. Add the public repository as a custom integration repository in Marketplace, install, restart, then add each AP via Devices & services. Verify SSH host fingerprints. The central entry is created automatically. Dashboard files are copied on startup; register the two JavaScript module URLs listed in the main README manually. Back up before upgrading. No IPv6 or active network management. Client traffic assumes TX/RX counters represent bytes. Live Marketplace validation is pending.

Repository: https://github.com/grchb-82/dodena_zyxel
License: MIT.

## New client discovery

Seven central sensors report the latest newly observed MAC address, its name, first detection timestamp, initial IPv4 and access point, and rolling 24-hour and 7-day counts. Tracking starts with v0.2.6; existing inventory and registered trackers are excluded, as is the initial baseline. Reconnects and roaming are not new discoveries. Randomized MAC addresses can appear as new clients.
