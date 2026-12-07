"""Voiceover: one TTS call per sentence -> exact sentence timings for captions."""
import config
from services.tts import piper_tts, elevenlabs_tts, edge_tts_service
from utils import video_utils as vu
from utils.caption_utils import split_sentences
from utils.jobs import PipelineError


def list_voices(engine, lang=None):
    if engine == "elevenlabs":
        return elevenlabs_tts.list_voices()
    if engine == "edge":
        return edge_tts_service.list_voices(lang)
    return piper_tts.list_voices()


def create_voiceover(job, script, engine, voice, workdir, lang="en"):
    sentences = split_sentences(script)
    if not sentences:
        raise PipelineError("Script is empty - nothing to voice.")
    wavs, timings, cursor = [], [], 0.0
    for i, sent in enumerate(sentences):
        raw = workdir / (f"tts_{i}.mp3" if engine in ("elevenlabs", "edge") else f"tts_{i}.wav")
        if engine == "elevenlabs":
            elevenlabs_tts.synthesize(sent, voice, raw)
        elif engine == "edge":
            edge_tts_service.synthesize(sent, voice, raw, lang)
        else:
            piper_tts.synthesize(sent, voice, raw)
        wav = workdir / f"seg_{i}.wav"
        # normalise + 0.15s breathing gap so every part has identical params
        vu.run([config.FFMPEG_BIN, "-y", "-i", str(raw), "-ar", "44100", "-ac", "1",
                "-af", "apad=pad_dur=0.15", "-c:a", "pcm_s16le", str(wav)], what="Audio convert")
        dur = vu.probe_duration(wav)
        timings.append((sent, cursor, dur))
        cursor += dur
        wavs.append(wav)
        job.log(f"Voiced sentence {i + 1}/{len(sentences)} ({dur:.1f}s)")
    lst = workdir / "concat.txt"
    lst.write_text("".join(f"file '{w.as_posix()}'\n" for w in wavs), encoding="utf-8")
    out = config.AUDIO_DIR / f"{workdir.name}.wav"
    vu.run([config.FFMPEG_BIN, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c:a", "pcm_s16le", str(out)], what="Audio concat")
    return out, vu.probe_duration(out), timings
