# H500 recording fixes

This branch is based on Tapo H500 Local Recordings 0.129.0.

## Swedish translation

Select **Svenska** in your Home Assistant profile to view the integration's
setup and settings in Swedish. The translation also covers entity names,
detection types, automation triggers, repair notices and error messages.

The [Swedish language file](../custom_components/tapo_h500/translations/sv.json)
covers all 211 entries in the English translation for this version.
The translation tests check that both files use the same keys and preserve
placeholders such as `{camera}` and `{hours}`.

## Dual-lens recordings

Turn off **Convert downloads to MP4** to keep both video tracks in the
original MPEG-TS file. On each new download, FFmpeg extracts a JPEG for
each available lens. For example, `193638.ts` can have two previews,
`193638.jpg` and `193638.lens2.jpg`. Download older TS clips again while
they are still on the hub to generate the second preview.

Both `tapo_h500.download_recording` and `tapo_h500.list_recordings` expose
an optional `second_lens` object for saved clips. For TS, its `url` points
to the same file, `thumbnail` points to the second JPEG, and `video_index`
is `1`. The index is zero-based and counts only video tracks. A player
must support track selection to display the second lens. Listing checks
local files and does not request new previews from the hub.

With MP4 conversion enabled, a successful second-track conversion creates
a separate `.lens2.mp4` file. Its URL and thumbnail are available under
`second_lens`, and the media browser lists it as **lens 2**.

## Compatibility with Tapo Control

The integration pins PyTapo to 3.4.43 so it can share the same dependency
version as Tapo Control versions that require that release. The H500
handshake uses its own AES helper for hub-specific responses. Other PyTapo
sessions in the same Home Assistant process continue to use the stock
helper.

## Video-only MP4 fallback

Normal MP4 conversion runs first. If it fails, FFmpeg encodes each
available video track as a separate H.264 MP4 at 15 fps, without audio.
Each fallback file must pass a decoding check before it is saved. When
both tracks are recovered, the second is available as `.lens2.mp4`.
The download action includes `video_only: true` when this fallback is used.

## Optional FFmpeg verification after automatic downloads

Open **Tapo H500 Local Recordings → Configure → Settings** and find
**Verify automatic downloads with FFmpeg**. The check is on by default.
Turn it off to retain fully transferred files even when FFmpeg would
reject them during the post-download decoding check. This can help with
TS recordings whose video plays but whose audio cannot be decoded. A
download still needs to finish successfully, and video-only MP4 fallback
files still need to pass their own decoding check.

## Optional shared-folder warning

**Warn when cameras share a download folder** is on by default, per hub.
Turning it off clears the existing repair notice as soon as the setting
is saved and skips the check on later polls. Cameras with matching folder
names still share storage, so recordings can show up under either camera.
