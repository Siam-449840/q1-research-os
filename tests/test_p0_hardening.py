"""P0 hardening: own/restricted data without a URL (C77), folder datasets hashed (C78), figure dpi measured (C79)."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosfig = rosctl.rosfig
ETHICS = "not applicable: plant field trial with no human or animal subjects"
PROTOCOL = "# Data collection protocol\n\n" + ("Plots were harvested by the first author in Rajshahi between March and "
                                              "April 2025 using a calibrated plot combine and a fixed sampling grid. ") * 8


def png(dpi=None, width=4, height=3):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    if dpi:
        ppm = round(dpi / rosfig.INCH_PER_METRE)
        out += chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1))
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * width for _ in range(height))
    return out + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def jpeg(units, density, width=40, height=30):
    app0 = b"JFIF\x00\x01\x01" + bytes([units]) + struct.pack(">HH", density, density) + b"\x00\x00"
    sof = b"\x08" + struct.pack(">HH", height, width) + b"\x01\x01\x11\x00"
    return (b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", len(app0) + 2) + app0
            + b"\xff\xc0" + struct.pack(">H", len(sof) + 2) + sof + b"\xff\xda\x00\x02\xff\xd9")


def tiff(xres, unit, width=50, height=20):
    entries = [(256, 3, 1, struct.pack("<HH", width, 0)), (257, 3, 1, struct.pack("<HH", height, 0)),
               (282, 5, 1, struct.pack("<I", 8 + 2 + 12 * 4 + 4)), (296, 3, 1, struct.pack("<HH", unit, 0))]
    ifd = struct.pack("<H", len(entries)) + b"".join(struct.pack("<HHI", t, ty, n) + v for t, ty, n, v in entries)
    return b"II*\x00" + struct.pack("<I", 8) + ifd + b"\x00\x00\x00\x00" + struct.pack("<II", xres, 1)


class TestOwnData(ProjectCase):
    def setUp(self):
        super().setUp()
        self.src_dir = tempfile.TemporaryDirectory()
        self.src = Path(self.src_dir.name) / "field_trial_2025"
        self.src.mkdir()
        (self.src / "plots.csv").write_text("plot,yield\nP1,4.1\nP2,3.9\n", encoding="utf-8")
        (self.src / "weather.csv").write_text("day,rain\n1,0.0\n", encoding="utf-8")

    def tearDown(self):
        self.src_dir.cleanup()
        super().tearDown()

    def add(self, *extra, ethics=ETHICS, origin="owner-collected", source="Rajshahi field trial 2025, plot combine"):
        args = ["add-data", str(self.src), "--id", "D1", "--origin", origin, "--license", "owner; CC-BY-4.0 on publication",
                "--source", source, *extra]
        if ethics:
            args += ["--ethics", ethics]
        return quiet(rosctl.main, args)

    def s3(self):
        return " | ".join(rosctl.stage_data(self.proj, {}).blockers)

    def test_owner_collected_data_passes_s3_without_url_but_needs_protocol_and_ethics(self):
        code, out = self.add()
        self.assertEqual(code, 0, out)
        copied = self.proj / "data/raw/D1/field_trial_2025/plots.csv"
        self.assertTrue(copied.is_file())
        self.assertEqual(copied.stat().st_mode & 0o777, 0o444)  # raw data is read-only
        blockers = self.s3()
        self.assertNotIn("source_url", blockers)
        self.assertNotIn("sha256 mismatch", blockers)
        self.assertIn("COLLECTION_PROTOCOL.md needs >= 150 words", blockers)
        self.write("data/COLLECTION_PROTOCOL.md", PROTOCOL)
        self.assertNotIn("COLLECTION_PROTOCOL", self.s3())

    def test_add_data_refuses_missing_ethics_public_without_url_and_overwrite(self):
        code, out = self.add(ethics="")
        self.assertEqual(code, 1)
        self.assertIn("ethics must be", out)
        self.assertFalse((self.proj / "data/raw/D1").exists())
        code, out = self.add(origin="public", source="my laptop")
        self.assertEqual(code, 1)
        self.assertIn("http(s) source_url", out)
        self.assertEqual(self.add()[0], 0)
        code, out = self.add()
        self.assertEqual(code, 1)
        self.assertIn("never overwritten", out)
        self.assertIn("1", (self.proj / "ledgers/RUN_LOG.csv").read_text(encoding="utf-8").splitlines()[-1].split(",")[3])

    def test_changed_added_or_removed_file_inside_dataset_folder_fails_s3(self):
        self.assertEqual(self.add()[0], 0)
        self.write("data/COLLECTION_PROTOCOL.md", PROTOCOL)
        folder = self.proj / "data/raw/D1/field_trial_2025"
        (folder / ".DS_Store").write_bytes(b"finder metadata")  # OS clutter is not data
        self.assertNotIn("sha256 mismatch", self.s3())
        plots = folder / "plots.csv"
        plots.chmod(0o644)
        plots.write_text("plot,yield\nP1,9.9\nP2,3.9\n", encoding="utf-8")
        self.assertIn("sha256 mismatch", self.s3())
        plots.write_text("plot,yield\nP1,4.1\nP2,3.9\n", encoding="utf-8")
        self.assertNotIn("sha256 mismatch", self.s3())
        (folder / "extra.csv").write_text("x\n1\n", encoding="utf-8")
        self.assertIn("sha256 mismatch", self.s3())

    def test_v1_ledger_gains_new_columns_without_losing_rows(self):
        self.write("ledgers/DATA_PROVENANCE.csv", "dataset_id,name,source_url,version_or_access_date,license,path,sha256,size_bytes,notes\n"
                   "D0,old,https://example.org/d0,2026-01-01,CC-BY-4.0,data/raw/d0/x.csv,abc,1,\n")
        self.assertEqual(self.add()[0], 0)
        rows = rosctl.read_csv(self.proj / "ledgers/DATA_PROVENANCE.csv")
        self.assertEqual([r["dataset_id"] for r in rows], ["D0", "D1"])
        self.assertEqual(rows[0]["source_url"], "https://example.org/d0")
        self.assertEqual((rows[0]["origin"], rows[1]["origin"]), ("", "owner-collected"))
        self.assertEqual(rows[1]["ethics"], ETHICS)

    def test_restricted_data_needs_agreement_reference_and_ethics(self):
        row = {"dataset_id": "D2", "origin": "restricted", "license": "data use agreement", "source_url": "", "ethics": ""}
        problems = " ".join(rosctl.rosauto.provenance_problems(row, 0))
        self.assertIn("source_url must say where", problems)
        self.assertIn("ethics must be", problems)
        self.assertNotIn("COLLECTION_PROTOCOL", problems)
        self.assertIn("license is empty", " ".join(rosctl.rosauto.provenance_problems(dict(row, license=" "), 0)))
        self.assertIn("origin must be one of", " ".join(rosctl.rosauto.provenance_problems({"origin": "mine"}, 0)))


class TestFigureResolution(ProjectCase):
    def test_header_reader_measures_png_jpeg_and_tiff(self):
        with tempfile.TemporaryDirectory() as d:
            cases = [("a.png", png(300), (4, 3, 300)), ("b.png", png(None), (4, 3, None)), ("c.jpg", jpeg(1, 600), (40, 30, 600)),
                     ("d.jpg", jpeg(2, 118), (40, 30, 118 * 2.54)), ("e.tif", tiff(300, 2), (50, 20, 300)),
                     ("f.tif", tiff(118, 3), (50, 20, 118 * 2.54))]
            for name, data, (w, h, dpi) in cases:
                with self.subTest(name):
                    p = Path(d) / name
                    p.write_bytes(data)
                    gw, gh, gdpi = rosfig.image_info(p)
                    self.assertEqual((gw, gh), (w, h))
                    if dpi is None:
                        self.assertIsNone(gdpi)
                    else:
                        self.assertAlmostEqual(gdpi, dpi, delta=0.01)

    def figure(self, data, declared=""):
        self.write("analysis/fig1.py", "# draws fig1 with cmap='viridis'\n")
        self.write("submission/JOURNAL_PROFILE.md", "- Figure widths (mm): none stated\n- Minimum font size (pt): none stated\n")
        (self.proj / "manuscript/figures").mkdir(parents=True, exist_ok=True)
        (self.proj / "manuscript/figures/fig1.png").write_bytes(data)
        self.write("ledgers/FIGURE_MANIFEST.csv", "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars\n"
                   f"manuscript/figures/fig1.png,analysis/fig1.py,results/m.json,gap,yes,{declared},none\n")
        return " | ".join(rosctl.stage_figures(self.proj, {}).blockers)

    def test_figure_dpi_is_measured_from_the_file_not_the_manifest(self):
        self.assertEqual(self.figure(png(300), declared="300"), "")
        self.assertIn("measured 72 dpi", self.figure(png(72), declared="600"))
        self.assertIn("manifest says 600 dpi but the file has 300", self.figure(png(300), declared="600"))
        self.assertIn("records no resolution", self.figure(png(None), declared="300"))
        self.assertIn("image header unreadable", self.figure(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR"))


if __name__ == "__main__":
    unittest.main()
