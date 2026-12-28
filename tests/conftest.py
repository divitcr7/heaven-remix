import warnings

import pytest

from heavenremix.demo import write_songs
from heavenremix.listen import listen

warnings.filterwarnings("ignore")


@pytest.fixture(scope="session")
def studio(tmp_path_factory):
    """Two tiny songs, already listened to. No downloads and no music files needed."""
    folder = tmp_path_factory.mktemp("studio")
    work = str(folder / "work")
    charts = {name: listen(path, name, work, say=lambda _: None) for name, path in write_songs(str(folder), work).items()}
    return folder, work, charts
