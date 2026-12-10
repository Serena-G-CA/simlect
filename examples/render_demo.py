"""Offline, reproducible lecture fixture; not a live-model or neural-voice benchmark."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.studio import compile_plan, render

def main():
    out=Path(sys.argv[1] if len(sys.argv)>1 else "output/demo").resolve()
    out.mkdir(parents=True,exist_ok=True)
    if not shutil.which("espeak-ng"):
        raise SystemExit("Install espeak-ng for the offline demonstration.")
    notes=[
        ("The derivative as a moving tangent",
         "A cubic can have changing slopes and stationary points.",
         "Let the function be x cubed minus x. Its derivative is three x squared minus one.",
         {"kind":"polynomial_tangent","coefficients":[0,-1,0,1],"domain":[-2,2],"sweep":[-1.5,1.5]},
         "Notice how the tangent rotates as the point moves along the curve.",
         "f'(x)=3x^2-1"),
        ("Gradient descent",
         "Gradient descent follows the negative derivative.",
         "For two x squared, start at two and use learning rate zero point one. Each step multiplies x by zero point six.",
         {"kind":"polynomial_descent","coefficients":[0,0,2],"domain":[-3,3],"x0":2,"learning_rate":.1,"steps":6},
         "The sequence approaches zero. The minimum of this convex quadratic is at zero.",
         "x_{k+1}=0.6x_k"),
        ("Linear transformations",
         "A matrix maps every vector, including the basis vectors.",
         "This matrix rotates vectors ninety degrees counterclockwise. Watch how the entire grid changes.",
         {"kind":"matrix_transform","matrix":[[0,-1],[1,0]]},
         "The first basis vector maps to the second, and the second maps to the negative first.",
         "A e_1=e_2"),
        ("The cumulative distribution",
         "A cumulative distribution accumulates probability mass.",
         "Consider three outcomes, minus one, zero, and three, with probabilities point two, point three, and point five.",
         {"kind":"discrete_cdf","support":[-1,0,3],"probabilities":[.2,.3,.5]},
         "At each support point, the cumulative probability jumps. At three it reaches one.",
         "F(x)=P(X\leq x)"),
    ]
    scenes=[]
    sources=[]
    for i,(title,concept,narr,motion,recap,eq) in enumerate(notes,1):
        sid=f"S1.{i}"
        sources.append({"id":sid,"file":"demo-notes.md","location":f"section {i}"})
        beats=[{"narration":narr,"caption":concept,"motion":motion},
               {"narration":recap,"caption":"Key relationship","equation":eq}]
        for j,beat in enumerate(beats,1):
            name=f"voice-{i}-{j}.wav"
            subprocess.run(["espeak-ng","-v","en-us","-s","155","-w",str(out/name),beat["narration"]],check=True)
            beat["audio"]=name
        scenes.append({"title":title,"narration":" ".join(b["narration"] for b in beats),"points":[concept],
                       "sources":[sid],"added_example":True,"beats":beats})
    (out/"demo-notes.md").write_text("\n\n".join(f"## {title}\n{concept}\n{narr}\n{recap}" for title,concept,narr,_,recap,_ in notes),encoding="utf-8")
    data={"title":"Mathematics in motion","target_minutes":1.25,"resolution":"720p","config":{"style":"academic"},
          "source_index":sources,"scenes":scenes}
    manifest=compile_plan(data,out)
    quality=render(manifest,out,local_audio=True)
    quality["fixture"]="Hand-authored instructional fixture; eSpeak NG offline speech. No live model, neural voice, or human quality assessment."
    (out/"quality.json").write_text(json.dumps(quality,indent=2),encoding="utf-8")
    assert quality["continuous_motion_beats"]==4
    print(json.dumps(quality,ensure_ascii=False))

if __name__=="__main__":
    main()
