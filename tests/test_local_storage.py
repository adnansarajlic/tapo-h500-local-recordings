"""Only touch files inside a temporary media directory."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent))
import test_coordinator  # noqa: E402,F401
import ha_stubs  # noqa: E402
from homeassistant.exceptions import HomeAssistantError

storage = ha_stubs.real_module("storage")
media = ha_stubs.real_module("media")


class Storage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.camera = {"front": set(), "garage": set()}

    def write(self, name, content=b"test", folder="front"):
        p = self.root / folder / "2024-01-02" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        os.utime(p, (1000, 1000))
        return p

    def request(self, mode="preview", **kw):
        return storage._process(self.root, self.camera, {}, dict(
            {"mode": mode, "days": 7, "videos": True}, **kw), 5, media._start_from_path)

    def test_both_formats_lenses_and_metadata(self):
        for suffix in ["mp4", "lens2.mp4", "ts", "jpg", "lens2.jpg", "json"]:
            self.write("120000." + suffix)
        self.write("120000.origin", b"auto")
        self.write("130000.jpg")
        self.write("120000.ts", folder="garage")
        data = self.request(folder="front")
        self.assertEqual((data["bytes"], data["clips"], data["videos"], data["images"]), (28, 2, 4, 3))
        self.assertEqual(data["preview"]["bytes"], 20)
        result = self.request("clean", folder="front", token=data["preview"]["token"])
        self.assertEqual(result["removed_bytes"], 20)
        self.assertEqual(result["bytes"], 8)
        self.assertFalse(list((self.root / "front").rglob("120000.*")))

    def test_no_manual_protected_recent_or_unknown(self):
        self.write("100000.ts")
        self.write("100000.origin", b"manual")
        self.write("110000.mp4", folder="unlinked")
        p = self.write("120000.mp4")
        self.camera["front"].add(media._start_from_path(p))
        self.write("130000.ts")
        self.write("140000.ts").touch()
        self.assertEqual(self.request()["preview"]["clips"], 0)
        self.assertEqual(self.request(legacy=True)["preview"]["clips"], 1)
        self.assertEqual(self.request(legacy=True, folder="..")["preview"]["clips"], 0)

    def test_changed_selection_rejected(self):
        path = self.write("110000.jpg")
        token = self.request(previews=True)["preview"]["token"]
        self.write("110000.jpg", b"changed")
        with self.assertRaises(HomeAssistantError):
            self.request("clean", previews=True, token=token)
        self.assertTrue(path.exists())

    def test_limit_oldest_first_excluding_manual_and_legacy(self):
        for key in ["010000", "020000", "030000", "040000"]:
            self.write(key + ".ts")
        self.write("010000.origin", b"manual")
        self.write("030000.origin", b"auto")
        self.write("040000.origin", b"auto")
        with patch.object(storage, "GB", 3):
            result = self.request("automatic")
        self.assertEqual(result["bytes"], 12)
        self.assertFalse(list(self.root.rglob("030000.ts")))
        self.assertTrue(list(self.root.rglob("040000.ts")))

    def test_repair_does_not_make_manual_or_legacy_eligible(self):
        p = self.write("100000.ts")
        media._record_origin(p, True)
        self.assertFalse(p.with_suffix(".origin").exists())
        media._record_origin(p, False)
        media._record_origin(p, True)
        self.assertEqual(p.with_suffix(".origin").read_bytes(), b"manual")
        self.assertEqual(media._prunable(p.parent.parent), [])

    def test_service_limit_persists_without_cleaning_or_losing_options(self):
        async def exercise():
            async def user(_):
                return SimpleNamespace(is_admin=True)

            def save(entry, options):
                entry.options = options

            entry = SimpleNamespace(options={"other": True}, runtime_data=SimpleNamespace(
                cameras=[{"alias": "front"}], _downloading={}, _protected=lambda i: set()))
            hass = SimpleNamespace(data={}, auth=SimpleNamespace(async_get_user=user),
                config=SimpleNamespace(media_dirs={"local": str(self.root.parent)}),
                async_add_executor_job=asyncio.to_thread,
                config_entries=SimpleNamespace(async_entries=lambda _: [entry], async_update_entry=save))
            call = SimpleNamespace(context=SimpleNamespace(user_id="owner"),
                                   data={"mode": "limit", "limit": 5})
            self.write("090000.ts")
            with patch.object(sys.modules["tapo_h500.media"], "MEDIA_DIR", self.root.name), \
                    patch.object(sys.modules["tapo_h500.media"], "media_root", media.media_root):
                result = await storage.handle(hass, call)
                self.assertEqual(result["bytes"], 4)
                self.assertEqual(entry.options, {"other": True, storage.LIMIT: 5})
                call.data = {"mode": "stats"}
                self.assertEqual((await storage.handle(hass, call))["limit"], 5)
                call.data = {"mode": "limit", "limit": 0}
                self.assertEqual((await storage.handle(hass, call))["limit"], 0)
        asyncio.run(exercise())

    def test_no_anonymous_or_automatic_service_mode(self):
        call = SimpleNamespace(context=SimpleNamespace(user_id=None), data={"mode": "clean"})
        with self.assertRaises(HomeAssistantError):
            asyncio.run(storage.handle(None, call))
        async def user(_):
            return SimpleNamespace(is_admin=True)
        call.context.user_id = "test"
        call.data["mode"] = "automatic"
        with self.assertRaises(HomeAssistantError):
            asyncio.run(storage.handle(SimpleNamespace(auth=SimpleNamespace(async_get_user=user)), call))
