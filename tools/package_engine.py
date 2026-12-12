"""Put the engine into one folder that runs on a Windows PC with nothing installed: Python with NumPy, Node, histsim
and the Orogen files it uses.

    python tools/package_engine.py ../engine-build
    python tools/package_engine.py ../engine-build --zip     (the download: build the window first, in desktop/)

The folder is `<out>/engine`; start it with `Start histsim.cmd`. The three downloads are kept in `<out>/downloads`
and checked against the pins below before use. Layout (the exporter reaches Orogen by a relative path):

    engine/python/    engine/node/node.exe    engine/histsim/    engine/orogen/
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OROGEN = ROOT.parent / "orogen"

PYTHON, NUMPY, NODE = "3.15.2", "2.5.5", "26.13.0"
DOWNLOADS = {          # name: (address, SHA-256)
    f"python-{PYTHON}-embed-amd64.zip": (
        f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip",
        "d012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62"),   # (pinned from the first download)
    f"numpy-{NUMPY}-cp315-cp315-win_amd64.whl": (
        "https://files.pythonhosted.org/packages/5a/7e/a4c5b4b30dbab285b380130dbf780bccece06de020221491058ea2c66310/"
        f"numpy-{NUMPY}-cp315-cp315-win_amd64.whl", "ae9cfe4e985139c5f2db69d4310de7348bd0abc02cfdc06991c4419065f6fdca"),
    f"node-v{NODE}-win-x64.zip": (
        f"https://nodejs.org/dist/v{NODE}/node-v{NODE}-win-x64.zip",
        "dcc60d59a0746999f99064a01c020445d54d84228c691cdbf25b49ac3b59150a"),
}
# what of histsim goes in (tracked files only), and of Orogen
HISTSIM_PARTS = ("histsim", "web", "exporter", "scenarios", "LICENSE", "CREDITS.md", "README.md")
OROGEN_PARTS = ("js", "v2/js", "LICENSE", "COPYRIGHT", "package.json")
# the Rust engine needs none of the Python tree but this one data file
RUST_PARTS = ("web", "exporter", "scenarios", "LICENSE", "CREDITS.md", "README.md", "histsim/sim/foundations.json")
SERVER = ROOT / "core" / "target" / "release" / "histsim-server.exe"
LAUNCHER = '@echo off\r\ncd /d "%~dp0histsim"\r\n"%~dp0python\\python.exe" -m histsim app %*\r\nif errorlevel 1 pause\r\n'


def fetch(name: str, folder: Path) -> Path:
    address, pin = DOWNLOADS[name]
    path = folder / name
    if not path.exists():
        print(f"downloading {address}")
        part = path.with_suffix(path.suffix + ".part")
        urllib.request.urlretrieve(address, part)
        part.replace(path)
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != pin:
        raise SystemExit(f"{name} does not match its pin (got {got}): delete it and try again")
    return path


def tracked(repo: Path, parts) -> list[str]:
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", *parts],
                            check=True, capture_output=True).stdout.decode("utf-8")
    return [name for name in listed.split("\0") if name]


def copy(repo: Path, parts, to: Path) -> int:
    files = tracked(repo, parts)
    if not files:
        raise SystemExit(f"nothing to copy from {repo}")
    for name in files:
        target = to / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / name, target)
    return len(files)


def build(out: Path, rust: bool = False) -> Path:
    modules = ROOT / "exporter" / "node_modules"
    if not (OROGEN / "v2" / "js").is_dir() or not modules.is_dir():
        raise SystemExit("needs ../orogen and exporter/node_modules (npm ci in exporter)")
    cache, engine = out / "downloads", out / "engine"
    cache.mkdir(parents=True, exist_ok=True)
    wanted = [n for n in DOWNLOADS if not rust or n.startswith("node-")]
    got = {name: fetch(name, cache) for name in wanted}
    node = got[f"node-v{NODE}-win-x64.zip"]
    if engine.exists():
        if not (engine / "Start histsim.cmd").exists():          # (only ever clear a folder this made)
            raise SystemExit(f"{engine} exists and was not made by this script")
        shutil.rmtree(engine)
    engine.mkdir(parents=True, exist_ok=True)
    if rust:
        if not SERVER.is_file():
            raise SystemExit("build the server first: cd core; cargo build --release")
        shutil.copy2(SERVER, engine / "histsim-server.exe")
        (engine / "Start histsim.cmd").write_bytes(b'@echo off\r\n"%~dp0histsim-server.exe" --app "%~dp0histsim" %*\r\nif errorlevel 1 pause\r\n')
    else:
        embed, wheel = got[f"python-{PYTHON}-embed-amd64.zip"], got[f"numpy-{NUMPY}-cp315-cp315-win_amd64.whl"]
        python = engine / "python"
        python.mkdir(parents=True)
        (engine / "Start histsim.cmd").write_bytes(LAUNCHER.encode("ascii"))
        with zipfile.ZipFile(embed) as z:
            z.extractall(python)
        with zipfile.ZipFile(wheel) as z:
            z.extractall(python / "Lib" / "site-packages")
        path_file = next(python.glob("python*._pth"))             # the only places the bundled Python looks
        path_file.write_text(f"{path_file.stem}.zip\n.\nLib\\site-packages\n..\\histsim\n", encoding="ascii")

    (engine / "node").mkdir()
    with zipfile.ZipFile(node) as z:
        for member, name in ((f"node-v{NODE}-win-x64/node.exe", "node.exe"), (f"node-v{NODE}-win-x64/LICENSE", "LICENSE")):
            (engine / "node" / name).write_bytes(z.read(member))

    count = copy(ROOT, RUST_PARTS if rust else HISTSIM_PARTS, engine / "histsim")
    shutil.copytree(modules, engine / "histsim" / "exporter" / "node_modules")
    count += copy(OROGEN, OROGEN_PARTS, engine / "orogen")
    size = sum(f.stat().st_size for f in engine.rglob("*") if f.is_file())
    print(f"{engine}: {count} files of histsim and Orogen, {size / 1e6:.0f} MB in all")
    program = ROOT / "desktop" / "src-tauri" / "target" / "release" / "histsim-desktop.exe"
    if program.is_file():          # (beside the engine: the two together are the portable app)
        shutil.copy2(program, out / "histsim.exe")
        print(f"{out / 'histsim.exe'}: the window; copy it with the engine folder")
    return engine


README = """histsim {version}: make a world and watch its history unfold. Windows 10 or 11, 64-bit.

To start: unzip the whole folder anywhere you can write to (not Program Files), then run histsim.exe.
Nothing else needs installing. The first time, Windows may say it protected your PC, as the program is not
signed: choose "More info", then "Run anyway". You are then asked where to keep your worlds; "With the
program" keeps everything in this folder.

histsim is free software under the GNU General Public License v3 (engine/histsim/LICENSE; credits in
engine/histsim/CREDITS.md). It uses World Orogen (GPL-3.0), and carries {parts} under their
own licences ({carries}). The source of this build:
  https://github.com/rossbalch/histsim/tree/{histsim}
  https://github.com/rossbalch/planet_heightmap_generation/tree/{orogen}
"""


def head(repo: Path) -> str:
    """The commit this build is of; the download names it as its source, so nothing may be uncommitted."""
    def git(*what):
        return subprocess.run(["git", "-C", str(repo), *what], check=True, capture_output=True, text=True).stdout.strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit(f"{repo.name} has changes that are not committed: a download must match its source")
    return git("rev-parse", "HEAD")


def pack(out: Path) -> Path:
    """The one download: histsim.exe, the engine and a note, in a folder named histsim inside a zip."""
    window, engine = out / "histsim.exe", out / "engine"
    if not window.is_file():
        raise SystemExit("build the window first: cd desktop; npm ci; npm run build")
    version = json.loads((ROOT / "desktop" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))["version"]
    python = (engine / "python").is_dir()          # a Rust engine carries Node.js alone
    note = README.format(version=version, histsim=head(ROOT), orogen=head(OROGEN),
                         parts="Python, NumPy and Node.js" if python else "Node.js",
                         carries="engine/python, engine/node" if python else "engine/node")
    path = out / f"histsim-{version}-windows-x64.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(window, "histsim/histsim.exe")
        z.writestr("histsim/README.txt", note.replace("\n", "\r\n"))
        for f in sorted(engine.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, f"histsim/engine/{f.relative_to(engine).as_posix()}")
    print(f"{path}: {path.stat().st_size / 1e6:.0f} MB")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out", type=Path, help="a folder outside the repository")
    parser.add_argument("--rust", action="store_true", help="the Rust engine (histsim-server.exe) in place of Python and NumPy")
    parser.add_argument("--zip", action="store_true", help="also make the download, a zip of the window and engine")
    given = parser.parse_args()
    out = given.out.resolve()
    if out == ROOT or ROOT in out.parents:
        raise SystemExit("choose a folder outside the repository")
    build(out, given.rust)
    if given.zip:
        pack(out)


if __name__ == "__main__":
    sys.exit(main())
