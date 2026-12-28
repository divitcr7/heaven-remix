"""The `heaven` command."""

import argparse
import json
import os
import re
import sys
import time

from . import __version__


def _chart(work, name):
    path = os.path.join(work, name, "chart.json")
    if not os.path.exists(path):
        raise SystemExit(f"'{name}' has not been listened to yet. Run: heaven listen <the file> --name {name}")
    with open(path) as f:
        return json.load(f)


def _short_name(path):
    words = re.findall(r"[a-z0-9]+", os.path.splitext(os.path.basename(path))[0].lower())
    return "_".join(words[:3]) or "song"


def do_doctor(args):
    import importlib.util
    import shutil

    ok = sys.version_info >= (3, 10)
    print(f"{'ok  ' if ok else 'NO  '} Python {sys.version.split()[0]}")
    for module in ("numpy", "scipy", "librosa", "pedalboard", "soundfile", "pyloudnorm", "yaml"):
        found = importlib.util.find_spec(module) is not None
        ok &= found
        print(f"{'ok  ' if found else 'NO  '} {module}")
    if importlib.util.find_spec("demucs") and importlib.util.find_spec("torch"):
        from .separate import device

        print(f"ok   demucs, on {device()}")
    else:
        ok = False
        print("NO   demucs. Splitting songs needs it: pip install 'heaven-remix[listen]'")
    print("ok   m4a encoder" if shutil.which("afconvert") or shutil.which("ffmpeg") else "--   no m4a encoder. Remixes will be WAV and FLAC only. ffmpeg adds M4A.")
    print("\nReady." if ok else "\nFix the lines marked NO first.")
    return 0 if ok else 1


def do_listen(args):
    from .listen import describe, listen

    name = args.name or _short_name(args.song)
    if not os.path.exists(args.song):
        raise SystemExit(f"There is no file at {args.song}")
    print(describe(listen(args.song, name, args.work, args.bpm, args.bar_at)))


def do_map(args):
    from .listen import describe

    print(describe(_chart(args.work, args.name), args.every))


def do_hum(args):
    from .listen import hum

    for beat, notes in hum(os.path.join(args.work, args.name), _chart(args.work, args.name), args.bar, args.bars):
        print(f"bar {args.bar + int(beat // 4):3d} beat {beat % 4 + 1:3.1f}   " + "   ".join(f"{n:4} {'#' * round(v * 12):12}" for n, v in notes))


def do_plan(args):
    from .plan import draft

    if os.path.exists(args.out) and not args.force:
        raise SystemExit(f"{args.out} already exists. Pick another name with -o, or add --force to replace it.")
    text = draft(_chart(args.work, args.first), _chart(args.work, args.second), _chart(args.work, args.weave) if args.weave else None, args.full, args.bars, args.title)
    if args.work != "work":
        text = f"work: {args.work}\n" + text
    with open(args.out, "w") as f:
        f.write(text)
    print(f"Wrote {args.out}. Read it, change it, then run: heaven make {args.out}")


def _outline(story):
    from .listen import clock

    print(f"{story.title}, {clock(story.length)}")
    for scene in story.scenes:
        print(f"  {clock(scene.start):>7}  {scene.name:16} {scene.bars:5.1f} bars  {', '.join(l['kind'] for l in scene.layers)}")


def do_make(args):
    from .check import check
    from .master import master_all
    from .render import render
    from .story import load

    started = time.time()
    story = load(args.story, args.work)
    _outline(story)
    if args.outline:
        return 0
    if not args.master_only:
        print("rendering")
        render(story, args.jobs)
    print("mastering")
    versions = ["loud", "360"] if args.version == "both" else [args.version]
    master_all(story, versions, args.out)
    print("checking")
    report = check(story, longest=args.longest * 60)
    print(f"done in {time.time() - started:.0f} s")
    return 1 if report.failed else 0


def do_check(args):
    from .check import check
    from .story import load

    return 1 if check(load(args.story, args.work), longest=args.longest * 60).failed else 0


def do_demo(args):
    from .demo import demo

    return demo(args.folder)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="heaven", description="Two songs in, one story out.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    def command(name, run, text):
        p = commands.add_parser(name, help=text, description=text)
        p.set_defaults(run=run)
        return p

    command("doctor", do_doctor, "check that everything is installed")
    p = command("listen", do_listen, "split a song into parts and find its beat, bars, chords and energy")
    p.add_argument("song")
    p.add_argument("--name", help="short name to use in the story (default: from the file name)")
    p.add_argument("--bpm", type=float, help="use this tempo if the one it finds is half, double or wrong")
    p.add_argument("--bar-at", type=float, help="seconds where some bar starts, if bars start on the wrong beat")
    p.add_argument("--work", default="work")
    p = command("map", do_map, "show a song's chart again")
    p.add_argument("name")
    p.add_argument("--every", type=int, default=4, help="bars per line")
    p.add_argument("--work", default="work")
    p = command("hum", do_hum, "show the strongest melody notes in a few bars, to write down a tune")
    p.add_argument("name")
    p.add_argument("bar", type=int)
    p.add_argument("bars", type=int, nargs="?", default=4)
    p.add_argument("--work", default="work")
    p = command("plan", do_plan, "write a first story file from two songs")
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("--weave", help="a third song whose music glows inside the first")
    p.add_argument("--full", action="store_true", help="keep both songs whole, quiet beginnings and endings included")
    p.add_argument("--bars", type=int, default=32, help="length of the crossing")
    p.add_argument("--title")
    p.add_argument("-o", "--out", default="story.yaml")
    p.add_argument("--force", action="store_true")
    p.add_argument("--work", default="work")
    p = command("make", do_make, "render, master and check a story")
    p.add_argument("story")
    p.add_argument("--version", choices=["both", "loud", "360"], default="both")
    p.add_argument("--out", default="out")
    p.add_argument("--jobs", type=int, help="scenes to render at once")
    p.add_argument("--outline", action="store_true", help="only show the timeline")
    p.add_argument("--master-only", action="store_true", help="reuse the last render")
    p.add_argument("--longest", type=float, default=12, help="longest running time to accept, in minutes")
    p.add_argument("--work")
    p = command("check", do_check, "measure the last render again")
    p.add_argument("story")
    p.add_argument("--longest", type=float, default=12)
    p.add_argument("--work")
    p = command("demo", do_demo, "make a small remix out of two songs it writes itself, to prove the install works")
    p.add_argument("folder", nargs="?", default="heaven-demo")

    args = parser.parse_args(argv)
    from .story import StoryError

    try:
        sys.exit(args.run(args) or 0)
    except (StoryError, ValueError) as error:
        sys.exit(f"{error}")
