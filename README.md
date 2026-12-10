# SIMLECT

**Source-grounded academic lecture generation.** One repository, one skill, one local Studio.

SIMLECT turns course notes into a structured chapter plan, coherent narration, progressive mathematical boards, bar-chart visual beats and a rendered MP4 with a measured scene timeline. The hosted-agent workflow remains available in [SKILL.md](SKILL.md).

## Quick start

Requires Python 3.10+, FFmpeg/FFprobe with libx264, and a suitable Unicode font (Noto Sans CJK for Chinese, or set SIMLECT_FONT).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export OPENAI_API_KEY='...'
export SIMLECT_MODEL='your-available-json-capable-model'
export ELEVENLABS_API_KEY='...'
export ELEVENLABS_VOICE_ID='your-authorized-voice-id'
streamlit run app.py
```

The local Studio lets you upload PDF, DOCX, PPTX, Markdown, LaTeX or text, choose duration (1–120 minutes), language, level, teaching and visual style, preview the plan, and render separately.

CLI:
```bash
python scripts/studio.py lecture.pdf --out output --minutes 20 --language English --style academic --allow-cloud
python scripts/render.py output/lesson.json --out output
python -m unittest discover -s tests -v
```

For a fully agent-prepared manifest, use the existing renderer with --local-audio for offline prerecorded speech. No paid call is made in that mode.

## Outputs and limits

- plan.json: chapters represented by scenes, narration, source IDs and extraction warnings
- lesson.json and scene PNGs: compiled visual manifest
- lecture.mp4, narration.txt, quality.json: rendered media and measured duration
- Planning uses the configured OpenAI model; speech uses ElevenLabs request stitching. Both require authorized API access and incur costs.
- Source extraction is text-first, not OCR or visual understanding; inspect figures, equations and scanned pages separately. Source IDs are validated, not proof of factual entailment.
- Dynamic visual beats with persistent equation steps and bar-chart reveals timed to measured audio chunks. These are board-image wipe transitions, not continuous plot interpolation, handwritten strokes or word-aligned subtitles. Legacy still-image manifests remain supported. Duration is targeted, not guaranteed; out-of-tolerance output is flagged. Naturalness requires listening tests.
- Local single-user Studio only; no hosted multi-user service or public deployment. Do not expose it to untrusted users. Do not commit credentials or sensitive generated media.

See [SKILL.md](SKILL.md) for quality and delivery requirements.
