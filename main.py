"""Astral Age Sprint — entrypoint.

Copies the pre-rendered keyframes sheet (keyframes.jpg) to the output
directory make.fun's sandbox gives us (MAKEFUN_OUTPUT_DIR, default /output)
and prints the path.

The video itself (video.mp4) was made on the author's own machine by
generate_video.py, which ships in this repository beside this file.
Standard library only.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    src = os.path.join(HERE, "keyframes.jpg")
    if not os.path.isfile(src):
        raise SystemExit(f"missing sheet next to main.py: {src}")
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, out)
    # Verify the copy landed whole before printing the path: the gate
    # refuses a truncated entry.png, and a silent short copy would only
    # show up at grading time.
    if os.path.getsize(out) != os.path.getsize(src):
        raise SystemExit(f"copy incomplete: {out} "
                         f"({os.path.getsize(out)} != {os.path.getsize(src)} bytes)")
    print(out)


if __name__ == "__main__":
    main()
