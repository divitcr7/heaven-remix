import numpy as np
import pytest

from heavenremix.audio import SR
from heavenremix.stretch import bend


def clicks(times, seconds):
    x = np.zeros((int(seconds * SR), 2), "float32")
    for t in times:
        x[int(t * SR) : int(t * SR) + 60] = 0.9
    return x


@pytest.mark.parametrize("start, stop, shift", [(120, 120, 0), (120, 113, 0), (134, 119, 0), (100, 124, 2), (128, 128, -3)])
def test_every_beat_lands_where_it_should(start, stop, shift):
    source = np.arange(33) * 60 / start
    target = np.concatenate([[0], np.cumsum(60 / np.linspace(start, stop, 32))])
    y = np.abs(bend(clicks(source, source[-1] + 0.1), source, target, shift)[:, 0])
    assert len(y) == round(target[-1] * SR)
    late = []
    for t in target[1:-1]:
        i = int(t * SR)
        late.append((i - 1500 + y[i - 1500 : i + 1500].argmax()) / SR - t)
    assert np.abs(late).max() < 0.004


def test_nothing_to_do_changes_nothing():
    x = np.random.default_rng(0).standard_normal((SR, 2)).astype("float32")
    assert np.array_equal(bend(x, [0, 0.5, 1], [0, 0.5, 1]), x)
