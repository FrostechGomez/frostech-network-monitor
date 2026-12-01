import pytest

from fnm.config import Config
from fnm.db import connect, init_db


@pytest.fixture
def cfg(tmp_path):
    return Config(data_dir=tmp_path, simulation=True)


@pytest.fixture
def conn(cfg):
    c = connect(cfg.db_path)
    init_db(c)
    return c
