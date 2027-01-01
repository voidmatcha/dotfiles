"""Decode a final cut and flag flat frames and long holds for visual review."""
import argparse
import json
import subprocess as sp
from fractions import Fraction
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("video", type=Path)
parser.add_argument("seconds", type=float)
parser.add_argument("fps", type=Fraction)
parser.add_argument("size", help="WIDTHxHEIGHT")
parser.add_argument("audio", choices=["sound", "silent"])
args = parser.parse_args()
file = str(args.video.resolve())
streams = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", file]))["streams"]
video = next(s for s in streams if s["codec_type"] == "video")
audio = [s for s in streams if s["codec_type"] == "audio"]
errors = []
if f"{video['width']}x{video['height']}" != args.size:
    errors.append("dimensions")
if abs(float(Fraction(video["avg_frame_rate"]) - args.fps)) > .01:
    errors.append("fps")
if abs(float(video["duration"]) - args.seconds) > 1 / args.fps:
    errors.append("duration")
if bool(audio) != (args.audio == "sound"):
    errors.append("audio presence")
if audio:
    log = sp.run(["ffmpeg", "-nostdin", "-v", "info", "-xerror", "-i", file, "-map", "0:a:0",
                  "-af", "volumedetect", "-f", "null", "-"], check=True, stderr=sp.PIPE, text=True).stderr
    peak = float(log.split("max_volume: ")[-1].split()[0])
    print("peak dB", peak)
    if peak <= -90:
        errors.append("silent audio track")
    if abs(float(audio[0].get("duration", args.seconds)) - args.seconds) > .15:
        errors.append("audio length")
cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", file, "-map", "0:v:0",
       "-vf", "scale=96:54,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
previous = None
count = flat = repeat = 0
review = []
with sp.Popen(cmd, stdout=sp.PIPE) as proc:
    while frame := proc.stdout.read(96 * 54):
        if len(frame) != 96 * 54:
            errors.append("truncated frame")
            break
        repeat = repeat + 1 if frame == previous else 0
        previous = frame
        if max(frame) - min(frame) < 10:
            flat += 1
            if len(review) < 20:
                review.append(count)
        if repeat == round(args.fps * 2):
            print("Review hold ending at frame", count)
        count += 1
if proc.returncode or not count or count != round(args.seconds * args.fps):
    errors.append("decoded frame count")
if flat == count:
    errors.append("all frames flat")
print("decoded", count, "flat", flat, "review frames", review)
if errors:
    raise SystemExit("Failed: " + ", ".join(errors))
