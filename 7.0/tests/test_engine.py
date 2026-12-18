import json
from pathlib import Path
import tempfile
import importlib.util
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from backend import engine


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        self.control = self.project / "engine" / engine.CONTROL
        self.funnel = self.control / "runs_funnel" / "study"
        self.formal = self.control / "runs_candidate" / "study_C02_formal"
        self.writing = self.project / "writing"

    def record(self, path, **data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_commands_are_read_only_and_resume_the_existing_funnel(self):
        command = engine.commands(self.project, {})["topic"]
        self.assertEqual(command[2:5], ["topic", "funnel", "study"])
        self.assertIn("web", command)
        self.assertFalse((self.project / "engine").exists())
        self.record(self.funnel / "run_manifest.json", case_source="web")
        self.assertEqual(engine.commands(self.project, {})["topic"][2:], command[2:5])

    def test_local_material_cannot_escape_the_workspace(self):
        (self.project / "foreign.txt").touch()
        with self.assertRaises(ValueError):
            engine.commands(self.project, {"case_source": "local", "materials": ["foreign.txt"]})
        (self.project / "materials").mkdir()
        (self.project / "materials" / "input.txt").touch()
        command = engine.commands(self.project, {"case_source": "local"})["topic"]
        self.assertEqual(command[-2:], ["--material", str(self.project / "materials")])

    def test_handoff_then_frozen_writing_then_voice_and_export(self):
        self.record(self.funnel / "research_handoff.json", winner="C02")
        self.assertEqual(set(engine.commands(self.project, {})), {"handoff"})
        self.record(self.formal / "staged_topic.json", status="supplemental")
        self.assertEqual(set(engine.commands(self.project, {})), {"advance"})
        self.record(self.formal / "staged_topic.json", status="frozen")
        self.record(self.formal / "s08_topic.json", stage="S08")
        command = engine.commands(self.project, {})["write"]
        self.assertIn(str(self.formal), command)
        self.assertIn("18000", command)
        self.record(self.writing / "outline_request.json")
        self.record(self.writing / "draft_check.json", status="passed")
        self.record(self.writing / "manifest.json", voice_edit=True)
        self.assertNotIn("export", engine.commands(self.project, {}))
        self.record(self.writing / "voice_check.json", status="needs_recovery")
        self.assertEqual(engine.inspect_project(self.project)["phases"]["voice"]["status"], "needs_recovery")
        self.record(self.writing / "voice_check.json", status="passed")
        self.assertIn("export", engine.commands(self.project, {}))

    def test_real_v16_start_with_existing_offline_fixture(self):
        fixture_path = engine.TEMPLATE / engine.WRITING.parent / "tests" / "test_writing_b.py"
        spec = importlib.util.spec_from_file_location("engine_v16_fixture", fixture_path)
        fixture = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(fixture)
        engine.prepare(self.project)
        self.record(self.funnel / "research_handoff.json", winner="C02")
        self.formal.parent.mkdir(parents=True)
        fixture._make_fake_upstream(self.formal.parent).rename(self.formal)
        self.record(self.formal / "staged_topic.json", status="frozen")
        env = os.environ | {"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        result = subprocess.run(engine.commands(self.project, {})["write"], env=env,
                                capture_output=True, text=True, encoding="utf-8", timeout=25)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "outline_ready")
        self.assertTrue((self.writing / "outline_request.json").is_file())
        self.assertEqual(engine.inspect_project(self.project)["phases"]["writing"]["status"],
                         "outline_request")

    def test_prepare_publishes_isolated_copy_and_preserves_existing_state(self):
        template = self.project / "template"
        template.mkdir()
        (template / "socioweave.py").touch()
        with patch.object(engine, "TEMPLATE", template):
            target = engine.prepare(self.project)
            (target / "checkpoint").touch()
            self.assertEqual(engine.prepare(self.project), target)
        self.assertTrue((target / "checkpoint").is_file())
        self.assertFalse((template / "checkpoint").exists())


if __name__ == "__main__":
    unittest.main()
