# Security

## Reporting

For a security concern, request a private reporting channel through the
[fork's issue tracker](https://github.com/adnansarajlic/tapo-h500-local-recordings/issues). Share only the request for contact.
Keep technical details, logs, credentials and recordings private.

## What this integration holds

**Hub credentials.** The Home Assistant username, password and TP-Link cloud
password for the hub are stored in the config entry, which lives in Home
Assistant's `.storage`. They are held because the hub requires them on every
login. Direct mode connects to the hub. When you enable the optional bridge,
the integration also sends media credentials over TLS to the paired bridge.
Protect the pairing file and backups as you would your hub credentials.

The cloud password is used only to derive the local media-encryption key. No
TP-Link account is contacted, at setup or ever.

**Recordings.** Downloaded clips, thumbnails and JSON sidecars are written
under Home Assistant's `local` media directory, with paths built from the
hub's own camera names. Those paths are checked against the media root before
anything is written, and a composed path that leaves it is refused.

## What leaves the house

Nothing. Control on `443`, media on `8800`, both to the hub's LAN address.
The integration issues no request to TP-Link, no telemetry, and no update
check — see [README](README.md#local-only-by-design). Blocking the hub and
cameras from the WAN is a supported configuration and the one this is built
for.

## Diagnostics

The diagnostics download uses an allow-list of fields. It excludes credentials,
MAC addresses, camera aliases and cloud account details. It may include UTC
timestamps for the last successful and failed direct transfers.

## Media access

Preview, playback and export views require authentication. Treat signed
media links as private and remove them before sharing logs or screenshots.

## Supported versions

The latest release. This is a single-maintainer project reverse engineered
against one firmware; there is no back-porting.
