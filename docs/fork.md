# Fork development

The existing integration domain and entity identifiers are retained. Run only one copy
of `tapo_h500`. Local operation is the default. The optional paired bridge handles
media transfers when explicitly enabled. An unpaired installation can stay on TCP.
The P2P experiment is separate and is excluded from this integration.

[Earlier development and upstream history](history/pre-fork-release.md)

## Changes in 0.131.0

- In direct mode, replaying the same camera, channel selection and time range
  can reuse a finished, nonempty stream for 90 seconds. The RAM budget is
  64 MiB of payload per hub. Saving a recording and probing hub health always
  request fresh data. Cache hits do not count as new hub sessions.
- Only a preview may use bytes received before a missing end notification
  or a stream timeout. FFmpeg still has to decode the image. An incomplete
  session counts as failed and never populates the video cache.
- Consecutive transfer failures pause automatic work for 30, 120 and 600
  seconds. A first background preview failure isolates that clip for five
  minutes and lets other clips proceed. Existing thumbnail retry and retention
  limits still apply. Manual requests and health checks can bypass the pause.
- On the Media sessions sensor, inspect the direct client’s last_success,
  last_error (UTC), pytapo_version, cached_clips, cached_bytes, cache_hits,
  partial_previews, deferred, blocked_clips and cooldown_seconds. These
  attributes refresh on coordinator updates. Bridge statistics are separate.
- Enable debug logging for the integration to see operation labels, queue
  time, bytes and completion status. Home Assistant supplies the timestamps.

## Changes in 0.130.0

- Play indexed recordings on demand and recover missing previews for either lens.
- Generate temporary MP4 exports and clean up expired exports.
- Review storage by camera, including standalone previews and shared folders.
- See the optional bridge status and select it through the hub switch.

## Updates

Use `develop` for integration work and `main` for reviewed releases. Check upstream
changes against the original project before merging. Keep the same domain during
upgrades. Use [GitHub releases](https://github.com/adnansarajlic/tapo-h500-local-recordings/releases)
for Marketplace updates. The ZIP produced by the verification workflow is for testing.

On Home Assistant 2026.11 and later, open **Settings → Marketplace** and check
that **Tapo H500 Local Recordings – Obsidian** lists this fork as its source.
For a new installation, follow the [installation guide](../README.md#install).

GitHub Actions checks PyPI weekly on
Tuesdays at 06:27 UTC. Enable Actions and allow GitHub Actions to create pull
requests in the repository settings. The check runs against develop. It ignores
older, prerelease and withdrawn builds. A new pin runs the test suite and a
separate import check with real PyTapo before a pull request is proposed.
Review compatibility with other integrations sharing the dependency and test
playback and previews on hardware before merging. The bridge has its own pin.

The verify workflow produces a ZIP from tracked integration files and the license.
To release, review the changelog and tests, merge to main and use an annotated
version tag matching the manifest. The release workflow publishes GitHub releases
on version tags. No workflow updates a running Home Assistant installation.
