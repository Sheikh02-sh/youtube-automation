import random

import config
from utils import video_utils as vu
from utils.jobs import PipelineError

RANDOM_POOL = ["fade", "dissolve", "slideleft", "slideright", "smoothleft", "smoothright",
               "circleopen", "zoomin", "wipeleft", "wiperight", "radial"]
TRANSITIONS = ["random", "none", "fade", "dissolve", "fadeblack", "slideleft", "slideright", "smoothleft",
               "smoothright", "wipeleft", "wiperight", "circleopen", "zoomin", "pixelize", "radial"]

GRADE = "eq=contrast=1.04:saturation=1.10,unsharp=3:3:0.4"


def _pick_transitions(transition, n):
    if transition == "random":
        picks = []
        for _ in range(n - 1):
            picks.append(random.choice([t for t in RANDOM_POOL if not picks or t != picks[-1]]))
        return picks
    return [transition] * (n - 1)


def _segment(job, clip, seg, seglen, index, smooth):
    """Crop to 9:16, colour grade, and (optionally) a slow cinematic zoom, alternating in/out."""
    frames = max(int(seglen * 30), 2)
    base = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30"
    if smooth:
        z = f"1+0.12*on/{frames}" if index % 2 == 0 else f"1.12-0.12*on/{frames}"
        vf = (f"scale=1350:2400:force_original_aspect_ratio=increase,crop=1350:2400,setsar=1,fps=30,"
              f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,{GRADE}")
    else:
        vf = base + "," + GRADE
    vu.run([config.FFMPEG_BIN, "-y", "-stream_loop", "-1", "-i", str(clip), "-t", f"{seglen:.3f}", "-vf", vf,
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(seg)],
           what=f"Clip {index + 1} processing")


def render(job, clips, audio_path, duration, workdir, out_path, transition, td):
    """Crop clips to 9:16, add zoom + colour grade, join with transitions, burn captions, mix voiceover."""
    n = len(clips)
    if transition not in TRANSITIONS or transition == "none" or n == 1:
        td, transition = 0.0, "none"
    seglen = (duration + (n - 1) * td) / n
    td = min(td, seglen / 2)
    seglen = (duration + (n - 1) * td) / n
    picks = _pick_transitions(transition, n) if td > 0 else []
    if picks:
        job.log("Transitions: " + ", ".join(picks))

    segs, smooth = [], True
    for i, clip in enumerate(clips):
        seg = workdir / f"v_{i}.mp4"
        job.log(f"Editing clip {i + 1}/{n}: crop 9:16, colour grade, smooth zoom ({seglen:.1f}s)")
        try:
            _segment(job, clip, seg, seglen, i, smooth)
        except PipelineError:
            if not smooth:
                raise
            smooth = False
            job.log("Smooth zoom unavailable on this FFmpeg - using plain crop.", "warn")
            _segment(job, clip, seg, seglen, i, smooth)
        segs.append(seg)

    if n == 1:
        chain, last = "[0:v]null[x]", "[x]"
    elif td > 0:
        parts, prev = [], "[0:v]"
        for k in range(1, n):
            out = f"[x{k}]"
            parts.append(f"{prev}[{k}:v]xfade=transition={picks[k - 1]}:duration={td:.3f}:"
                         f"offset={k * (seglen - td):.3f}{out}")
            prev = out
        chain, last = ";".join(parts), prev
    else:
        chain = "".join(f"[{k}:v]" for k in range(n)) + f"concat=n={n}:v=1:a=0[x]"
        last = "[x]"
    fo = max(duration - 0.5, 0)
    filt = (f"{chain};{last}fade=t=in:st=0:d=0.35,fade=t=out:st={fo:.3f}:d=0.5,ass=captions.ass[vout];"
            f"[{n}:a]afade=t=in:st=0:d=0.1,afade=t=out:st={fo:.3f}:d=0.5[aout]")

    cmd = [config.FFMPEG_BIN, "-y"]
    for s in segs:
        cmd += ["-i", str(s)]
    cmd += ["-i", str(audio_path), "-filter_complex", filt, "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.3f}", "-movflags", "+faststart", str(out_path)]
    job.log("Joining clips, burning captions, fades, mixing voiceover...")
    vu.run(cmd, cwd=str(workdir), what="Final render")  # cwd=workdir so 'captions.ass' needs no path escaping
