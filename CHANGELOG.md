# Changelog

Generated from the tag annotations by `tools/publish-releases.py --changelog`. Every entry is the note written when that version was tagged.

## v0.131.0 &mdash; 2027-01-01

Tapo H500 Local Recordings – Obsidian v0.131.0

First public release of the Obsidian fork. This project follows its own release schedule.

- Play recordings directly from the hub, with optional dual-lens previews and a 90-second replay cache.
- Generate missing thumbnails in the background and pause automatic transfers after repeated errors.
- Manage local storage per camera, export temporary MP4 files and clean up expired exports.
- Inspect transfer counters and the installed PyTapo version in Home Assistant.

**Installation**
In Home Assistant 2026.11 or later, open Settings → Marketplace → Add from link and enter `adnansarajlic/tapo-h500-local-recordings`. Select Integration if prompted.

**Existing installations**
This fork shares the `tapo_h500` domain with the original project. Back up your configuration and use only one source for updates. The optional bridge is not required. This release uses PyTapo 3.4.46.

See the [fork documentation](https://github.com/adnansarajlic/tapo-h500-local-recordings/blob/main/docs/fork.md) for details.
