"""Local H500 media only. Never accept paths or contact the recorder."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path

from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)
LIMIT = "storage_limit_gb"
GB = 1_000_000_000
FILE = re.compile(r"(\d{6}b?(?:_ch\d+(?:-\d+)*)?)(?:\.lens2)?\.(?:mp4|ts|jpg|origin|json)")
VIDEO = {".mp4", ".ts"}


@dataclass
class Group:
    folder: str
    start: int
    files: dict
    source: str
    protected: bool

    def bytes_for(self, suffixes):
        return sum(size for path, (size, _) in self.files.items() if path.suffix in suffixes)

    @property
    def video(self):
        return any(p.suffix in VIDEO for p in self.files)

    @property
    def size(self):
        return self.bytes_for(VIDEO | {".jpg"})


def _regular(path):
    if path.is_symlink() or not path.is_file():
        return None
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def _scan(root, cameras, start_from_path):
    if root.is_symlink():
        raise HomeAssistantError("Invalid media directory")
    if not root.is_dir():
        return []
    groups = []
    for folder in sorted(root.iterdir()):
        if folder.is_symlink() or not folder.is_dir():
            continue
        for day in sorted(folder.iterdir()):
            if (not re.fullmatch(r"\d{4}-\d\d-\d\d", day.name)
                    or day.is_symlink() or not day.is_dir()):
                continue
            buckets = {}
            unsafe = set()
            for path in sorted(day.iterdir()):
                match = FILE.fullmatch(path.name)
                if not match:
                    continue
                key = match[1]
                identity = _regular(path)
                if identity is None:
                    unsafe.add(key)
                else:
                    buckets.setdefault(key, {})[path] = identity
            for key, files in buckets.items():
                if not any(p.suffix in VIDEO | {".jpg"} for p in files):
                    continue
                start = start_from_path(day / (key + ".mp4"))
                marker = day / (key + ".origin")
                origin = "legacy"
                if marker in files:
                    origin = "manual"
                    if files[marker][0] == 4 and marker.read_bytes() == b"auto":
                        origin = "auto"
                locked = (key in unsafe or not start or folder.name not in cameras
                          or start in cameras.get(folder.name, set()) or "_ch" in key)
                groups.append(Group(folder.name, start or 0, files, origin, locked))
    return sorted(groups, key=lambda g: (g.start, g.folder))


def summary(groups):
    return dict(bytes=sum(g.size for g in groups),
                video_bytes=sum(g.bytes_for(VIDEO) for g in groups),
                images=sum(p.suffix == ".jpg" for g in groups for p in g.files),
                videos=sum(p.suffix in VIDEO for g in groups for p in g.files),
                clips=sum(g.video for g in groups))


def select(groups, options, now, cap=0):
    excess = sum(g.size for g in groups) - cap
    selected = []
    for g in groups:
        if cap and excess <= 0:
            break
        if g.protected or g.source == "manual" or not g.size:
            continue
        if g.video and g.source != "auto" and (cap or not options.get("legacy")):
            continue
        # Avoid fresh files even when a delayed download has an old start time.
        if max(mtime for _, mtime in g.files.values()) / 1e9 > now - 300:
            continue
        if cap:
            if not g.video:
                continue
        elif (options.get("folder") not in (None, "", g.folder)
              or g.start >= now - options["days"] * 86400
              or not options.get("videos" if g.video else "previews")):
            continue
        selected.append(g)
        excess -= g.size
    return selected


def fingerprint(groups):
    digest = hashlib.sha256()
    for g in groups:
        for path, identity in g.files.items():
            digest.update(repr((str(path), identity)).encode())
    return digest.hexdigest()


def _remove(groups, root):
    removed = failures = 0
    for g in groups:
        try:
            if any(not p.resolve().is_relative_to(root) or _regular(p) != identity
                   for p, identity in g.files.items()):
                failures += 1
                continue
            for p in sorted(g.files, key=lambda p: p.suffix not in VIDEO):
                p.unlink()
                if p.suffix in VIDEO | {".jpg"}:
                    removed += g.files[p][0]
        except OSError:
            failures += 1
    return {"removed_bytes": removed, "failed": failures}


def _process(root, cameras, names, options, limit, start_from_path):
    groups = _scan(root, cameras, start_from_path)
    mode = options["mode"]
    result = {}
    if mode in ("preview", "clean", "automatic"):
        cap = limit * GB if mode == "automatic" else 0
        if mode == "automatic" and not cap:
            return {}
        chosen = select(groups, options, time.time(), cap)
        token = fingerprint(chosen)
        if mode == "preview":
            result["preview"] = {**summary(chosen), "token": token}
        else:
            if mode == "clean" and (not chosen or token != options.get("token")):
                raise HomeAssistantError("Urvalet har ändrats. Granska igen.")
            result.update(_remove(chosen, root))
            if chosen:
                _LOGGER.info("H500 local cleanup (%s): %s", mode, result)
                groups = _scan(root, cameras, start_from_path)
    rows = []
    for folder in sorted({g.folder for g in groups}):
        rows.append(dict(folder=folder, name=names.get(folder, folder),
                         **summary([g for g in groups if g.folder == folder])))
    return dict(**summary(groups), folders=sorted(rows, key=lambda r: -r["bytes"]),
                limit=limit, **result)


async def run(hass, options):
    from .clips import camera_slug
    from .const import DOMAIN
    from .media import media_root, MEDIA_DIR, _start_from_path

    # All hubs share the same namespace on disk. Never guess ownership.
    lock = hass.data.setdefault("tapo_h500_storage_lock", asyncio.Lock())
    async with lock:
        entries = hass.config_entries.async_entries(DOMAIN)
        if len(entries) != 1 or not (coord := getattr(entries[0], "runtime_data", None)):
            raise HomeAssistantError("Kräver en aktiv H500-hubb utan delad lagring.")
        entry = entries[0]
        cameras, names = {}, {}
        for index, camera in enumerate(coord.cameras):
            slug = camera_slug(camera)
            names[slug] = camera.get("alias") or slug
            protected = cameras.setdefault(slug, set())
            protected.update(coord._protected(index))
            protected.update(coord._downloading.get(index, ()))
        limit = entry.options.get(LIMIT, 0)
        if options["mode"] == "limit":
            limit = options.get("limit")
            if limit not in (0, 5, 10, 20):
                raise HomeAssistantError("Invalid storage limit")
        result = await hass.async_add_executor_job(
            _process, media_root(hass) / MEDIA_DIR, cameras, names, options, limit, _start_from_path)
        if options["mode"] == "limit":
            hass.config_entries.async_update_entry(entry, options={**entry.options, LIMIT: limit})
        return result


async def handle(hass, call):
    user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
    if not user or not user.is_admin:
        raise HomeAssistantError("Endast administratörer kan hantera kameralagring.")
    data = call.data
    if data["mode"] not in ("stats", "preview", "clean", "limit"):
        raise HomeAssistantError("Invalid mode")
    if data["mode"] in ("preview", "clean") and data.get("days") not in (1, 3, 7, 14, 30):
        raise HomeAssistantError("Invalid age")
    return await run(hass, data)


async def enforce(hass):
    try:
        result = await run(hass, {"mode": "automatic"})
        if result.get("failed"):
            _LOGGER.warning("H500 cleanup skipped %s changed or inaccessible groups", result["failed"])
    except Exception:
        _LOGGER.exception("Could not enforce H500 storage limit")
