from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/cannjudge-opt"


class ReleaseTests(unittest.TestCase):
    def test_local_reference(self):
        import runpy
        ref = runpy.run_path(str(ROOT / "examples/source/reference.py"))["row_transform"]
        self.assertEqual(ref([[2], [0, 2, 4], [3, 3]]), [[0], [-2, 0, 2], [0, 0]])

    def test_metadata(self):
        entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(entry.startswith("---\nname: cannjudge-opt\ndescription: Use when "))
        self.assertIn("\n---\n", entry[4:])
        ui = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn("$cannjudge-opt", ui)
        self.assertEqual((ROOT / "LICENSE").read_bytes(), (SKILL / "LICENSE").read_bytes())

    def test_document_links(self):
        for base in [ROOT / "README.md", SKILL, ROOT / "examples", ROOT / "adapters", ROOT / "tests"]:
            pages = [base] if base.is_file() else base.rglob("*.md")
            for page in pages:
                text = page.read_text(encoding="utf-8")
                for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", text):
                    if target.startswith("https://"):
                        continue
                    path = (page.parent / target.split("#", 1)[0]).resolve()
                    with self.subTest(page=page, target=target):
                        self.assertTrue(path.exists())
                        self.assertTrue(path.is_relative_to(SKILL if page.is_relative_to(SKILL) else ROOT))

    def test_standalone_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            copy = base / "test skill"
            shutil.copytree(SKILL, copy)
            result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(copy / "scripts/opt.py"),
                                     "start", "demo", str(ROOT / "examples/source"), "record.md"],
                                    cwd=base, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((base / "record.md").is_file())

    def test_adapter_demo(self):
        r = subprocess.run([sys.executable, "-B", "adapters/gate.py", "examples/gate.json"],
                           cwd=ROOT, capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "eligible_for_review")
