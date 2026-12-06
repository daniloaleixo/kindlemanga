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


def test_install_piped_downloads_launcher(tmp_path):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    log = tmp_path / "docker.log"
    docker = fake / "docker"
    docker.write_text(f'#!/bin/sh\necho "$@" >> {log}\n')
    docker.chmod(0o755)
    curl = fake / "curl"
    curl.write_text(
        '#!/bin/sh\n'
        'while [ $# -gt 0 ]; do\n'
        '  if [ "$1" = "-o" ]; then out=$2; shift; fi\n'
        '  shift\n'
        'done\n'
        'printf "#!/bin/sh\\necho stub\\n" > "$out"\n'
    )
    curl.chmod(0o755)
    home = tmp_path / "home"
    xdg = tmp_path / "xdg"
    cwd = tmp_path / "empty"
    home.mkdir()
    cwd.mkdir()
    env = {**os.environ, "HOME": str(home), "XDG_CONFIG_HOME": str(xdg),
           "PATH": f"{fake}:{os.environ['PATH']}"}
    with open(ROOT / "install.sh") as script:
        subprocess.run(["sh"], stdin=script, cwd=cwd, env=env, check=True,
                       capture_output=True)
    launcher = home / ".local" / "bin" / "kindlemanga"
    assert launcher.exists()
    assert os.access(launcher, os.X_OK)
    assert load_config(xdg / "kindlemanga" / "config.toml") == Config()
    assert "pull" in log.read_text()
