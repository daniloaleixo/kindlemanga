import os
import subprocess
from pathlib import Path

from kindlemanga.config import Config, load_config

ROOT = Path(__file__).resolve().parent.parent


def test_install_writes_loadable_default_config(tmp_path):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    docker = fake / "docker"
    docker.write_text("#!/bin/sh\nexit 0\n")
    docker.chmod(0o755)
    home = tmp_path / "home"
    xdg = tmp_path / "xdg"
    home.mkdir()
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(xdg),
           "PATH": f"{fake}:{os.environ['PATH']}"}
    subprocess.run(["sh", str(ROOT / "install.sh")], env=env, check=True,
                   capture_output=True)
    cfg = xdg / "kindlemanga" / "config.toml"
    assert cfg.exists()
    assert load_config(cfg) == Config()
