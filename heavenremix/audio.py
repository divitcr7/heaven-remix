"""Small audio helpers shared by everything else. All audio is float32 stereo at 44.1 kHz."""

import os
import shutil
import subprocess
import tempfile

import numpy as np
import soundfile as sf
from pedalboard import HighpassFilter, LowpassFilter, Pedalboard, Reverb, Delay
from scipy.ndimage import uniform_filter1d

SR = 44100


def db(value):
    """Decibels to a plain gain."""
    return 10 ** (np.asarray(value, "float32") / 20)


def level(x):
    """RMS level in dBFS."""
    return float(20 * np.log10(np.sqrt((x.astype("float64") ** 2).mean()) + 1e-9)) if len(x) else -180.0


def fx(x, *plugins):
    return Pedalboard(list(plugins))(x.T.astype("float32"), SR).T


def silence(seconds):
    return np.zeros((max(0, int(round(seconds * SR))), 2), "float32")


def pad_end(x, seconds):
    return np.pad(x, ((0, int(seconds * SR)), (0, 0)))


def fade(x, fade_in=0.01, fade_out=0.01):
    x = x.copy()
    a, b = min(len(x), int(fade_in * SR)), min(len(x), int(fade_out * SR))
    if a:
        x[:a] *= np.sin(np.linspace(0, np.pi / 2, a))[:, None] ** 2
    if b:
        x[-b:] *= np.cos(np.linspace(0, np.pi / 2, b))[:, None] ** 2
    return x


def put(bus, x, at, gain_db=0.0):
    """Add x to a longer buffer, starting `at` seconds in. Anything that falls outside is dropped."""
    i = int(round(at * SR))
    if i < 0:
        x, i = x[-i:], 0
    n = min(len(x), len(bus) - i)
    if n > 0:
        bus[i : i + n] += x[:n] * db(gain_db)


def gain_curve(x, points, unit=1.0):
    """Apply a gain drawn as [[position, dB], ...]. `unit` turns positions into seconds."""
    points = np.asarray(points, float)
    t = np.arange(len(x)) / SR
    return x * db(np.interp(t, points[:, 0] * unit, points[:, 1]))[:, None]


def duck(x, key, amount=6.0, threshold=-34):
    """Lower x while `key` (usually the voice) is present."""
    env = np.sqrt(np.maximum(0, uniform_filter1d((key**2).mean(1), int(0.12 * SR))) + 1e-12)
    on = (20 * np.log10(env) > threshold).astype("float32")
    return x * db(-amount * uniform_filter1d(on, int(0.18 * SR)))[:, None]


def split_low(drums, at_hz=120):
    """Kick weight and the rest, so the low end can stay in the middle while the rest moves."""
    low = fx(drums, LowpassFilter(at_hz))
    return low, drums - low


def hall(x, highpass=250, size=0.92, damping=0.35):
    """A big, dark room. Returns only the room."""
    wet = fx(x, HighpassFilter(highpass), Reverb(room_size=size, damping=damping, wet_level=1.0, dry_level=0, width=1))
    return wet * db(-13.2)


def echo(x, seconds, feedback=0.45):
    """Dark repeats. Returns only the repeats."""
    return fx(x, HighpassFilter(350), LowpassFilter(4500), Delay(delay_seconds=float(seconds), feedback=feedback, mix=1.0))


def read(path, start=0.0, stop=None):
    """Read any common audio file, or a stretch of one, as float32 stereo at 44.1 kHz."""
    path = str(path)
    try:
        info = sf.info(path)
    except Exception:
        info = None
    if info and info.samplerate == SR:
        x, _ = sf.read(path, start=int(round(max(0, start) * SR)), stop=None if stop is None else int(round(stop * SR)), dtype="float32", always_2d=True)
    else:
        from pedalboard.io import AudioFile

        try:
            with AudioFile(path) as handle:
                handle = handle.resampled_to(SR)
                x = handle.read(handle.frames).T
        except Exception as error:
            raise SystemExit(f"Could not read {path}: {error}") from error
        x = x[int(round(max(0, start) * SR)) : None if stop is None else int(round(stop * SR))]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    return np.ascontiguousarray(x[:, :2], "float32")


def write(path, x, subtype="FLOAT"):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sf.write(str(path), x, SR, subtype=subtype)


def write_m4a(wav_path, m4a_path, kbps=320):
    """Make a 320 kbps AAC copy with whatever encoder this computer has. Returns True if it worked."""
    if shutil.which("afconvert"):
        command = ["afconvert", "-f", "m4af", "-d", "aac", "-b", str(kbps * 1000), "-q", "127", "-s", "0", wav_path, m4a_path]
    elif shutil.which("ffmpeg"):
        command = ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-c:a", "aac", "-b:a", f"{kbps}k", m4a_path]
    else:
        return False
    return subprocess.run(command, capture_output=True).returncode == 0


def scratch_file(suffix):
    handle, name = tempfile.mkstemp(suffix=suffix)
    os.close(handle)
    return name
