"""Install or refresh Phone Switcher in an offline Story Mode profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "private" / "backup"
ARCHIVE = "x64c.rpf"
PLUGIN = "PhoneSwitcher.asi"
MANIFEST = BACKUP / "state.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def plain(path):
    require(not path.is_symlink() and path.resolve() == path, f"Linked path refused: {path}")
    if path.is_file():
        require(path.stat().st_nlink == 1, f"Shared file refused: {path}")
    return path


def digest(path):
    with plain(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def idle():
    tasks = subprocess.check_output(
        [Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe", "/fo", "csv", "/nh"],
        timeout=30
    ).lower()
    require(b'.exe",' in tasks, "Could not check running processes.")
    for process in (b'gta5_enhanced.exe', b'gta5_enhanced_be.exe', b'playgtav.exe', b'gta5.exe'):
        require(b'"' + process + b'"' not in tasks, "Close GTA V and wait for its launcher to exit.")


def write(path, data):
    plain(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def journal(state):
    write(MANIFEST, json.dumps(state, indent=2).encode())


def stamp(path):
    s = plain(path).stat()
    return s.st_ino, s.st_size, s.st_mtime_ns


def run(args, profile):
    target = plain(profile / "mods" / ARCHIVE)
    require(target.is_file(), f"Missing Story Mode mod archive: {target}")
    require(not (target.parent / "GTA5_Enhanced.exe").exists(), "Invalid mods directory.")
    plugin = plain(profile / PLUGIN)
    runtime = plain(profile / "PhoneSwitcher")
    original = plain(BACKUP / ARCHIVE)
    state = None
    if BACKUP.exists():
        require(plain(MANIFEST).is_file(), "Backup incomplete. Keep it and check the folder.")
        state = json.loads(MANIFEST.read_bytes())
        require(state["profile"] == str(profile), "This package has a backup for a different profile.")
        require(digest(original) == state["original"], "Original backup changed. No files replaced.")
        if plugin.exists():
            require(digest(plugin) == state["plugin"], "Another plugin has replaced PhoneSwitcher.asi.")
        if runtime.exists():
            marker = plain(runtime / "installation.id")
            require(marker.read_text() == state["id"], "Unrecognized PhoneSwitcher directory.")
    else:
        require(not args.restore, "No active backup in this package.")
        require(not plugin.exists() and not runtime.exists(), "Existing Phone Switcher files detected. Use the original package to restore first.")
    before = stamp(target)
    current = digest(target)
    if state:
        require(current in state["allowed"], "The mod archive changed externally. Preserve it and resolve the conflict before continuing.")
    with tempfile.TemporaryDirectory(prefix=".phone-build-", dir=target.parent) as tmp:
        tmp = Path(tmp)
        out = tmp / ARCHIVE
        if args.restore:
            if current != state["original"]:
                shutil.copy2(original, out)
                require(digest(out) == state["original"], "Backup copy failed.")
            idle()
            require(stamp(target) == before, "Archive changed during restore.")
            state["restoring"] = True
            journal(state)
            if out.exists():
                out.replace(target)
            saved = plain(profile / ("PhoneSwitcher-saved-" + uuid.UUID(state["id"]).hex))
            saved.mkdir(exist_ok=True)
            if plugin.exists():
                plugin.rename(saved / "PhoneSwitcher.asi.disabled")
            if runtime.exists():
                runtime.rename(saved / "PhoneSwitcher")
            BACKUP.rename(BACKUP.with_name("restored-" + uuid.UUID(state["id"]).hex))
            print("Previous mod archive restored. Your settings are saved in", saved)
            return

        if state:
            require(not state.get("restoring"), "Finish the interrupted restore with --restore.")
            require(digest(ROOT / PLUGIN) == state["plugin"], "Package changed. Restore the previous installation first.")
        shell = args.shell.resolve(strict=True)
        require(shell.name.lower() in ("pwsh.exe", "powershell.exe"), "Select a PowerShell executable.")
        stage = tmp / "PhoneSwitcher"
        if not runtime.exists():
            shutil.copytree(ROOT / "config", stage)
            shutil.copytree(ROOT / "assets" / "previews", stage / "previews")
        if not plugin.exists():
            shutil.copy2(ROOT / PLUGIN, tmp / PLUGIN)
        choice = plain((runtime if runtime.exists() else stage) / "phones.ini")
        selected = tmp / "phones.ini"
        selected.write_bytes(choice.read_bytes())
        command = [shell, "-NoProfile", "-NonInteractive"]
        if shell.name.lower() == "powershell.exe":
            command.extend(["-ExecutionPolicy", "RemoteSigned"])
        subprocess.run([
            *command, "-File", ROOT / "tools" / "Apply-Phones.ps1",
            "-Archive", original if state else target, "-Selection", selected,
            "-Variants", args.variants.resolve(strict=True), "-CodeWalker", args.codewalker.resolve(strict=True),
            "-Destination", out,
        ], check=True, timeout=300)
        desired = digest(out)
        if not state:
            state = dict(profile=str(profile), id=uuid.uuid4().hex, original=current,
                         plugin=digest(ROOT / PLUGIN))
            with tempfile.TemporaryDirectory(dir=BACKUP.parent) as td:
                folder = Path(td) / "backup"
                folder.mkdir()
                shutil.copy2(target, folder / ARCHIVE)
                require(digest(folder / ARCHIVE) == current, "Backup verification failed.")
                state["allowed"] = [current]
                write(folder / "state.json", json.dumps(state).encode())
                folder.rename(BACKUP)
        idle()
        require(before == stamp(target) and selected.read_bytes() == choice.read_bytes(),
                "Archive or choices changed. Close the game and retry.")
        state["allowed"] = [current, desired, state["original"]]
        journal(state)
        if stage.exists():
            (stage / "installation.id").write_text(state["id"])
            stage.rename(runtime)
        out.replace(target)
        write(runtime / "applied.ini", selected.read_bytes())
        if (tmp / PLUGIN).exists():
            (tmp / PLUGIN).rename(plugin)
        state["allowed"] = [desired, state["original"]]
        journal(state)
        print("Phone Switcher applied. Keep this package and its backup:", BACKUP)
        print("After saving new choices, close the game and run Apply again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True, help="Story Mode folder containing mods/x64c.rpf")
    parser.add_argument("--restore", action="store_true", help="Restore the previous mod archive and remove the menu")
    for name in ("variants", "codewalker", "shell"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if not args.restore and not all((args.variants, args.codewalker, args.shell)):
        parser.error("Applying requires --variants, --codewalker and --shell.")
    require(os.name == "nt" and sys.version_info >= (3, 11), "Use Windows and Python 3.11 or newer.")
    profile = plain(args.profile.absolute())
    require(profile.is_dir() and not ROOT.is_relative_to(profile) and not profile.is_relative_to(ROOT / "private"),
            "Choose a separate Story Mode folder and unpack the ZIP outside it.")
    idle()
    plain(BACKUP.parent).mkdir(exist_ok=True)
    plain(BACKUP)
    flags = os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY
    with os.fdopen(os.open(BACKUP.parent / "apply.lock", flags), "wb"), \
            os.fdopen(os.open(profile / ".phone-switcher.lock", flags), "wb"):
        run(args, profile)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Phone Switcher stopped: {error}")
