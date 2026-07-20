# image diff: node (imgdiff.js) just runs odiff, python does the dir logic

import filecmp
import json
import os
import struct

from javascript import globalThis, require

# imgdiff.js sits next to this file; require resolves relative to here.
_js = require("./imgdiff.js")


def compare_images(a, b, diff, **options):
    # byte-equal shortcut, else odiff over the bridge
    try:
        if filecmp.cmp(a, b, shallow=False):
            return {"match": True}
    except OSError:
        pass
    a, b, diff = map(os.path.abspath, (a, b, diff))
    return json.loads(globalThis.JSON.stringify(_js.compareImages(a, b, diff, options)))


def stop():
    _js.stop()


def _pngs(d):
    return [f for f in os.listdir(d) if f.lower().endswith(".png")] if os.path.isdir(d) else []


def _png_size(f):
    # w,h from IHDR, cheap prefilter for move candidates
    try:
        with open(f, "rb") as fh:
            return struct.unpack(">II", fh.read(24)[16:24])
    except (OSError, struct.error):
        return None


def _entry(r, file, diff, from_name=None):
    return {
        "handle": os.path.splitext(file)[0],
        "file": file,
        "moved": from_name is not None,
        "fromFile": from_name,
        "reason": r.get("reason"),
        "diffCount": r.get("diffCount") or 0,
        "diffPercentage": r.get("diffPercentage") or 0,
        "diff": diff if diff and os.path.exists(diff) else None,
    }


def compare_dirs(base_dir, compare_dir, out_dir, move_threshold=5, **options):
    # match by filename (= handle) first, then content-match leftovers so a
    # renumbered-but-same image reports as moved instead of add+remove.
    base_dir, compare_dir, out_dir = map(os.path.abspath, (base_dir, compare_dir, out_dir))
    os.makedirs(out_dir, exist_ok=True)
    out = {"changed": [], "added": [], "removed": [], "same": []}

    base, comp = _pngs(base_dir), _pngs(compare_dir)

    for name in (n for n in base if n in comp):
        diff = os.path.join(out_dir, name)
        r = compare_images(os.path.join(base_dir, name), os.path.join(compare_dir, name), diff, **options)
        if r.get("match"):
            out["same"].append(name)
        else:
            out["changed"].append(_entry(r, name, diff))

    only_comp = [n for n in comp if n not in base]
    sizes = {c: _png_size(os.path.join(compare_dir, c)) for c in only_comp}
    claimed = set()

    for name in (n for n in base if n not in comp):
        size = _png_size(os.path.join(base_dir, name))
        best = None
        for c in only_comp:
            if c in claimed or sizes[c] != size:
                continue
            diff = os.path.join(out_dir, f"moved_{name}")
            r = compare_images(os.path.join(base_dir, name), os.path.join(compare_dir, c), diff, **options)
            pct = 0 if r.get("match") else (r.get("diffPercentage") or 100)
            if best is None or pct < best[0]:
                best = (pct, c, r, diff if pct else None)
            if not pct:
                break  # exact hit, stop shopping
        if best and best[0] <= move_threshold:
            pct, c, r, diff = best
            claimed.add(c)
            out["changed"].append(_entry(r, c, diff, from_name=name))
        else:
            out["removed"].append(name)

    out["added"] = [c for c in only_comp if c not in claimed]
    return out
