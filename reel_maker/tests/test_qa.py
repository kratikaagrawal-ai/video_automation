"""QA self-test: a clean mock video must PASS, and every small tampering below must raise an ALERT from the right check.
   python -m reel_maker test   (or: python -m unittest reel_maker.tests.test_qa)"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

os.environ["VC_MOCK"] = "1"
import config  # noqa: E402
import qa  # noqa: E402
import run_daily  # noqa: E402
import series  # noqa: E402
import timing  # noqa: E402


def sh(*a):
    subprocess.run(a, check=True, capture_output=True)


class QASelfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp())
        cls.base = cls.tmp / "base"
        s = series.get(2)
        pick = {"type": "teaching", "topic": s["topic"], "angle": "", "series": s}
        res = run_daily.make_one(pick, "2026-01-01", cls.base, "video", True)
        assert res["status"] == "PASS", res

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def load(self, folder):
        sc = json.loads((folder / "script.json").read_text(encoding="utf-8"))
        audio = folder / "voice.mp3"
        b = timing.scene_bounds(audio, [x["narration"] for x in sc["scenes"]])
        return qa.Context(folder, sc, audio, b, "teaching")

    def mutate(self, fn):
        d = self.tmp / "m"
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(self.base, d)
        fn(d)
        return qa.run_qa(self.load(d))

    def expect(self, report, check):
        hit = [f for f in report["findings"] if f["check"] == check and f["level"] == "ALERT"]
        self.assertTrue(hit, f"no ALERT from '{check}'. Got: {[(f['check'], f['message']) for f in report['findings']]}")

    def test_clean_video_passes(self):
        rep = qa.run_qa(self.load(self.base))
        self.assertEqual(rep["verdict"], "PASS", [f for f in rep["findings"] if f["level"] == "ALERT"])

    def test_video_shortened(self):
        def f(d):
            dur = timing.duration(d / "video.mp4")
            sh("ffmpeg", "-y", "-i", str(d / "video.mp4"), "-t", f"{dur - 0.6:.2f}", "-c", "copy", str(d / "v2.mp4"))
            (d / "v2.mp4").replace(d / "video.mp4")
        self.expect(self.mutate(f), "av_duration")

    def test_audio_too_quiet(self):
        def f(d):
            sh("ffmpeg", "-y", "-i", str(d / "video.mp4"), "-af", "volume=-25dB", "-c:v", "copy", str(d / "v2.mp4"))
            (d / "v2.mp4").replace(d / "video.mp4")
        self.expect(self.mutate(f), "loudness")

    def test_script_edited_after_render(self):
        def f(d):
            sc = json.loads((d / "script.json").read_text(encoding="utf-8"))
            sc["scenes"][1]["title"] += " X"
            (d / "script.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
        self.expect(self.mutate(f), "built_from_current_files")

    def test_voice_replaced(self):
        def f(d):
            sh("ffmpeg", "-y", "-i", str(d / "voice.mp3"), "-af", "volume=0.9", str(d / "v2.mp3"))
            (d / "v2.mp3").replace(d / "voice.mp3")
        self.expect(self.mutate(f), "built_from_current_files")

    def test_narration_file_differs(self):
        def f(d):
            p = d / "narration.txt"
            p.write_text(p.read_text(encoding="utf-8") + " extra", encoding="utf-8")
        self.expect(self.mutate(f), "narration_file")

    def test_wrong_comment_word(self):
        def f(d):
            sc = json.loads((d / "script.json").read_text(encoding="utf-8"))
            sc["cta_shown"] = "XYZ"
            (d / "script.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
        self.expect(self.mutate(f), "cta_keyword")

    def test_series_tomorrow_wrong(self):
        def f(d):
            sc = json.loads((d / "script.json").read_text(encoding="utf-8"))
            sc["series"]["tomorrow"] = "Wrong topic"
            (d / "script.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
        self.expect(self.mutate(f), "series_consistency")

    def test_cover_deleted(self):
        self.expect(self.mutate(lambda d: (d / "cover_4x5.png").unlink()), "cover_images")

    def test_frame_deleted(self):
        def f(d):
            tl = (d / "timeline.txt").read_text(encoding="utf-8").splitlines()
            frame = [l.split("'")[1] for l in tl if l.startswith("file")][5]
            # the timeline stores absolute paths of the base folder; point it at the copy and remove one frame
            txt = (d / "timeline.txt").read_text(encoding="utf-8").replace(str(self.base), str(d))
            (d / "timeline.txt").write_text(txt, encoding="utf-8")
            pathlib.Path(frame.replace(str(self.base), str(d))).unlink()
        self.expect(self.mutate(f), "still_shots")

    def test_advice_injected(self):
        def f(d):
            sc = json.loads((d / "script.json").read_text(encoding="utf-8"))
            sc["scenes"][1]["narration"] += " Isko abhi buy karo, guaranteed returns."
            (d / "script.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
        self.expect(self.mutate(f), "compliance_scan")

    def test_audio_track_removed(self):
        def f(d):
            sh("ffmpeg", "-y", "-i", str(d / "video.mp4"), "-an", "-c:v", "copy", str(d / "v2.mp4"))
            (d / "v2.mp4").replace(d / "video.mp4")
        self.expect(self.mutate(f), "video_format")


if __name__ == "__main__":
    unittest.main()
