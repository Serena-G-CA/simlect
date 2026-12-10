import tempfile
import unittest
from pathlib import Path
from scripts.studio import extract, plan, compile_plan, validate_scene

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
