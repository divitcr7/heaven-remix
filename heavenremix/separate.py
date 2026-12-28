"""Split a finished song into voice, drums, bass and everything else."""

import os
import time

import numpy as np
from pedalboard import LowpassFilter

from .audio import SR, fx, read, write

STEMS = ("vocals", "drums", "bass", "other")


def device():
    import torch

    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


def save_parts(x, parts, folder):
    missing = x - sum(parts.values())
    lost_low = fx(missing, LowpassFilter(110), LowpassFilter(110))
    parts = dict(parts, bass=parts["bass"] + lost_low, rest=missing - lost_low)
    for name, part in parts.items():
        write(os.path.join(folder, f"{name}.wav"), part)


def separate(song_file, folder, model_name="htdemucs_ft", say=print):
    """Writes vocals.wav, drums.wav, bass.wav, other.wav and rest.wav into `folder`.

    Splitters often lose the deepest bass. Whatever low end goes missing is handed back to bass.wav, and
    rest.wav keeps the remainder, so all five together are the original again.
    """
    if all(os.path.exists(os.path.join(folder, f"{s}.wav")) for s in (*STEMS, "rest")):
        return
    try:
        import torch
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
    except ImportError as error:
        raise SystemExit("Splitting songs needs demucs. Install it with: pip install 'heaven-remix[listen]'") from error
    started = time.time()
    x = read(song_file)
    model = get_model(model_name)
    model.eval()
    wave = torch.from_numpy(x.T.copy())
    mono = wave.mean(0)
    mean, spread = mono.mean(), mono.std() + 1e-8
    with torch.no_grad():
        parts = apply_model(model, ((wave - mean) / spread)[None], device=device(), shifts=1, overlap=0.25, progress=False)[0] * spread + mean
    save_parts(x, {name: part.cpu().numpy().T.astype("float32") for name, part in zip(model.sources, parts)}, folder)
    say(f"split into parts in {time.time() - started:.0f} s on {device()} ({len(x) / SR:.0f} s of music)")
