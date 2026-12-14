#!/usr/bin/env python3
"""Record a shareable demo video of Atlas (macOS, needs ffmpeg + Screen Recording permission for the app running this).

What it does, in order:
  1. stops any running Atlas, launches one in demo mode (it plays app/scripts/demo-scenario.json by itself)
  2. hides your other apps (hidden, not quit) so your private windows are not in the video; restores them afterwards
  3. records the screen, captures Atlas's own voice from the app, and logs a timeline
  4. builds demo/atlas-demo.mp4: captions, Atlas's voice, menu bar and Dock painted out, notification corner blurred
     (the app puts a plain backdrop over the desktop while recording)
The unblurred recording stays in demo/raw/ on this machine; do not share that one.
"""

import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "app"
OUT = ROOT / "demo"
RAW = OUT / "raw"
ELECTRON = APP / "node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
FONT = next((f for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc") if os.path.exists(f)), None)


def osa(script, *args, timeout=20):
    return subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=timeout)


def visible_apps():
    r = osa('tell application "System Events" to get name of every process whose visible is true and background only is false')
    return [n.strip() for n in r.stdout.split(",") if n.strip()]


def set_visible(name, vis):
    osa(
        'on run argv\n tell application "System Events" to set visible of process (item 1 of argv) to %s\nend run'
        % ("true" if vis else "false"),
        name,
    )


def pick_digit():
    """A digit that is NOT already on Calculator's display, so the click visibly changes something."""
    sys.path.insert(0, str(ROOT / "backend"))
    from companion.actions import screen as sa

    subprocess.run(["open", "-a", "Calculator"])
    time.sleep(2.5)
    shown = "".join(e["value"] for e in sa.ax_elements("Calculator") if e["role"] == "statictext")
    osa('tell application "Calculator" to quit')
    time.sleep(1)
    return next((d for d in "6428135790" if d not in shown), "6")


def main():
    for tool in ("ffmpeg", "ffprobe"):
        if subprocess.run(["which", tool], capture_output=True).returncode:
            sys.exit(f"{tool} not found (brew install ffmpeg)")
    if OUT.exists():
        subprocess.run(["rm", "-rf", str(RAW)])
    RAW.mkdir(parents=True, exist_ok=True)
    digit = pick_digit()
    print("calculator digit:", digit, flush=True)

    subprocess.run(["pkill", "-f", "desk-companion/app/node_modules/electron"])
    subprocess.run(["pkill", "-f", "python server.py"])
    time.sleep(3)
    env = dict(
        os.environ, COMPANION_DEMO_DIR=str(RAW), COMPANION_DEMO_SCENARIO=str(APP / "scripts/demo-scenario.json"), COMPANION_DEMO_DIGIT=digit
    )
    atlas = subprocess.Popen([str(ELECTRON), str(APP)], env=env, cwd=str(APP), stdout=open(RAW / "app.log", "w"), stderr=subprocess.STDOUT)
    ffm = None
    before = []
    try:
        for _ in range(240):  # backend warm-up + window ready
            if (RAW / "ready.json").exists():
                break
            time.sleep(0.5)
        else:
            sys.exit("Atlas did not become ready")
        geo = json.loads((RAW / "ready.json").read_text())
        before = [a for a in visible_apps() if a not in ("Electron", "Finder")]
        for a in before:
            set_visible(a, False)  # hide private windows (restored in `finally`)
        time.sleep(1.5)
        import Quartz  # park the real cursor on Atlas so it has to travel to the Calculator

        w = geo["window"]
        Quartz.CGWarpMouseCursorPosition(Quartz.CGPointMake(w["x"] + 300, w["y"] + 150))
        time.sleep(0.4)
        ffm = subprocess.Popen(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-f",
                "avfoundation",
                "-framerate",
                "30",
                "-capture_cursor",
                "1",
                "-i",
                "1:none",
                "-vf",
                f"scale={geo['display']['width']}:-2",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-flush_packets",
                "1",
                str(RAW / "screen.mkv"),
            ],
            stdin=subprocess.PIPE,
            stderr=open(RAW / "ffmpeg.log", "w"),
        )
        shot = RAW / "screen.mkv"  # first frames land -> that moment is video time 0
        for _ in range(100):
            if shot.exists() and shot.stat().st_size > 40000:
                break
            time.sleep(0.05)
        (RAW / "rec_start.txt").write_text(str(time.time() * 1000 - 250))  # minus encoder latency
        time.sleep(3)
        (RAW / "go").write_text("1")
        print("recording...", flush=True)
        for _ in range(900):
            if (RAW / "done").exists():
                break
            time.sleep(0.5)
        time.sleep(1.5)
    finally:
        if ffm:
            ffm.stdin.write(b"q")
            ffm.stdin.flush()
            try:
                ffm.wait(timeout=20)
            except subprocess.TimeoutExpired:
                ffm.send_signal(signal.SIGINT)
                ffm.wait(timeout=20)
        for a in before:
            set_visible(a, True)  # give the user their windows back
        osa('tell application "Calculator" to quit')
        osa('tell application "Reminders" to delete (every reminder whose name contains "review the demo")')  # the demo's own reminder
        atlas.terminate()
        subprocess.run(["pkill", "-f", "python server.py"])
    build(geo)


def calibrate(raw, geo, ev):
    """Find the two white sync flashes in the video; each ties a logged clock time to an exact frame. Returns epoch-ms of video time 0."""
    w = geo["window"]
    r = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(raw),
            "-vf",
            f"crop={w['width']}:{w['height']}:{w['x']}:{w['y']},signalstats,metadata=mode=print:key=lavfi.signalstats.YAVG:file=-",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    frames, t = [], None
    for line in r.stdout.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
        m = re.search(r"YAVG=([\d.]+)", line)
        if m and t is not None:
            frames.append((t, float(m.group(1))))
            t = None
    onsets, prev = [], 0.0
    for t, y in frames:
        if y >= 225 and prev < 190:
            onsets.append(t)
        prev = y
    logged = [e["t"] for e in ev if e["type"] == "flash"]
    if len(onsets) >= 2 and len(logged) >= 2:
        a, b = logged[0] - onsets[0] * 1000, logged[-1] - onsets[-1] * 1000
        print(
            f"sync: start flash at video {onsets[0]:.3f}s, end flash at {onsets[-1]:.3f}s; clock agreement between the two = {abs(a - b):.0f} ms",
            flush=True,
        )
        return (a + b) / 2, True
    print("warning: sync flashes not found; falling back to an estimated start (lip-sync may be off by ~0.25 s)", flush=True)
    return float((RAW / "rec_start.txt").read_text()), False


def timing(geo):
    """Everything a video builder needs: clock calibration, event list, and a function mapping log times to video times."""
    ev = [json.loads(line) for line in (RAW / "timeline.jsonl").read_text().splitlines() if line.strip()]
    t0, ok = calibrate(RAW / "screen.mkv", geo, ev)
    next(e["t"] for e in ev if e["type"] == "start")
    return ev, t0, (lambda ms: (ms - t0) / 1000), ok


def build(geo):
    raw = RAW / "screen.mkv"
    ev, t0, r0, _ok = timing(geo)
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(raw)], capture_output=True, text=True
    )
    dur = float(json.loads(pr.stdout)["format"]["duration"])
    X = r0(next(e["t"] for e in ev if e["type"] == "start")) - 0.3  # the video begins just before the first caption, after the sync flash

    def rel(ms):
        return max(0.0, r0(ms) - X)

    W, H = geo["display"]["width"], geo["display"]["height"]
    menu = geo["work"]["y"]
    dock_y = geo["work"]["y"] + geo["work"]["height"]
    dock_h = max(0, H - dock_y)
    caps = [(rel(e["t"]), e["text"]) for e in ev if e["type"] == "caption"]
    end = rel(next(e["t"] for e in ev if e["type"] == "end")) + 1.2 if any(e["type"] == "end" for e in ev) else dur - X
    parts, cur = [f"[0:v]trim=start={X:.3f},setpts=PTS-STARTPTS[vt]"], "[vt]"
    # paint out the menu bar and Dock (the demo's backdrop window already covers the desktop) and blur the notification corner
    bx, bw, bh = int(W * 0.62), W - int(W * 0.62), 150
    boxes = f"drawbox=x=0:y=0:w={W}:h={menu}:color=black:t=fill"
    if dock_h:
        boxes += f",drawbox=x=0:y={dock_y}:w={W}:h={dock_h}:color=black:t=fill"
    parts.append(f"{cur}{boxes},split=2[a0][a1];[a1]crop={bw}:{bh}:{bx}:{menu},boxblur=22:3[nb];[a0][nb]overlay={bx}:{menu}[v1]")
    cur = "[v1]"

    def esc(s):
        return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")

    dts = []
    for i, (t, text) in enumerate(caps):
        t_end = caps[i + 1][0] if i + 1 < len(caps) else end
        dts.append(
            f"drawtext=fontfile='{FONT}':text='{esc(text)}':fontsize=30:fontcolor=white:box=1:boxcolor=black@0.62:boxborderw=14:"
            f"x=(w-text_w)/2:y={menu + 24}:enable='between(t,{t:.2f},{t_end:.2f})'"
        )
    parts.append(f"{cur}{','.join(dts) if dts else 'null'}[vout]")
    # Atlas's voice, placed where it was spoken
    wavs = sorted(RAW.glob("audio_*.wav"))
    ins = []
    af = []
    for i, w in enumerate(wavs, start=1):
        ms = int(r0(int(w.stem.split("_")[1])) * 1000 - X * 1000) + int(os.environ.get("DEMO_AUDIO_OFFSET_MS", "0"))
        if ms < 0:
            continue
        ins += ["-i", str(w)]
        af.append(f"[{i}:a]adelay={ms}|{ms}[s{i}]")
    n_a = len(af)
    if n_a:
        parts += af
        parts.append(
            "".join(f"[s{i}]" for i in range(1, len(wavs) + 1) if f"[{i}:a]" in "".join(af))
            + f"amix=inputs={n_a}:normalize=0:dropout_transition=0,volume=1.6[aout]"
        )
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), *ins, "-filter_complex", ";".join(parts), "-map", "[vout]"]
    cmd += (["-map", "[aout]", "-c:a", "aac", "-b:a", "160k"] if n_a else []) + [
        "-t",
        f"{end:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "22",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(OUT / "atlas-demo.mp4"),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + r.stderr[-1500:])
    print(f"done: {OUT / 'atlas-demo.mp4'}  ({end:.0f}s, {n_a} voice clips)")


if __name__ == "__main__":
    if "--rebuild" in sys.argv:
        build(json.loads((RAW / "ready.json").read_text()))
    else:
        main()
