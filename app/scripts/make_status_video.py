#!/usr/bin/env python3
"""Cut a ~30 second vertical (9:16) highlight video for WhatsApp Status / Reels from the raw demo recording.
Run AFTER make_demo.py (reuses demo/raw).  Output: demo/atlas-status.mp4  (1080x1920, H.264/AAC, well under WhatsApp's 16 MB)
Run with the backend venv:  backend/.venv/bin/python app/scripts/make_status_video.py

Lip-sync: Atlas's voice is placed using the same flash-calibrated clock as the picture (see make_demo.calibrate), so the
audio lands on the frame where his mouth starts moving. Cut points are chosen automatically from the recorded timeline."""

import glob
import json
import os
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import make_demo as md

RAW, OUT = md.RAW, md.OUT
TMP = RAW / "status_parts"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
NAME = os.environ.get("STATUS_NAME", "me")
LIMIT = float(os.environ.get("STATUS_SECONDS", "30"))
END = 2.2


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + r.stderr[-1800:])


def esc(s):
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def voice_groups(clips, a, b):
    """Voice clips (start, end) inside [a, b)."""
    return [(s, e) for s, e in clips if a <= s < b]


def main():
    geo = json.loads((RAW / "ready.json").read_text())
    ev, t0, r0, ok = md.timing(geo)
    if not ok:
        print("warning: lip-sync calibration unavailable", flush=True)
    TMP.mkdir(exist_ok=True)
    clips = []
    for f in sorted(glob.glob(str(RAW / "audio_*.wav"))):
        d = float(
            subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True
            ).stdout
        )
        s = r0(int(os.path.basename(f)[6:-4])) + int(os.environ.get("DEMO_AUDIO_OFFSET_MS", "0")) / 1000
        clips.append((s, s + d, f))
    # one audio track: every clip at its calibrated time
    ins, af = [], []
    for i, (s, _e, f) in enumerate(clips):
        ins += ["-i", f]
        af.append(f"[{i}:a]adelay={int(s * 1000)}|{int(s * 1000)}[s{i}]")
    voice = TMP / "voice.wav"
    run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            *ins,
            "-filter_complex",
            ";".join(af)
            + f";{''.join(f'[s{i}]' for i in range(len(clips)))}amix=inputs={len(clips)}:normalize=0:dropout_transition=0,volume=1.7,aresample=48000[a]",
            "-map",
            "[a]",
            "-t",
            "400",
            str(voice),
        ]
    )
    cl = [(s, e) for s, e, _ in clips]

    says = [(r0(e["t"]), e["text"]) for e in ev if e["type"] == "say"]
    approved = next((r0(e["t"]) for e in ev if e["type"] == "approved"), None)
    persona_t = [r0(e["t"]) for e in ev if e["type"] == "persona"]

    def typing(txt):
        return len(txt) * 0.038 + 0.4

    def next_say(i):
        return says[i + 1][0] if i + 1 < len(says) else 1e9

    marker = next(
        (r0(e["t"]) for e in ev if e["type"] == "marker" and approved is not None and r0(e["t"]) > approved), None
    )  # the cursor starts moving
    scenes = []  # (start, end, speed, line1, line2, framing)
    # 1. greeting: a moment of typing, then the whole spoken answer (tight on Atlas)
    t, txt = says[0]
    g = voice_groups(cl, t, next_say(0))
    l1, l2 = "Hey Atlas, good morning!", "He answers out loud"
    scenes += [(t - 0.3, t + 1.6, 1, l1, l2, "tight"), (g[0][0] - 0.9, min(g[-1][1], g[0][0] + 7.0) + 0.5, 1, l1, l2, "tight")]
    # 2. Calculator (wide, so the Calculator is in frame): command, permission card, fast-forward, the cursor GLIDING to the button, spoken result
    ci = next(i for i, (_, x) in enumerate(says) if "Calculator on my screen" in x)
    t, txt = says[ci]
    g = voice_groups(cl, approved, next_say(ci))
    l1, l2 = "He can see my screen", "and click for me, with my OK"
    scenes += [(t - 0.2, t + 1.4, 1, l1, l2, "wide"), (approved - 1.8, approved, 1, l1, l2, "wide")]
    if marker is not None:
        if marker - 0.6 - (approved + 0.8) > 1.5:
            scenes += [(approved + 0.8, marker - 0.6, 5, l1, l2, "wide")]
        scenes += [(marker - 0.6, marker + 2.8, 1, l1, l2, "wide")]  # ring on the button, glowing cursor glides over, click
    if g:
        scenes += [(g[0][0] - 0.8, g[-1][1] + 0.4, 1, l1, l2, "wide")]
    # 3. another character (tight)
    mi = next(i for i, (_, x) in enumerate(says) if "Introduce yourself" in x)
    t, txt = says[mi]
    g = voice_groups(cl, t, next_say(mi))
    l1, l2 = "Switch characters", "meet Max the robot"
    scenes += [
        (max(persona_t[0], t - 2.4) if persona_t else t - 2.0, t - 0.8, 1, l1, l2, "tight"),
        (g[0][0] - 0.8, g[-1][1] + 0.4, 1, l1, l2, "tight"),
    ]

    # trim the story to the platform limit by shortening the longest 1x scenes' tails if needed
    def total(sc):
        return sum((s_[1] - s_[0]) / s_[2] for s_ in sc) + END

    while total(scenes) > LIMIT:
        k = max(
            (i for i, s_ in enumerate(scenes) if s_[2] == 1 and s_[1] - s_[0] > 3.2 and s_[5] == "tight"),
            key=lambda i: scenes[i][1] - scenes[i][0],
            default=None,
        )
        if k is None:
            break
        a, b, sp, l1, l2, fr = scenes[k]
        scenes[k] = (a, b - 0.4, sp, l1, l2, fr)
    scenes = [s_ for s_ in scenes if s_[1] - s_[0] > 0.25]
    print(
        f"{len(scenes)} scenes, {total(scenes):.1f}s planned:",
        [(round(s_[0], 1), round(s_[1], 1), s_[2], s_[5]) for s_ in scenes],
        flush=True,
    )

    W, menu = geo["display"]["width"], geo["work"]["y"]
    bx, by, bw, bh = int(W * 0.62), menu, W - int(W * 0.62), 150
    wnd = geo["window"]
    FR = {  # (crop x, y, w, h) on the 1512x982 screen -> drawn at 1080 wide (wide) or 900 wide (tight)
        "wide": ((230, 36, 1282, geo["work"]["y"] + geo["work"]["height"] - 36 - 2), 1080),  # ends just above the Dock
        "tight": ((max(0, wnd["x"] - 30), wnd["y"] + 6, W - max(0, wnd["x"] - 30), wnd["height"] - 20), 900),
    }
    parts = []
    for n, (a, b, sp, l1, l2, fr) in enumerate(scenes):
        dur = (b - a) / sp
        (cx, cy, cw, ch), fw = FR[fr]
        fgh = int(fw * ch / cw) // 2 * 2
        fgy = 340 + (1280 - fgh) // 2
        fgx = (1080 - fw) // 2
        vf = (
            f"[0:v]trim={a:.3f}:{b:.3f},setpts=(PTS-STARTPTS)/{sp},split=3[x0][x1][x2];[x1]crop={bw}:{bh}:{bx}:{by},boxblur=22:3[nb];[x2]crop=380:430:0:{menu},boxblur=22:3[wb];"
            f"[x0][nb]overlay={bx}:{by}[y1];[y1][wb]overlay=0:{menu},fps=30,crop={cw}:{ch}:{cx}:{cy},split[f][g];"
            f"[g]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:6,eq=brightness=-0.38[bg];[f]scale={fw}:{fgh}[fg];[bg][fg]overlay={fgx}:{fgy},"
            f"drawtext=fontfile='{BOLD}':text='Meet Atlas':fontsize=104:fontcolor=white:x=(w-text_w)/2:y=110:shadowcolor=black@0.6:shadowx=3:shadowy=3,"
            f"drawtext=fontfile='{BOLD}':text='my AI assistant that lives on my Mac':fontsize=44:fontcolor=0xcfe0ff:x=(w-text_w)/2:y=240,"
            f"drawtext=fontfile='{BOLD}':text='{esc(l1)}':fontsize=62:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=22:x=(w-text_w)/2:y=1690,"
            f"drawtext=fontfile='{BOLD}':text='{esc(l2)}':fontsize=48:fontcolor=0x9fd0ff:box=1:boxcolor=black@0.55:boxborderw=18:x=(w-text_w)/2:y=1795[v]"
        )
        out = TMP / f"part{n:02d}.mp4"
        if sp == 1:
            af_ = f"[1:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={max(0, dur - 0.15):.2f}:d=0.15[a]"
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(RAW / "screen.mkv"), "-i", str(voice), "-filter_complex", vf + ";" + af_]
        else:  # fast-forward: silent
            cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(RAW / "screen.mkv"),
                "-f",
                "lavfi",
                "-t",
                f"{dur:.2f}",
                "-i",
                "anullsrc=r=48000:cl=mono",
                "-filter_complex",
                vf + ";[1:a]anull[a]",
            ]
        print(f"  part {n}: {a:.1f}-{b:.1f}s x{sp}", flush=True)
        run(
            cmd
            + [
                "-map",
                "[v]",
                "-map",
                "[a]",
                "-t",
                f"{dur:.3f}",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "30",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(out),
            ]
        )
        parts.append(out)

    end = TMP / "end.mp4"
    run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x0c1020:s=1080x1920:d={END}:r=30",
            "-f",
            "lavfi",
            "-t",
            str(END),
            "-i",
            "anullsrc=r=48000:cl=mono",
            "-vf",
            (
                f"drawtext=fontfile='{BOLD}':text='Atlas':fontsize=190:fontcolor=white:x=(w-text_w)/2:y=720,"
                f"drawtext=fontfile='{BOLD}':text='A private AI assistant':fontsize=58:fontcolor=0x9fd0ff:x=(w-text_w)/2:y=960,"
                f"drawtext=fontfile='{BOLD}':text='that runs entirely on my Mac':fontsize=58:fontcolor=0x9fd0ff:x=(w-text_w)/2:y=1040,"
                f"drawtext=fontfile='{BOLD}':text='Built by {esc(NAME)}':fontsize=50:fontcolor=white:x=(w-text_w)/2:y=1230"
            ),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(end),
        ]
    )
    parts.append(end)
    lst = TMP / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    final = OUT / "atlas-status.mp4"
    run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lst),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            str(final),
        ]
    )
    d = float(
        subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(final)], capture_output=True, text=True
        ).stdout
    )
    print(f"done: {final}  ({d:.1f}s, {final.stat().st_size / 1048576:.1f} MB)" + ("   WARNING: over the limit" if d > LIMIT + 0.1 else ""))


if __name__ == "__main__":
    main()
