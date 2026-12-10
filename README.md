# SIMLECT — initial skill scaffold

A host-agent skill for configurable, source-grounded lecture videos. Start with `SKILL.md`. The renderer converts agent-prepared scene images and narrated chunks into MP4, a measured scene timeline, a transcript, and a duration audit. It includes an ElevenLabs request-stitching adapter and offline prerecorded-audio mode.

Requirements: Python 3.10+, FFmpeg with libx264, FFprobe. The example is illustrative and needs image/audio assets. It does not claim to be a one-minute finished lecture. The agent must supply the source extraction, lecture script and rendered visuals; fine-grained animation, speech alignment and automatic perceptual QA are future work. Live TTS requires API credentials and incurs provider costs. See SKILL.md for usage and privacy requirements.
