#!/usr/bin/env python3
"""Render prepared lecture scenes; no paid network call in local-audio mode."""
import argparse
import array
import wave
import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

SIZES = {'720p': (1280, 720), '1080p': (1920, 1080), '4K': (3840, 2160)}


def run(*args):
    subprocess.run([str(a) for a in args], check=True, stdout=subprocess.DEVNULL)


def duration(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(path)], text=True))


def synthesize(text, previous, following, ids, output, key, voice, model):
    payload = {'text': text, 'model_id': model}
    if ids:
        payload['previous_request_ids'] = ids[-3:]
    elif previous:
        payload['previous_text'] = previous
    if following:
        payload['next_text'] = following
    url = 'https://api.elevenlabs.io/v1/text-to-speech/' + urllib.parse.quote(voice, safe='') + '?output_format=mp3_44100_128'
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={'xi-api-key': key, 'Content-Type': 'application/json', 'Accept': 'audio/mpeg'}, method='POST')
    with urllib.request.urlopen(request, timeout=180) as response:
        audio = response.read()
        request_id = response.headers.get('request-id')
    if not audio:
        raise RuntimeError('Empty speech response')
    output.write_bytes(audio)
    return request_id


def peak_pcm(path):
    peak=0
    with wave.open(str(path),"rb") as f:
        while True:
            raw=f.readframes(48000)
            if not raw:
                break
            samples=array.array("h",raw)
            import sys
            if sys.byteorder!="little":
                samples.byteswap()
            peak=max(peak,abs(min(samples)),abs(max(samples)))
    return peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--local-audio', action='store_true')
    parser.add_argument('--speech-mode',choices=('scene','beat'),default='scene',help='Scene mode uses provider character alignment; beat mode is the legacy fallback.')
    args = parser.parse_args()
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        parser.error('Install FFmpeg and FFprobe first')
    base = args.manifest.resolve().parent
    data = json.loads(args.manifest.read_text(encoding='utf-8'))
    target = float(data['target_minutes']) * 60
    scenes = data['scenes']
    if not (0 < target <= 7200 and isinstance(scenes, list) and scenes):
        parser.error('Expected a positive duration up to 120 minutes and nonempty scenes')
    width, height = SIZES[data.get('resolution', '1080p')]
    for scene in scenes:
        for field in ('title', 'narration', 'image'):
            if not isinstance(scene.get(field), str) or not scene[field].strip():
                parser.error(f'Missing scene field: {field}')
        if not isinstance(scene.get('sources'), list):
            parser.error('Each scene requires a sources list')
        for field in (['image', 'audio'] if args.local_audio else ['image']):
            if not (base / scene.get(field, '')).is_file():
                parser.error(f'Missing scene asset: {scene.get(field, field)}')
    key, voice = os.getenv('ELEVENLABS_API_KEY'), os.getenv('ELEVENLABS_VOICE_ID')
    model = os.getenv('ELEVENLABS_MODEL_ID', 'eleven_multilingual_v2')
    if not args.local_audio and (not key or not voice or model == 'eleven_v3'):
        parser.error('Set API key and authorized voice; choose a stitching-compatible model (not eleven_v3)')
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / 'segments'
    work.mkdir(exist_ok=True)
    ids, timeline, segments = [], [], []
    start = 0.0
    max_peak=0
    aligned_audio={}
    if not args.local_audio and args.speech_mode=='scene':
        from voice import aligned_request, split_pcm
        groups=[]
        for i,scene in enumerate(scenes):
            if groups and scene.get('scene_index') is not None and scene.get('scene_index')==scenes[groups[-1][0]].get('scene_index'):
                groups[-1].append(i)
            else:
                groups.append([i])
        texts=[' '.join(scenes[i]['narration'].strip() for i in group) for group in groups]
        for j,group in enumerate(groups):
            passages=[scenes[i]['narration'].strip() for i in group]
            src=work/f'group-{j:04d}.mp3'
            wav=work/f'group-{j:04d}.wav'
            alignment,rid=aligned_request(passages,texts[j-1] if j else '',texts[j+1] if j+1<len(groups) else '',ids,src,key,voice,model)
            if rid:
                ids.append(rid)
            run('ffmpeg','-hide_banner','-loglevel','error','-y','-i',src,'-ar','48000','-ac','1','-c:a','pcm_s16le',wav)
            paths=[work/f'aligned-{i:04d}.wav' for i in group]
            split_pcm(wav,passages,alignment,paths)
            aligned_audio.update(zip(group,paths))
    pcm_files=[]
    for i, scene in enumerate(scenes):
        if args.local_audio:
            source_audio = base / scene['audio']
        elif i in aligned_audio:
            source_audio=aligned_audio[i]
        else:
            source_audio = work / f'{i:04d}.mp3'
            rid = synthesize(scene['narration'], scenes[i-1]['narration'] if i else '', scenes[i+1]['narration'] if i+1 < len(scenes) else '', ids, source_audio, key, voice, model)
            if rid:
                ids.append(rid)
        audio = work / f'{i:04d}.wav'
        run('ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', source_audio, '-ar', '48000', '-ac', '1', '-c:a', 'pcm_s16le', audio)
        pcm_files.append(audio.name)
        seconds = duration(audio)
        if seconds <= 0:
            raise ValueError('Empty audio segment')
        max_peak=max(max_peak,peak_pcm(audio))
        segment = work / f'{i:04d}.mp4'
        vf = f'scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=white,setsar=1'
        common=['-t',f'{seconds:.6f}','-c:v','libx264','-preset','fast','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',segment]
        if scene.get('motion'):
            from motion import encode
            from studio import font
            background=base/scene['motion_background']
            if not background.is_file():
                raise ValueError('Missing motion background')
            encode(background,scene['motion'],scene.get('motion_style','academic'),audio,seconds,segment,width,height,font)
        elif scene.get('previous_image'):
            previous=base/scene['previous_image']
            transition=scene.get('transition','wipeleft')
            if not previous.is_file() or transition not in ('wipeleft','wipeup','fade'):
                raise ValueError('Invalid animation input')
            reveal=min(.65,seconds/3)
            graph=f'[0:v]{vf},format=yuv420p[a];[1:v]{vf},format=yuv420p[b];[a][b]xfade=transition={transition}:duration={reveal:.6f}:offset=0[v]'
            run('ffmpeg','-hide_banner','-loglevel','error','-y','-filter_complex_threads','1','-loop','1','-framerate','30','-i',previous,'-loop','1','-framerate','30','-i',base/scene['image'],'-i',audio,'-filter_complex',graph,'-map','[v]','-map','2:a',*common)
        else:
            run('ffmpeg','-hide_banner','-loglevel','error','-y','-loop','1','-framerate','30','-i',base/scene['image'],'-i',audio,'-vf',vf,*common)
        measured = duration(segment)
        timeline.append({'title': scene['title'], 'start': round(start, 3), 'end': round(start+measured, 3), 'sources': scene['sources'], 'visual_caption':scene.get('visual_caption'), 'transition':scene.get('transition','static'), 'motion':scene.get('motion')})
        start += measured
        segments.append(segment.name)
    listing = work / 'concat.txt'
    listing.write_text(''.join(f"file '{name}'\n" for name in segments), encoding='utf-8')
    video = out / 'lecture.mp4'
    normalize=['-af','loudnorm=I=-16:TP=-1.5:LRA=11'] if max_peak>10 else []
    pcm_listing=work/'pcm-concat.txt'
    pcm_listing.write_text(''.join(f"file '{name}'\n" for name in pcm_files),encoding='utf-8')
    run('ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','1','-i',listing,'-f','concat','-safe','1','-i',pcm_listing,'-map','0:v:0','-map','1:a:0','-c:v','copy',*normalize,'-ar','48000','-c:a','aac','-b:a','192k','-movflags','+faststart',video)
    measured = duration(video)
    deviation = abs(measured-target)/target
    report = {'target_seconds': target, 'actual_seconds': measured, 'duration_deviation': deviation, 'duration_pass': deviation <= 0.05, 'audio_mode': 'local' if args.local_audio else model, 'request_ids_received': len(ids), 'animated_beats':sum(bool(s.get('previous_image') or s.get('motion')) for s in scenes), 'continuous_motion_beats':sum(bool(s.get('motion')) for s in scenes), 'alignment_mode':'provider character timestamps, scene-level speech' if aligned_audio else 'measured speech beat boundaries (not word alignment)', 'speech_mode':'local' if args.local_audio else args.speech_mode, 'audio_assembly':'PCM concatenated before final AAC encoding', 'loudness_normalization_applied':bool(normalize), 'scene_timeline': timeline, 'manual_checks_pending': ['source accuracy', 'pronunciation', 'naturalness', 'audible seams', 'semantic visual alignment']}
    (out / 'quality.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    (out / 'narration.txt').write_text('\n\n'.join(s['title']+'\n'+s['narration'] for s in scenes), encoding='utf-8')
    print(json.dumps({'video': str(video), 'duration_pass': report['duration_pass'], 'actual_seconds': measured}))


if __name__ == '__main__':
    main()
