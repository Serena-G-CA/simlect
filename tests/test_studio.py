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

    def test_motion_math_and_validation(self):
        from scripts.motion import tangent_y, transformed, gradient_steps, validate_motion
        self.assertAlmostEqual(tangent_y(2,2),4)
        self.assertAlmostEqual(tangent_y(3,2)-tangent_y(2,2),4)
        self.assertEqual(transformed(2,0,0),(2,0))
        self.assertEqual(transformed(2,0,1),(2,.5))
        self.assertTrue(all(a>b for a,b in zip(gradient_steps(),gradient_steps()[1:])))
        with self.assertRaises(ValueError):
            validate_motion({"kind":"eval"})
        with self.assertRaises(ValueError):
            validate_motion({"kind":"tangent","code":"arbitrary"})

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_continuous_motion_video(self):
        from PIL import Image, ImageChops
        from scripts.motion import frame
        from scripts.studio import font
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            scene={"title":"Tangent","narration":"A moving tangent. Its slope changes.",
                   "points":["Moving tangent"],"sources":["S1.1"],"added_example":True,
                   "beats":[{"narration":"A moving tangent.","caption":"Slope of a parabola","motion":{"kind":"tangent"},"audio":"audio.wav"},
                            {"narration":"Its slope changes.","caption":"Derivative","equation":"f'(x)=2x","audio":"audio.wav"}]}
            data={"title":"Calculus","target_minutes":2/60,"resolution":"720p","config":{"style":"academic"},
                  "source_index":[{"id":"S1.1","file":"notes.md","location":"line 1"}],"scenes":[scene]}
            manifest=compile_plan(data,root)
            with wave.open(str(root/"audio.wav"),"wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(48000)
                f.writeframes(b"\x00\x00"*48000)
            with Image.open(root/"scene-0001-beat-01-background.png") as im:
                for kind in ("tangent","gradient_descent","linear_transform","network_forward"):
                    a=frame(im,{"kind":kind},0,"academic",font)
                    b=frame(im,{"kind":kind},1,"academic",font)
                    self.assertIsNotNone(ImageChops.difference(a,b).getbbox())
            result=render(manifest,root,local_audio=True)
            self.assertEqual(result["continuous_motion_beats"],1)
            self.assertTrue(result["duration_pass"])

    def test_aligned_pcm_partition(self):
        from scripts.voice import boundaries, split_pcm
        parts=["Hi.","Bye."]
        text=" ".join(parts)
        aligned={"characters":list(text),"character_start_times_seconds":[i*.1 for i in range(len(text))],
                 "character_end_times_seconds":[i*.1+.08 for i in range(len(text))]}
        self.assertAlmostEqual(boundaries(parts,aligned,1)[1],.34)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            src=root/"source.wav"
            raw=b"\x11\x22"*8000
            with wave.open(str(src),"wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(8000)
                f.writeframes(raw)
            paths=[root/"a.wav",root/"b.wav"]
            split_pcm(src,parts,aligned,paths)
            chunks=[]
            for p in paths:
                with wave.open(str(p),"rb") as f:
                    chunks.append(f.readframes(f.getnframes()))
            self.assertEqual(b"".join(chunks),raw)
        with self.assertRaises(ValueError):
            boundaries(parts,dict(aligned,characters=list("different")),1)

    def test_parameterized_math(self):
        from scripts.mathspec import polynomial, derivative, trajectory, matrix_point, cumulative, validate
        from scripts.motion import validate_motion, frame
        from scripts.studio import font
        from PIL import Image, ImageChops
        specs=[
            {"kind":"polynomial_tangent","coefficients":[1,-2,0,1],"domain":[-2,2],"sweep":[-1,1]},
            {"kind":"polynomial_descent","coefficients":[1,0,2],"domain":[-3,3],"x0":2,"learning_rate":.1,"steps":5},
            {"kind":"matrix_transform","matrix":[[0,-1],[1,0]]},
            {"kind":"discrete_cdf","support":[-1,0,3],"probabilities":[.2,.3,.5]},
        ]
        self.assertEqual(polynomial([1,-2,0,1],2),5)
        self.assertEqual(derivative([1,-2,0,1],2),10)
        self.assertAlmostEqual(trajectory(specs[1])[1],1.2)
        self.assertEqual(matrix_point(specs[2]["matrix"],1,0,1),(0,1))
        self.assertEqual(cumulative(specs[3]),[.2,.5,1.])
        im=Image.new("RGB",(1280,720),"white")
        for spec in specs:
            validate_motion(spec)
            self.assertIsNotNone(ImageChops.difference(frame(im,spec,0,"academic",font),frame(im,spec,1,"academic",font)).getbbox())
        for invalid in [dict(specs[3],probabilities=[.2,.2,.2]),dict(specs[1],learning_rate=1),dict(specs[0],coefficients=[0,float("nan")]),dict(specs[2],code="x")]:
            with self.assertRaises(ValueError):
                validate(invalid)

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
