"""Quote montage (2026-12-11, Adriaan's reference: pinkydinkygo): many short cinematic clips in a window in the middle
of a black 9:16 frame, ONE quote under it the whole video, no story. Intro: clips flash on the beat with black between;
from the drop on: a new clip on every beat; the last beats go black so only the quote stays. No audio in the file:
Adriaan puts the song on it in TikTok.

Usage:  python3 toolkit/quote_montage.py SPEC.json OUT.mp4
Spec:
  quote   the text under the window ("\\n" forces a line break)
  sound   beat map from toolkit/beatmap.py (path to the json): grid, drop_beat, duration
  clips   list of clip files (from clips/ or an absolute path); used in order, one per flash / beat
  length  seconds (default: the sound's duration)
  flash   how long an intro flash stays visible in seconds (default .45)
  every   intro: flash on every n-th beat (default 1); drop: new clip every n beats ("drop_every", default 1)
  end_black  beats of black at the end with only the quote (default 2)
  window  "4:3" (default) or "16:9"; win_y top of the window (default 440); sat colour 0..1 (default .85)
"""
import json, os, subprocess, sys, tempfile, textwrap
from PIL import Image, ImageDraw, ImageFont

TK = os.path.dirname(os.path.abspath(__file__)); LC = os.path.dirname(TK)
W, H, FPS = 1080, 1920, 30
FONT = os.path.join(TK, "fonts", "Inter-SemiBold.otf")

def clip_path(c):
    return c if os.path.isabs(c) else os.path.join(LC, "clips", c)

def quote_png(q, y0, path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 50)
    lines = []
    for part in q.split("\n"): lines += textwrap.wrap(part, 30) or [""]
    y = y0
    for ln in lines:
        w = d.textlength(ln, font=f); d.text(((W - w) / 2, y), ln, font=f, fill=(255, 255, 255, 240)); y += 66
    im.save(path)

def main():
    spec = json.load(open(sys.argv[1])); out = sys.argv[2]
    snd = json.load(open(spec["sound"])); grid = snd["grid"]; drop = snd["drop_beat"]
    LEN = float(spec.get("length", snd["duration"]))
    ww, wh = (W, W * 3 // 4) if spec.get("window", "4:3") == "4:3" else (W, W * 9 // 16)
    wy = spec.get("win_y", 440); sat = spec.get("sat", .85); flash = spec.get("flash", .45)
    beats = [b for b in grid if b < LEN]
    endb = len(beats) - spec.get("end_black", 2)
    # segments: (start, dur, clip or None)
    segs = []; clips = list(spec["clips"]); ci = 0
    for i, b in enumerate(beats):
        if i >= endb: break
        nxt = beats[i + 1] if i + 1 < len(beats) else LEN
        if i < drop:
            if i % spec.get("every", 1) == 0:
                segs.append((b, min(flash, nxt - b), clips[ci % len(clips)])); ci += 1
        elif (i - drop) % spec.get("drop_every", 1) == 0:
            j = min(i + spec.get("drop_every", 1), endb); e = beats[j] if j < len(beats) else LEN
            segs.append((b, e - b, clips[ci % len(clips)])); ci += 1
    tmp = tempfile.mkdtemp(); parts = []; t = 0.0
    def black(d):
        p = os.path.join(tmp, f"{len(parts):03d}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={ww}x{wh}:r={FPS}", "-t", f"{d:.3f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", p], check=True)
        parts.append(p)
    for (s, d, c) in segs:
        if s - t > 0.02: black(s - t)
        p = os.path.join(tmp, f"{len(parts):03d}.mp4")
        vf = (f"scale={ww}:{wh}:force_original_aspect_ratio=increase,crop={ww}:{wh},fps={FPS},"
              f"eq=saturation={sat}:contrast=1.06,trim=duration={d:.3f},setpts=PTS-STARTPTS")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", clip_path(c), "-an", "-vf", vf, "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", p], check=True)
        parts.append(p); t = s + d
    if LEN - t > 0.02: black(LEN - t)
    lst = os.path.join(tmp, "l.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    win = os.path.join(tmp, "win.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", win], check=True)
    qp = os.path.join(tmp, "q.png"); quote_png(spec["quote"], wy + wh + 50, qp)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={FPS}:d={LEN}", "-i", win,
                    "-i", qp, "-filter_complex", f"[0][1]overlay=0:{wy}:shortest=0[a];[a][2]overlay=0:0",
                    "-t", f"{LEN}", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", out], check=True)
    print("done", out, f"{len(segs)} clips")

if __name__ == "__main__":
    main()
