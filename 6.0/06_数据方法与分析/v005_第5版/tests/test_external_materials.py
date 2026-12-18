"""Offline coverage of the external HTTPS snapshot intake."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from qual_materials import external_materials_batch


class ExternalMaterialsTest(unittest.TestCase):
    def test_accepts_snapshot_and_rejects_tampering_or_missing_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            snapshot = folder / "source.txt"
            snapshot.write_bytes(b"Synthetic source paragraph.")
            url = "https://example.org/research"
            row = {"file": snapshot.name, "url": url,
                   "sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest()}
            manifest = folder / "batch.json"
            packet = {"materials": [], "search_notes": [], "gaps": [], "snapshots": [row]}
            manifest.write_text(json.dumps(packet), encoding="utf-8")
            loaded, trace = external_materials_batch(manifest)
            self.assertEqual(loaded, packet)
            self.assertEqual(trace[0]["results"], [{"url": url, "snippet": "Synthetic source paragraph."}])

            snapshot.write_bytes(b"Changed.")
            with self.assertRaisesRegex(ValueError, "changed qualitative web snapshot"):
                external_materials_batch(manifest)

            del packet["snapshots"]
            manifest.write_text(json.dumps(packet), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "batch shape"):
                external_materials_batch(manifest)
