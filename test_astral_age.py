"""Tests for the Astral Age entry (run BEFORE the build is complete: they must FAIL first).

Run: python3 test_astral_age.py
Checks the kit gates + the standing rules:
  1. video.mp4: 1080x1920, H.264, 30-90 s, has an audio stream, <=100 MiB.
  2. keyframes.jpg: 1004x886, <=1 MiB, and matches video.mp4 (regenerated sheet,
     mean abs pixel diff < 1.0).
  3. main.py honours MAKEFUN_OUTPUT_DIR (real run into a temp dir).
  4. main.py is stdlib-only.
  5. No dotfiles in the output dir main.py writes.
  6. Determinism probe: a 2-second render run twice gives identical bytes.
"""
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ENTRY = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.join(ENTRY, "video.mp4")
SHEET = os.path.join(ENTRY, "keyframes.jpg")
MAIN = os.path.join(ENTRY, "main.py")
GEN = os.path.join(ENTRY, "generate_video.py")

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)) if detail else ""))
    if not ok:
        FAILURES.append(name)


def ffprobe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height",
         "-show_entries", "format=duration,size",
         "-of", "json", path],
        capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_video_gate():
    if not os.path.exists(VIDEO):
        check("video.mp4 exists", False, "missing")
        return
    info = ffprobe(VIDEO)
    streams = info["streams"]
    v = [s for s in streams if s["codec_type"] == "video"]
    a = [s for s in streams if s["codec_type"] == "audio"]
    check("video stream is h264", bool(v) and v[0]["codec_name"] == "h264",
          v[0]["codec_name"] if v else "none")
    check("video is 1080x1920", bool(v) and v[0]["width"] == 1080 and v[0]["height"] == 1920,
          f"{v[0]['width']}x{v[0]['height']}" if v else "none")
    dur = float(info["format"]["duration"])
    check("duration 30-90 s", 30.0 <= dur <= 90.0, f"{dur:.2f} s")
    check("has audio stream", bool(a), "none" if not a else a[0]["codec_name"])
    check("video <= 100 MiB", int(info["format"]["size"]) <= 100 * 1024 * 1024,
          f"{int(info['format']['size']) / 1048576:.1f} MiB")


def test_keyframes_gate():
    if not os.path.exists(SHEET):
        check("keyframes.jpg exists", False, "missing")
        return
    from PIL import Image
    im = Image.open(SHEET)
    check("keyframes.jpg is 1004x886", im.size == (1004, 886), str(im.size))
    check("keyframes.jpg <= 1 MiB", os.path.getsize(SHEET) <= 1048576,
          f"{os.path.getsize(SHEET)} bytes")


def test_keyframes_match_video():
    """Regenerate the sheet from video.mp4 with the kit's exact commands and
    compare pixels (the make.fun team compares by eye; we demand near-identical)."""
    if not os.path.exists(VIDEO) or not os.path.exists(SHEET):
        check("keyframes match video", False, "video or sheet missing")
        return
    from PIL import Image
    import numpy as np
    tmp = tempfile.mkdtemp(prefix="astral-sheet-")
    try:
        dur = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", VIDEO], capture_output=True, text=True,
            check=True).stdout.strip()
        d = float(dur)
        for i in range(8):
            t = (i + 0.5) * d / 8
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", VIDEO,
                 "-frames:v", "1", "-vf",
                 "scale=248:441:force_original_aspect_ratio=decrease,"
                 "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
                 os.path.join(tmp, f"still-{i}.png")],
                check=True)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i",
             os.path.join(tmp, "still-%d.png"), "-vf",
             "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
             os.path.join(tmp, "keyframes.jpg")], check=True)
        a = np.asarray(Image.open(SHEET).convert("RGB"), dtype=float)
        b = np.asarray(Image.open(os.path.join(tmp, "keyframes.jpg")).convert("RGB"),
                       dtype=float)
        diff = float(abs(a - b).mean())
        check("keyframes match video (mean abs diff < 1.0)", diff < 1.0, f"{diff:.3f}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_main_py_output_dir():
    if not os.path.exists(MAIN) or not os.path.exists(SHEET):
        check("main.py honours MAKEFUN_OUTPUT_DIR", False, "main.py or sheet missing")
        return
    tmp = tempfile.mkdtemp(prefix="astral-out-")
    try:
        env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
        r = subprocess.run([sys.executable, MAIN], capture_output=True, text=True,
                           env=env, cwd=ENTRY)
        check("main.py exits 0", r.returncode == 0, r.stderr.strip()[-300:])
        out = os.path.join(tmp, "entry.png")
        check("entry.png lands in MAKEFUN_OUTPUT_DIR", os.path.exists(out))
        if os.path.exists(out):
            h1 = hashlib.sha256(open(out, "rb").read()).hexdigest()
            h2 = hashlib.sha256(open(SHEET, "rb").read()).hexdigest()
            check("entry.png is the sheet", h1 == h2)
        printed = r.stdout.strip()
        check("main.py prints the output path", printed == out, printed)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_main_py_stdlib_only():
    if not os.path.exists(MAIN):
        check("main.py stdlib-only", False, "missing")
        return
    tree = ast.parse(open(MAIN).read())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    std = sys.stdlib_module_names
    bad = sorted(m for m in mods if m not in std)
    check("main.py stdlib-only", not bad, f"non-stdlib: {bad}")


def test_no_dotfiles_in_output():
    if not os.path.exists(MAIN) or not os.path.exists(SHEET):
        check("no dotfiles in output", False, "main.py or sheet missing")
        return
    tmp = tempfile.mkdtemp(prefix="astral-out-")
    try:
        env = dict(os.environ, MAKEFUN_OUTPUT_DIR=tmp)
        subprocess.run([sys.executable, MAIN], capture_output=True, text=True,
                       env=env, cwd=ENTRY, check=True)
        dots = [f for f in os.listdir(tmp) if f.startswith(".")]
        check("no dotfiles in output", not dots, str(dots))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_determinism_probe():
    """2-second probe render twice; bytes must be identical (fixed metadata,
    single-thread x264). Proves the pipeline is deterministic before the
    expensive full render."""
    if not os.path.exists(GEN):
        check("determinism probe (2 s x2 identical)", False, "generator missing")
        return
    tmp = tempfile.mkdtemp(prefix="astral-det-")
    try:
        hashes = []
        for tag in ("a", "b"):
            out = os.path.join(tmp, f"probe-{tag}.mp4")
            r = subprocess.run(
                [sys.executable, GEN, "--probe", "--seconds", "2",
                 "--out", out],
                capture_output=True, text=True, cwd=ENTRY)
            if r.returncode != 0:
                check("determinism probe (2 s x2 identical)", False,
                      r.stderr.strip()[-300:])
                return
            hashes.append(hashlib.sha256(open(out, "rb").read()).hexdigest())
        check("determinism probe (2 s x2 identical)", hashes[0] == hashes[1],
              f"{hashes[0][:12]} vs {hashes[1][:12]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    test_video_gate()
    test_keyframes_gate()
    test_keyframes_match_video()
    test_main_py_output_dir()
    test_main_py_stdlib_only()
    test_no_dotfiles_in_output()
    test_determinism_probe()
    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURES: {', '.join(FAILURES)}")
        sys.exit(1)
    print("ALL CHECKS PASSED")
