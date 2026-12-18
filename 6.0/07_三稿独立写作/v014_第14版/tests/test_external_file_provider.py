import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '00_项目控制/v009_第9版/tools'))
import staged_topic
from test_qualitative07 import qual


class ExternalFileProviderTest(unittest.TestCase):
    def test_accepts_bound_receipt_and_rejects_changed_response_or_missing_model(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            request = {"chapter": "synthetic"}
            response = {"text": "synthetic draft"}
            with self.assertRaisesRegex(RuntimeError, "awaiting_external_agent:draft"):
                qual.external_file_provider("draft", request, folder)
            response_path = folder / "response.json"
            response_path.write_text(json.dumps(response), encoding="utf-8")
            record = {"type": "external_agent", "status": "completed", "role": "draft",
                      "provider": "fixture", "model": "fixture-model", "invocation_id": "fixture-draft",
                      "request_file": "request.json",
                      "request_sha256": hashlib.sha256((folder / "request.json").read_bytes()).hexdigest(),
                      "response_sha256": hashlib.sha256(response_path.read_bytes()).hexdigest()}
            receipt_path = folder / "provider_receipt.json"
            receipt_path.write_text(json.dumps(record), encoding="utf-8")
            received, receipt = qual.external_file_provider("draft", request, folder)
            self.assertEqual(received, response)
            self.assertEqual(receipt["invocation_id"], "fixture-draft")
            with self.assertRaisesRegex(ValueError, "differs from the current task"):
                qual.external_file_provider("draft", {"chapter": "different"}, folder)
            response_path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "artifacts changed"):
                qual.external_file_provider("draft", request, folder)
            del record["model"]
            receipt_path.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaisesRegex(KeyError, "model"):
                qual.external_file_provider("draft", request, folder)

