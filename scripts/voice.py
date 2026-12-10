"""Scene-level speech and exact partitioning by provider character timestamps."""
import base64
import json
import math
import urllib.parse
import urllib.request
import wave
from pathlib import Path

def aligned_request(passages, previous, following, ids, output, key, voice, model):
    text=" ".join(passages)
    payload={"text":text,"model_id":model}
    if ids:
        payload["previous_request_ids"]=ids[-3:]
    elif previous:
        payload["previous_text"]=previous
    if following:
        payload["next_text"]=following
    url="https://api.elevenlabs.io/v1/text-to-speech/"+urllib.parse.quote(voice,safe="")+"/with-timestamps?output_format=mp3_44100_128"
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),
        headers={"xi-api-key":key,"Content-Type":"application/json","Accept":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=180) as response:
        result=json.load(response)
        rid=response.headers.get("request-id")
    alignment=result.get("alignment")
    if not alignment:
        raise ValueError("Provider returned no original-text alignment")
    audio=base64.b64decode(result["audio_base64"],validate=True)
    if not audio:
        raise ValueError("Provider returned empty audio")
    output.write_bytes(audio)
    return alignment,rid

def boundaries(passages,alignment,total):
    text=" ".join(passages)
    chars=alignment.get("characters",[])
    starts=alignment.get("character_start_times_seconds",[])
    ends=alignment.get("character_end_times_seconds",[])
    if "".join(chars)!=text or len(chars)!=len(text) or len(starts)!=len(chars) or len(ends)!=len(chars):
        raise ValueError("Timestamp alignment does not match original narration; use beat mode explicitly")
    if not all(math.isfinite(a) and math.isfinite(b) and 0<=a<=b<=total+.15 for a,b in zip(starts,ends)):
        raise ValueError("Invalid alignment timestamps")
    if any(a>b for a,b in zip(starts,starts[1:])) or any(a>b for a,b in zip(ends,ends[1:])):
        raise ValueError("Unordered alignment timestamps")
    result=[0.]
    cursor=0
    for p in passages[:-1]:
        cursor+=len(p)
        left,right=ends[cursor-1],starts[cursor+1]
        if right<left:
            raise ValueError("Overlapping speech at visual boundary")
        result.append((left+right)/2)
        cursor+=1
    result.append(total)
    if any(b-a<.05 for a,b in zip(result,result[1:])):
        raise ValueError("Invalid or too-short aligned speech beat")
    return result

def split_pcm(source,passages,alignment,outputs):
    if len(outputs)!=len(passages):
        raise ValueError("Expected one output for every passage")
    with wave.open(str(source),"rb") as f:
        rate=f.getframerate()
        total=f.getnframes()
        cuts=[round(x*rate) for x in boundaries(passages,alignment,total/rate)]
        cuts[-1]=total
        for a,b,path in zip(cuts,cuts[1:],outputs):
            with wave.open(str(path),"wb") as out:
                out.setparams(f.getparams())
                out.writeframes(f.readframes(b-a))
    return cuts
