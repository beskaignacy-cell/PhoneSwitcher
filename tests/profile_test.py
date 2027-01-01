"""Exercise an unused private profile against a disposable game folder. No GTA process."""
import argparse
from pathlib import Path
import runpy
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("profile", type=Path)
parser.add_argument("archive", type=Path)
args = parser.parse_args()
base = args.profile.resolve()
source = args.archive.resolve()
module = runpy.run_path(str(base / "profile.py"))
profile = module["Profile"](base)
digest = module["digest"]
write = module["write_atomic"]
selection = profile.runtime / "phones.ini"
initial = selection.read_bytes()
other = b"[Phones]\r\nMichael=pink15\r\nFranklin=black17\r\nTrevor=burgundy18pro\r\nNPC=orange17pro\r\n"
assert profile.choices() != other
profile.prepare(source)
original = digest(source)
first = digest(profile.output)

with tempfile.TemporaryDirectory(dir=base) as tmp:
    folder = Path(tmp)
    game, session = folder / "test-game", folder / "test-session"
    (game / "mods").mkdir(parents=True)
    session.mkdir()
    target = game / "mods" / "x64c.rpf"
    backup = session / "before-x64c.rpf"
    target.hardlink_to(source)
    asi, runtime = game / "PhoneSwitcher.asi", game / "PhoneSwitcher"
    try:
        # Interrupt after each individual move in mount().
        for moves in range(1, 5):
            target.rename(backup)
            if moves >= 2:
                target.hardlink_to(profile.output)
            if moves >= 3:
                profile.runtime.rename(runtime)
            if moves >= 4:
                profile.plugin.rename(asi)
            profile.unmount(game, session)
            profile.unmount(game, session)
            assert target.samefile(source) and not backup.exists()
            assert profile.runtime.is_dir() and profile.plugin.is_file()
        profile.mount(game, session)
        assert target.samefile(profile.output) and not target.samefile(source)
        write(runtime / "phones.ini", other)
        profile.unmount(game, session)
        assert target.samefile(source) and selection.read_bytes() == other
        assert profile.prepare(source) and not profile.prepare(source)
        assert digest(profile.output) != first and (profile.runtime / "applied.ini").read_bytes() == other
        profile.mount(game, session)
        profile.check(game, session)
        assert (runtime / "applied.ini").read_bytes() == other
        profile.unmount(game, session)
        write(selection, other.replace(b"pink15", b"../bad"))
        try:
            profile.prepare(source)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid phone accepted")
    finally:
        profile.unmount(game, session)
        write(selection, initial)
        profile.prepare(source)
    assert digest(source) == original and target.samefile(source)
    assert digest(profile.output) == first
    print("OK: 4 interrupted mounts, rollback, persistence, changed archive, invalid ID, defaults.")
