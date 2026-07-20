import argparse
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog

import patch
import normalize

DEFAULT_NEBULA = os.path.join(
    os.path.dirname(__file__), "NebulaFD", "build", "Nebula.exe"
)


def select_file(title="MFA file", filetypes=None):
    #tk folder dialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    file_path = filedialog.askopenfilename(
        title=title,
        filetypes=filetypes or [("MFA files", "*.mfa"), ("All files", "*.*")]
    )
    root.destroy()
    return file_path


def select_directory(title="Output directory"):
    # tk folder dialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    dir_path = filedialog.askdirectory(title=title)
    root.destroy()
    return dir_path


def _nebula(exe, *args):
    # run nebula command
    result = subprocess.run([exe, *args], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"nebula {args[0]} failed ({result.returncode}):\n{result.stderr}")
    return result.stdout


def dump(exe, mfa, out_dir):
    # dump an mfas model.json and images
    os.makedirs(out_dir, exist_ok=True)
    mfa = os.path.abspath(mfa)
    model_path = os.path.abspath(os.path.join(out_dir, "model.json"))
    image_dir = os.path.abspath(os.path.join(out_dir, "images"))
    _nebula(exe, "--dump-model", mfa, model_path)
    _nebula(exe, "--dump-images", mfa, image_dir)
    return model_path, image_dir


def logic_diff(old_model_path, new_model_path):
    #normalize a diff
    old = normalize.clean(patch.load(old_model_path))
    new = normalize.clean(patch.load(new_model_path))
    return patch.diff(old, new)


def image_diff(old_dir, new_dir, out_dir):
    #imgdiff
    import imgdiff

    try:
        return imgdiff.compare_dirs(old_dir, new_dir, out_dir)
    finally:
        imgdiff.stop()


def compare(old_mfa, new_mfa, work_dir, nebula=None):
    #logic
    nebula = nebula or NEBULA
    old_model, old_images = dump(nebula, old_mfa, os.path.join(work_dir, "old"))
    new_model, new_images = dump(nebula, new_mfa, os.path.join(work_dir, "new"))

    logic = logic_diff(old_model, new_model)
    patch.save(logic, os.path.join(work_dir, "patch.json"))

    images = image_diff(old_images, new_images, os.path.join(work_dir, "image_diff"))
    return logic, images


def print_summary(logic, images):
    print("\nlogic\n")
    print(f"  {len(logic['up'])} upsert(s), {len(logic['rem'])} remove(s)")
    for item in logic["up"][:20]:
        print(f"    ~ {item['_collection']}: {item['_key']}")
    for key in logic["rem"][:20]:
        print(f"    - {key}")

    print("\nimages\n")
    print(
        f"  {len(images['same'])} same, {len(images['changed'])} changed, "
        f"{len(images['added'])} added, {len(images['removed'])} removed"
    )
    for c in sorted(images["changed"], key=lambda x: -x["diffPercentage"])[:20]:
        moved = f" (moved from {c['fromFile']})" if c.get("moved") else ""
        print(f"    ~ {c['file']}{moved}  {c['diffPercentage']:.2f}%  -> {c['diff']}")
    for name in images["added"][:20]:
        print(f"    + {name}")
    for name in images["removed"][:20]:
        print(f"    - {name}")


NEBULA = os.environ.get("NEBULA_EXE", DEFAULT_NEBULA)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare two MFAs")
    parser.add_argument("old_mfa", nargs="?", help="old MFA file")
    parser.add_argument("new_mfa", nargs="?", help="new MFA file")
    parser.add_argument("-o", "--out", help="keep work dir here")
    parser.add_argument("--nebula", help="path to Nebula.exe")
    args = parser.parse_args()

    nebula = args.nebula or NEBULA
    if not os.path.exists(nebula):
        sys.exit(f"Nebula.exe not found: {nebula}")

    # if files not provided as args, use file dialog
    old_mfa = args.old_mfa
    new_mfa = args.new_mfa
    
    if not old_mfa:
        print("select the old MFA file")
        old_mfa = select_file("select old MFA file")
        if not old_mfa:
            sys.exit("no file selected")
    
    if not new_mfa:
        print("select the new MFA file")
        new_mfa = select_file("select new MFA file")
        if not new_mfa:
            sys.exit("no file selected")
    
    #if no output dir, prompt
    work = args.out
    if not work:
        print("select output directory (or Cancel for temp dir)")
        work = select_directory("select output directory")
        if not work:
            work = tempfile.mkdtemp(prefix="meltdown_")
            print(f"using temp directory: {work}")

    os.makedirs(work, exist_ok=True)

    logic, images = compare(old_mfa, new_mfa, work, nebula)
    print_summary(logic, images)
    print(f"\nwork dir: {work}")