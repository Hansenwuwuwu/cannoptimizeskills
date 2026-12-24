"""Offline checks using toy source and in-memory arrays, never invoking a kernel."""
from pathlib import Path
import runpy
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skills/cannjudge-opt/scripts"
audit = runpy.run_path(str(SCRIPTS / "kernel_argument_audit.py"))["audit"]
compare = runpy.run_path(str(SCRIPTS / "compare_outputs.py"))
np = compare["np"]
compare_array = compare["compare_array"]
compare_files = compare["compare_files"]


class ArgumentChecks(unittest.TestCase):
    def test_writes_and_original_lines(self):
        source = """__global__ __vector__ void run(ns::Plan p) {
    // } p.k = 5;
    p.tiles[0].k += 2;
    if (p.k == 0) { ++p.k; }
    p.mask |= 1;
}"""
        rows = audit(source)["findings"]
        self.assertEqual([r["line"] for r in rows], [3, 4, 5])

    def test_local_copy_and_other_objects(self):
        source = """__global__ void run(const Tiling cfg) {
    Tiling local = cfg;
    local.k = cfg.k;
    state.cfg.k = 2;
    const char *s = "cfg.k = 5; }";
    /* cfg.k++; */
}"""
        self.assertEqual(audit(source, "Tiling")["findings"], [])

    def test_unmatched_input_is_not_clean(self):
        for source in ("", "__global__ void run(Plan *p) {}",
                       "__global__ void run(Plan a) {"):
            with self.assertRaises(ValueError):
                audit(source)


@unittest.skipIf(np is None, "NumPy required only for the optional .npz checker")
class OutputChecks(unittest.TestCase):
    def test_integer_and_structure(self):
        x = np.array([2**60], dtype=np.int64)
        self.assertFalse(compare_array(x, x + 1, atol=10)["match"])
        self.assertFalse(compare_array(x, x.reshape(1, 1))["match"])
        self.assertFalse(compare_array(x, x.astype(np.float64))["match"])
        self.assertTrue(compare_array(x[:0], x[:0])["match"])

    def test_tolerance_uses_reference_and_reports_coordinate(self):
        ref = np.array([[8., 0.]])
        got = np.array([[9., .1]])
        row = compare_array(ref, got, rtol=.125)
        self.assertEqual((row["mismatches"], row["first_index"]), (1, [0, 1]))
        self.assertFalse(compare_array(np.array(0.), np.array(.1), rtol=1.)["match"])
        with self.assertRaises(ValueError):
            compare_array(ref, got, atol=float("nan"))

    def test_special_components(self):
        x = np.array([complex(float("nan"), 1), complex(float("inf"), 0)])
        self.assertFalse(compare_array(x, x)["match"])
        self.assertTrue(compare_array(x, x, equal_nan=True, equal_inf=True)["match"])
        self.assertFalse(compare_array(x, -x, equal_nan=True, equal_inf=True)["match"])
        self.assertFalse(compare_array(x, x.conj(), equal_nan=True, equal_inf=True)["match"])

    def test_named_outputs_and_object_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.npz", Path(tmp) / "b.npz"
            np.savez(a, y=[1.], count=[1])
            np.savez(b, y=[1.], z=[1.])
            result = compare_files(a, b)
            self.assertFalse(result["match"])
            self.assertEqual(result["missing"], ["count"])
            self.assertEqual(result["extra"], ["z"])
            np.savez(b, y=np.array([None], dtype=object))
            with self.assertRaises(ValueError):
                compare_files(a, b)


if __name__ == "__main__":
    unittest.main()
