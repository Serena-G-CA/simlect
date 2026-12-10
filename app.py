"""Local lecture studio. Launch: streamlit run app.py."""
import json
import os
import tempfile
from pathlib import Path
import streamlit as st
from scripts.render import synthesize
from scripts.studio import FORMATS, STYLES, plan, compile_plan, render

st.set_page_config(page_title="SIMLECT", layout="wide")
st.title("SIMLECT")
st.caption("Source-grounded academic lecture generation")
with st.sidebar:
    minutes=st.slider("Duration (minutes)",1,120,15)
    language=st.selectbox("Language",["source language","English","Mandarin Chinese"])
    level=st.selectbox("Level",["introductory","university","graduate"])
    teaching=st.selectbox("Teaching style",["professor","tutorial","seminar"])
    style=st.selectbox("Visual style",STYLES)
    consent=st.checkbox("Authorize cloud processing of uploaded text by the configured planning provider, and narration by the speech provider.")
uploads=st.file_uploader("Course materials",type=[s[1:] for s in sorted(FORMATS)],accept_multiple_files=True)
if st.button("Generate lecture plan",disabled=not uploads or not consent,type="primary"):
    st.session_state.pop("lecture",None)
    st.session_state.pop("quality",None)
    try:
        folder=tempfile.TemporaryDirectory(prefix="simlect-")
        root=Path(folder.name)
        paths=[]
        for i, upload in enumerate(uploads):
            path=root/f"{i+1}-{Path(upload.name).name}"
            path.write_bytes(upload.getvalue())
            paths.append(path)
        with st.spinner("Planning the lecture and compiling academic visuals"):
            data=plan(paths,root,minutes,language,level,teaching,style)
            manifest=compile_plan(data,root)
        st.session_state.lecture=(folder,data,manifest)
    except Exception as e:
        st.error(str(e))
if "lecture" in st.session_state:
    folder,data,manifest=st.session_state.lecture
    root=Path(folder.name)
    st.subheader(data["title"])
    for warning in data["extraction_warnings"]:
        st.warning(warning)
    st.caption(f'{len(data["scenes"])} scenes · target {data["target_minutes"]} minutes')
    col,other=st.columns([3,2])
    with col:
        i=st.selectbox("Preview scene",range(len(data["scenes"])),format_func=lambda i:data["scenes"][i]["title"])
        st.image(str(root/f"scene-{i+1:04d}.png"))
    with other:
        st.write(data["scenes"][i]["narration"])
        st.caption("Source IDs: "+", ".join(data["scenes"][i]["sources"]))
    st.download_button("Download plan",json.dumps(data,ensure_ascii=False,indent=2),"plan.json","application/json")
    st.info("Rendering uses the configured licensed ElevenLabs voice and consumes API credits. Review the plan first.")
    if st.button("Preview narrator",disabled=not consent):
        try:
            key=os.environ["ELEVENLABS_API_KEY"]
            voice=os.environ["ELEVENLABS_VOICE_ID"]
            model=os.getenv("ELEVENLABS_MODEL_ID","eleven_multilingual_v2")
            if model=="eleven_v3":
                raise ValueError("Choose a stitching-compatible speech model.")
            scene=data["scenes"][i]
            following=data["scenes"][i+1]["narration"] if i+1<len(data["scenes"]) else ""
            previous=data["scenes"][i-1]["narration"] if i else ""
            with st.spinner("Generating a paid scene-level voice preview"):
                synthesize(scene["narration"],previous,following,[],root/"preview.mp3",key,voice,model)
            st.audio(str(root/"preview.mp3"))
        except Exception as e:
            st.error(str(e))
    if st.button("Render lecture video",disabled=not consent):
        st.session_state.pop("quality",None)
        try:
            with st.spinner("Synthesizing narration and rendering video"):
                st.session_state.quality=render(manifest,root)
        except Exception as e:
            st.error(str(e))
    if "quality" in st.session_state:
        quality=st.session_state.quality
        if not quality["duration_pass"]:
            st.warning("Measured duration is outside tolerance. Revise the plan before final delivery.")
        st.video(str(root/"lecture.mp4"))
        for name,mime in [("lecture.mp4","video/mp4"),("quality.json","application/json"),("narration.txt","text/plain")]:
            st.download_button("Download "+name,(root/name).read_bytes(),name,mime)
        st.json(quality)
