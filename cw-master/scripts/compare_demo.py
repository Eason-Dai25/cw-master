"""Compare authorized local MP4/MOV pictures only. No audio, downloads or output files.

Times are seconds. Use a trusted local FFmpeg. Exit 0 = sampled, 1 = incomplete,
2 = error. Similarities describe aligned grayscale samples only.
"""
import argparse
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


PIXELS = 64 * 36


def local(value):
    raw = str(value).replace("\\", "/")
    tail = raw[2:] if re.match(r"^[A-Za-z]:/", raw) else raw
    if raw.startswith("//") or ":" in tail or "\0" in raw or ".." in Path(raw).parts:
        raise ValueError("Use a local file without URLs, shares, streams or '..'.")
    path = Path(value).absolute()
    if os.name == "nt":
        import ctypes
        if path.drive.startswith("\\") or ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 6):
            raise ValueError("Use a local drive.")
        for part in path.parts[1:]:
            if (part.endswith((" ", ".")) or
                    re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³]",
                                 part.split(".", 1)[0].rstrip().upper())):
                raise ValueError("Reserved or ambiguous Windows path.")
    for item in (*reversed(path.parents), path):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Links and junctions are unsupported.")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Expected a regular file.")
    return path


def executable(given):
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    if given:
        if not Path(given).is_absolute() or (os.name == "nt" and Path(given).suffix.lower() != ".exe"):
            raise ValueError("Supply the absolute path of a trusted FFmpeg executable.")
        return local(given)
    for folder in os.get_exec_path():
        if Path(folder).is_absolute() and Path(folder) != Path.cwd():
            try:
                candidate = local(Path(folder) / name)
                if os.access(candidate, os.X_OK):
                    return candidate
            except (ValueError, OSError):
                continue
    raise ValueError("No local FFmpeg found. Supply --ffmpeg with a trusted absolute path.")


def movie(value):
    """Check ISO BMFF box boundaries and require self-contained data references."""
    path = local(value)
    if path.suffix.lower() not in (".mp4", ".mov"):
        raise ValueError("Only ordinary MP4/MOV files are supported.")
    budget = 20000
    seen = set()

    def walk(begin, end, parent=b"", depth=0):
        nonlocal budget
        pos = begin
        while pos < end:
            budget -= 1
            if budget < 0 or end - pos < 8:
                raise ValueError("Invalid or overly complex movie.")
            f.seek(pos)
            size = int.from_bytes(f.read(4), "big")
            kind = f.read(4)
            if size == 1:
                size = int.from_bytes(f.read(8), "big")
            stop = pos + size if size else end
            if not f.tell() <= stop <= end or kind in (b"cmov", b"rmra"):
                raise ValueError("Malformed, compressed or reference movie.")
            if parent == b"dref":
                if kind not in (b"url ", b"alis") or stop - f.tell() != 4 or f.read(4) != b"\0\0\0\1":
                    raise ValueError("External or unsupported media reference.")
                seen.add(b"local")
            elif kind == b"dref":
                if stop - f.tell() != 20 or f.read(8) != b"\0" * 7 + b"\1":
                    raise ValueError("Expected one self-contained media reference.")
                walk(f.tell(), stop, kind)
            elif kind in (b"moov", b"trak", b"mdia", b"minf", b"dinf"):
                if kind == b"moov" and not parent:
                    seen.add(kind)
                if kind == parent or depth >= 5:
                    raise ValueError("Unsupported movie box nesting.")
                walk(f.tell(), stop, kind, depth + 1)
            elif kind == b"mdat" and not parent:
                seen.add(kind)
            pos = stop

    with path.open("rb") as f:
        walk(0, os.fstat(f.fileno()).st_size)
    if seen != {b"moov", b"mdat", b"local"}:
        raise ValueError("Expected self-contained MP4/MOV media.")
    return path


def crop_filter(value):
    if not value:
        return ""
    if not re.fullmatch(r"[0-9]{1,5}(:[0-9]{1,5}){3}", value):
        raise ValueError("Crop must be w:h:x:y in pixels.")
    w, h, x, y = map(int, value.split(":"))
    if not w or not h or max(w + x, h + y) > 32768:
        raise ValueError("Invalid crop dimensions.")
    # FFmpeg otherwise silently clamps an out-of-frame origin.
    return f"crop=w='if(gte(iw,{w+x})*gte(ih,{h+y}),{w},iw+1)':h={h}:x={x}:y={y}:exact=1,"


def sample(ffmpeg, path, start, crop, fps, count):
    vf = f"fps={fps}:start_time=0:round=up,{crop}scale=64:36:flags=area,format=gray"
    cmd = [str(ffmpeg), "-nostdin", "-loglevel", "error", "-xerror", "-filter_threads", "1",
           "-max_alloc", "134217728", "-max_pixels", "16777216", "-threads", "1",
           "-protocol_whitelist", "file", "-enable_drefs", "0", "-use_absolute_path", "0",
           "-f", "mov", "-ss", f"{start:.6f}", "-i", str(path), "-map", "0:V:0",
           "-an", "-sn", "-dn", "-vf", vf, "-frames:v", str(count), "-threads", "1",
           "-f", "rawvideo", "pipe:1"]
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=45, cwd=ffmpeg.parent,
                          env={k: v for k, v in os.environ.items() if k.upper() != "FFREPORT"})
    data = proc.stdout
    if proc.returncode or len(data) % PIXELS or len(data) > count * PIXELS:
        raise ValueError("FFmpeg failed. Check the video stream, crop and local decoder.")
    return [data[i:i + PIXELS] for i in range(0, len(data), PIXELS)]


def compare(a, b, fps, start_a, start_b, count):
    n = min(len(a), len(b))
    result = dict(status="ok" if n == count and n >= 2 else "insufficient",
                  requested=count, frames_a=len(a), frames_b=len(b), paired=n, fps=fps,
                  start_a=start_a, start_b=start_b, frame_similarity=None, motion_similarity=None,
                  change_a=None, change_b=None, peak_offset_s=None, events=[])
    if not n:
        return result
    size = len(a[0])
    total = 0
    rows = []
    for i in range(n):
        diff = sum(abs(x - y) for x, y in zip(a[i], b[i]))
        total += diff
        if i:
            da = db = gap = 0
            for x, y, u, v in zip(a[i], a[i-1], b[i], b[i-1]):
                dx, dy = x - y, u - v
                da += abs(dx)
                db += abs(dy)
                gap += abs(dx - dy)
            rows.append((i, da, db, gap, diff))
    result["frame_similarity"] = round(1 - total / (n * size * 255), 6)
    if not rows:
        return result
    ma, mb, gap = (sum(row[k] for row in rows) for k in (1, 2, 3))
    for key, val in (("change_a", ma), ("change_b", mb)):
        result[key] = round(val / (size * len(rows)), 6)
    # Signed temporal differences. Mutually static pixels add no weight.
    if ma + mb:
        result["motion_similarity"] = round(1 - gap / (ma + mb), 6)
    if ma and mb:
        peaks = [max(rows, key=lambda r: r[k])[0] for k in (1, 2)]
        result["peak_offset_s"] = round((peaks[1] - peaks[0]) / fps, 6)
    for i, da, db, err, diff in sorted(rows, key=lambda r: -(r[1] + r[2]))[:4]:
        if da + db:
            result["events"].append(dict(a_s=round(start_a + i / fps, 6), b_s=round(start_b + i / fps, 6),
                                         change_a=round(da / size, 4), change_b=round(db / size, 4),
                                         delta_mae=round(err / size, 4), frame_mae=round(diff / size, 4)))
    return result


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main(argv=None):
    p = Parser(description=__doc__, allow_abbrev=False)
    p.add_argument("a")
    p.add_argument("b")
    for suffix in ("a", "b"):
        p.add_argument("--start-" + suffix, type=float, default=0, help="start in seconds (0-86400)")
        p.add_argument("--crop-" + suffix, type=crop_filter, default="", help="pixel crop w:h:x:y")
    p.add_argument("--duration", required=True, type=float, help="seconds, >0 and <=120")
    p.add_argument("--fps", type=int, default=4, help="samples per second (1-12, default 4)")
    p.add_argument("--ffmpeg", help="absolute path to trusted local FFmpeg (default: PATH)")
    try:
        args = p.parse_args(argv)
        if not (0 <= args.start_a <= 86400 and 0 <= args.start_b <= 86400
                and 0 < args.duration <= 120 and 1 <= args.fps <= 12):
            raise ValueError("Time or sampling rate out of range. See -h.")
        count = math.ceil(args.duration * args.fps)
        a, b = movie(args.a), movie(args.b)
        ff = executable(args.ffmpeg)
        left = sample(ff, a, args.start_a, args.crop_a, args.fps, count)
        right = sample(ff, b, args.start_b, args.crop_b, args.fps, count)
        out = compare(left, right, args.fps, args.start_a, args.start_b, count)
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        out = dict(status="error", error="FFmpeg timeout." if isinstance(e, subprocess.TimeoutExpired) else str(e))
    print(json.dumps(out, separators=(",", ":"), allow_nan=False))
    return {"ok": 0, "insufficient": 1, "error": 2}[out["status"]]


if __name__ == "__main__":
    sys.exit(main())
