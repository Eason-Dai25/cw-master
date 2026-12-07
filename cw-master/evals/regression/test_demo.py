"""Tiny synthetic samples and mocked FFmpeg. No codec installation required."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(d / "scripts" for d in HERE.parents if (d / "scripts/compare_demo.py").is_file())))
import compare_demo as demo


def metrics(a, b):
    return demo.compare([bytes([x]) for x in a], [bytes([y]) for y in b], 4, 10, 20, len(a))


def box(kind, body=b""):
    return (8 + len(body)).to_bytes(4, "big") + kind + body


def fixture(reference=bytes([0, 0, 0, 1])):
    body = box(b"dref", (1).to_bytes(8, "big") + box(b"url ", reference))
    for kind in (b"dinf", b"minf", b"mdia", b"trak", b"moov"):
        body = box(kind, body)
    return box(b"ftyp", b"isom") + body + box(b"mdat", b"synthetic")


class Comparison(unittest.TestCase):
    def test_static_and_one_sided(self):
        for level in (0, 255):
            r = metrics([0]*6, [level]*6)
            self.assertEqual(r["frame_similarity"], 1 - level/255)
            self.assertIsNone(r["motion_similarity"])
            self.assertEqual(r["events"], [])
        r = metrics([0]*100, [0]*99 + [255])
        self.assertEqual(r["frame_similarity"], .99)
        self.assertEqual(r["motion_similarity"], 0)
        self.assertIsNone(r["peak_offset_s"])

    def test_signed_change_and_timing(self):
        self.assertEqual(metrics([0, 1], [1, 0])["motion_similarity"], 0)
        r = metrics([0, 1, 6], [30, 31, 36])
        self.assertEqual(r["motion_similarity"], 1)
        self.assertLess(r["frame_similarity"], 1)
        self.assertEqual(r["events"][0]["a_s"], 10.5)
        self.assertEqual(r["events"][0]["b_s"], 20.5)
        r = metrics([0, 5, 5], [0, 0, 5])
        self.assertEqual(r["peak_offset_s"], .25)
        self.assertEqual(r["motion_similarity"], 0)
        self.assertEqual(r["events"][0]["delta_mae"], 5)
        self.assertEqual(len(metrics(range(20), range(20))["events"]), 4)

    def test_incomplete(self):
        for b in ([], [1], [1, 2]):
            r = metrics([1, 2, 3], b)
            self.assertEqual((r["status"], r["paired"]), ("insufficient", len(b)))
        self.assertIsNone(metrics([1], [])["frame_similarity"])
        self.assertIsNone(metrics([1], [1])["motion_similarity"])


class Command(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.a, self.b, self.ff = root / "x a.mp4", root / "y.MOV", root / "ffmpeg.exe"
        for path in (self.a, self.b):
            path.write_bytes(fixture())
        self.ff.touch()
        self.argv = [str(self.a), str(self.b), "--duration", "1", "--ffmpeg", str(self.ff)]

    def call(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = demo.main(self.argv + list(args))
        return code, json.loads(buf.getvalue())

    def test_help(self):
        proc = subprocess.run([sys.executable, "-B", demo.__file__, "-h"], capture_output=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(b"--crop-b", proc.stdout)

    @patch.dict(os.environ, {"FFREPORT": "file=bad.log"})
    @patch.object(demo.subprocess, "run")
    def test_bounded_video_only(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, bytes(demo.PIXELS * 4))
        before = {p.name: p.read_bytes() for p in self.a.parent.iterdir()}
        code, out = self.call("--start-a", "2.5", "--crop-b", "12:9:1:2")
        self.assertEqual((code, out["status"], run.call_count), (0, "ok", 2))
        for index, call in enumerate(run.call_args_list):
            cmd, kw = call.args[0], call.kwargs
            self.assertEqual(cmd[0], str(self.ff))
            self.assertFalse(kw.get("shell", False))
            self.assertNotIn("FFREPORT", kw["env"])
            self.assertTrue(0 < kw["timeout"] <= 60)
            for flag in ("-nostdin", "-an", "-sn", "-dn", "-max_pixels", "-max_alloc"):
                self.assertIn(flag, cmd)
            for flag, expected in (("-protocol_whitelist", "file"), ("-enable_drefs", "0"),
                                   ("-use_absolute_path", "0"), ("-map", "0:V:0"), ("-f", "mov"),
                                   ("-frames:v", "4"), ("-threads", "1")):
                self.assertEqual(cmd[cmd.index(flag) + 1], expected)
            self.assertEqual("crop=" in cmd[cmd.index("-vf") + 1], bool(index))
            self.assertEqual(float(cmd[cmd.index("-ss") + 1]), [2.5, 0][index])
            self.assertEqual(cmd[-1], "pipe:1")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.a.parent.iterdir()})

    @patch.object(demo.subprocess, "run")
    def test_invalid_input_never_executes(self, run):
        for flag, invalid in (("--start-a", "-1"), ("--start-b", "nan"), ("--duration", "inf"),
                              ("--duration", "121"), ("--fps", "13"), ("--fps", "0"),
                              ("--crop-a", "1:2:-3:4"), ("--crop-b", "1:1:0:0,movie=x"),
                              ("--crop-a", "0:5:0:0"), ("--ffmpeg", "ffmpeg.exe")):
            self.assertEqual(self.call(flag, invalid)[0], 2)
        for path in ("https://invalid/x.mp4", "//server/file.mp4", r"\\server\x.mov", "file:tmp.mp4",
                     "a.mp4:stream", "concat:x|y", "pipe:0"):
            with self.assertRaises(ValueError):
                demo.local(path)
        for bad in (b"#EXTM3U\nhttps://invalid", fixture(bytes(4) + b"http://invalid"),
                    fixture(bytes(4)), fixture()[:-3], fixture() + box(b"rmra")):
            self.b.write_bytes(bad)
            self.assertEqual(self.call()[0], 2)
        run.assert_not_called()

    @patch.object(demo.subprocess, "run")
    def test_errors_and_partial_data(self, run):
        for code, data in ((1, b""), (0, b"short"), (0, bytes(demo.PIXELS * 5))):
            run.return_value = subprocess.CompletedProcess([], code, data)
            self.assertEqual(self.call()[0], 2)
        run.return_value = subprocess.CompletedProcess([], 0, bytes(demo.PIXELS))
        self.assertEqual(self.call()[0], 1)
        run.side_effect = subprocess.TimeoutExpired("ffmpeg", 45)
        self.assertIn("timeout", self.call()[1]["error"])


if __name__ == "__main__":
    unittest.main()
