import subprocess
import sys
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/cannjudge-opt/scripts"


class Artifacts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def cli(self, script, *args):
        return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS / script), *args],
                              capture_output=True, encoding="utf-8")

    def test_cce(self):
        a, b = self.root / "a.cce", self.root / "b.cce"
        source = """pipe_barrier PIPE_ALL();
pipe_barrier PIPE_V();
copy_gm_to_ubuf_align_b32(dst, src, (uint8_t)0, (uint16_t)4, (uint32_t)128);
vgather(a, b, c);
vadds(x, x, y);
set_flag(MTE2_V, 0);
"""
        a.write_text(source, encoding="utf-8")
        b.write_text(source.replace("128", "64"), encoding="utf-8")
        out = self.cli("cce_analyze.py", a)
        self.assertEqual(out.returncode, 0, out.stderr)
        for key in ("PIPE_ALL", "PIPE_V", "dma_read", "vec_gather", "vec_add", "event"):
            self.assertIn(key, out.stdout)
        self.assertEqual(self.cli("cce_analyze.py", a, a).returncode, 0)
        self.assertEqual(self.cli("cce_analyze.py", a, b).returncode, 1)
        b.write_text(source + "pipe_barrier PIPE_ALL();\ncopy_ubuf_to_gm(x, y);", encoding="utf-8")
        diff = self.cli("cce_analyze.py", a, b)
        self.assertEqual(diff.returncode, 1)
        self.assertIn("dma_write", diff.stdout)
        self.assertIn("PIPE_ALL", diff.stdout)
        self.assertEqual(self.cli("cce_analyze.py", self.root).returncode, 0)

    def test_binary(self):
        a, b = self.root / "a.bin", self.root / "b.bin"
        a.write_bytes(b"\x00abc")
        self.assertEqual(self.cli("codegen_diff.py", a, a).returncode, 0)
        self.assertEqual(self.cli("codegen_diff.py", a, b).returncode, 2)
        b.write_bytes(b"\x00abd")
        self.assertEqual(self.cli("codegen_diff.py", a, b).returncode, 1)
        obj = self.root / "bad.o"
        obj.write_bytes(b"bad")
        self.assertEqual(self.cli("codegen_diff.py", a, obj).returncode, 2)
        self.assertEqual(self.cli("codegen_diff.py", obj, obj, "--objcopy", str(self.root / "none")).returncode, 2)
        self.assertEqual(obj.read_bytes(), b"bad")
