import tempfile
import shutil
import wave
import json
import unittest
from pathlib import Path
from scripts.studio import extract, plan, compile_plan, validate_scene, render

class StudioTests(unittest.TestCase):
    def test_plan_and_compile(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            src=root/"lecture.md"
            src.write_text("Variance measures squared deviation from the mean.",encoding="utf-8")
            def fake(instructions,payload):
                if "chapter_count" in payload:
                    return {"title":"Statistics","chapters":[{"title":"Variance","objectives":["Explain variance"],"sources":["S1.1"]}]}
                return {"scenes":[{"title":"Variance","narration":"Variance measures dispersion.",
                    "points":["Squared deviations from the mean"],"equation":r"\sigma^2","sources":["S1.1"],"added_example":False}]}
            result=plan([src],root,minutes=1,generate=fake)
            path=compile_plan(result,root)
            self.assertTrue(path.is_file())
            self.assertTrue((root/"scene-0001.png").is_file())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_offline_video(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            Image.new("RGB",(640,360),"white").save(root/"board.png")
            with wave.open(str(root/"audio.wav"),"wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(48000)
                f.writeframes(b"\x00\x00"*48000*2)
            data={"title":"Offline smoke test","target_minutes":2/60,"resolution":"720p",
                  "scenes":[{"title":"Test","narration":"Synthetic silence, not speech.",
                  "image":"board.png","audio":"audio.wav","sources":["fixture"]}]}
            manifest=root/"lesson.json"
            manifest.write_text(json.dumps(data))
            result=render(manifest,root,local_audio=True)
            self.assertTrue((root/"lecture.mp4").stat().st_size>0)
            self.assertTrue(result["duration_pass"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_animated_video(self):
        from PIL import Image, ImageChops
        import math, array
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            scene={"title":"Coin variance","narration":"A fair coin. Then variance.",
                   "points":["A fair coin"],"sources":["S1.1"],
                   "beats":[{"narration":"A fair coin.","caption":"Equal probability",
                             "chart":{"title":"Probability","labels":["0","1"],"values":[0.5,0.5]},"audio":"audio.wav"},
                            {"narration":"Then variance.","caption":"Squared deviation",
                             "equation":r"\mathrm{Var}(X)=1/4","audio":"audio.wav"}]}
            data={"title":"Probability","target_minutes":4/60,"resolution":"720p","config":{"style":"academic"},
                  "source_index":[{"id":"S1.1","file":"notes.md","location":"lines 1–3"}],"scenes":[scene]}
            manifest=compile_plan(data,root)
            with wave.open(str(root/"audio.wav"),"wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(48000)
                f.writeframes(array.array("h",(int(2500*math.sin(2*math.pi*440*i/48000)) for i in range(96000))).tobytes())
            with Image.open(root/"scene-0001-beat-01.png") as a, Image.open(root/"scene-0001-beat-02.png") as b:
                self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
            result=render(manifest,root,local_audio=True)
            self.assertEqual(result["animated_beats"],2)
            self.assertTrue(result["duration_pass"])

    def test_unknown_source(self):
        with self.assertRaises(ValueError):
            validate_scene({"title":"A","narration":"B","points":["C"],"sources":["missing"]},{"S1.1"})

    def test_empty_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"empty.txt"
            p.write_text("")
            with self.assertRaises(ValueError):
                extract([p])

if __name__=="__main__":
    unittest.main()
