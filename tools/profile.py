"""Offline profile adapter. The caller owns an exclusive launcher lock and recovery journal."""
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROLES = ("Michael", "Franklin", "Trevor", "NPC")
PLUGIN = "PhoneSwitcher.asi"
ARCHIVE = "x64c.rpf"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stamp(path):
    stat = path.stat()
    return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]


def write_atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def ini(path):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string(path.read_text(encoding="utf-8-sig"))
    return cfg


def plain(path):
    if path.resolve() != path or path.is_symlink():
        raise ValueError(f"Unexpected link at {path}")
    return path


class Profile:
    def __init__(self, base):
        self.base = plain(Path(base).absolute())
        self.runtime = self.base / "runtime"
        self.plugin = self.base / PLUGIN
        self.cache = self.base / "cache"
        self.output = self.cache / ARCHIVE
        self.state = self.cache / "state.json"

    def choices(self):
        catalog = ini(self.runtime / "catalog.ini")["Catalog"]
        count = catalog.getint("Count")
        ids = [catalog[str(i)] for i in range(1, count + 1)]
        if (not 1 <= count <= 64 or len(set(ids)) != count or
                not all(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", i) for i in ids)):
            raise ValueError("Invalid catalog.ini")
        selection = ini(self.runtime / "phones.ini")["Phones"]
        if set(selection) != {role.lower() for role in ROLES}:
            raise ValueError("Expected four assignments in phones.ini")
        values = {role: selection[role] for role in ROLES}
        if not set(values.values()).issubset(ids):
            raise ValueError("Unknown phone in phones.ini")
        return ("[Phones]\r\n" + "".join(f"{r}={v}\r\n" for r, v in values.items())).encode("ascii")

    def prepare(self, source):
        """Create a fresh verified copy only when the input or selection changed."""
        source = plain(Path(source).absolute())
        if source.name != ARCHIVE or source.parent.name != "mods" or source == self.output:
            raise ValueError("Expected a profile's mods/x64c.rpf")
        plain(self.runtime)
        plain(self.cache).mkdir(exist_ok=True)
        plain(self.output)
        config = json.loads((self.base / "local.json").read_bytes())
        for rel, expected in config["checksums"].items():
            path = plain(self.base / rel)
            if not path.is_relative_to(self.base) or digest(path) != expected:
                raise ValueError(f"A component changed: {rel}")
        assignments = self.choices()
        builder = self.base / "Apply-Phones.ps1"
        variants = plain(self.base / "variants")
        key = hashlib.sha256(assignments)
        key.update(digest(builder).encode())
        for item in sorted(variants.glob("*/*.ydr")):
            key.update(item.relative_to(variants).as_posix().encode())
            key.update(digest(plain(item)).encode())
        try:
            old = json.loads(self.state.read_bytes())
        except (FileNotFoundError, ValueError):
            old = {}
        # Identical base archives can be shared by multiple story profiles.
        sources = dict(old.get("sources", {})) if old.get("base") == config["base"] else {}
        before = stamp(source)
        if sources.get(str(source)) != before or old.get("base") != config["base"]:
            if digest(source) != config["base"]:
                raise ValueError("Unexpected base archive. Check the story profile before rebuilding.")
            sources[str(source)] = before
        key.update(config["base"].encode())
        rebuilt = (old.get("key") != key.hexdigest() or not self.output.is_file()
                   or old.get("output") != stamp(self.output))
        if rebuilt:
            with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
                stage = Path(tmp)
                selected = stage / "phones.ini"
                selected.write_bytes(assignments)
                out = stage / ARCHIVE
                shell = Path(config["powershell"])
                if not shell.is_absolute() or not shell.is_file():
                    raise FileNotFoundError(shell)
                args = [shell, "-NoProfile", "-NonInteractive"]
                if shell.name.lower() == "powershell.exe":
                    args += ["-ExecutionPolicy", "RemoteSigned"]
                args += ["-File", builder, "-Archive", source, "-CodeWalker", self.base / "CodeWalker",
                         "-Variants", variants, "-Selection", selected, "-Destination", out]
                result = subprocess.run(args, cwd=stage, capture_output=True, timeout=180,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                if result.returncode or not out.is_file():
                    raise RuntimeError("Phone model build failed. " +
                                       result.stderr.decode("utf-8", "replace")[-1400:])
                if stamp(source) != before or self.choices() != assignments:
                    raise RuntimeError("Inputs changed during build. Retry after closing the editor.")
                out.replace(self.output)
        new = dict(base=config["base"], key=key.hexdigest(), sources=sources,
                   output=stamp(self.output))
        if old != new:
            write_atomic(self.state, json.dumps(new, indent=2).encode())
        applied = self.runtime / "applied.ini"
        if not applied.is_file() or applied.read_bytes() != assignments:
            write_atomic(applied, assignments)
        return rebuilt

    def mount(self, game, session):
        """Call after staging the existing mods folder, before starting Story Mode."""
        target = plain(game / "mods" / ARCHIVE)
        original = session / "before-x64c.rpf"
        for name in (game / PLUGIN, game / "PhoneSwitcher", original):
            if name.exists() or name.is_symlink():
                raise FileExistsError(name)
        state = json.loads(self.state.read_bytes())
        if stamp(self.output) != state["output"] or stamp(target) not in state["sources"].values():
            raise ValueError("The staged profile changed. Prepare it again.")
        if self.output.stat().st_nlink != 1:
            raise ValueError("Phone cache already in use")
        try:
            target.rename(original)
            os.link(self.output, target)
            self.runtime.rename(game / "PhoneSwitcher")
            self.plugin.rename(game / PLUGIN)
            self.check(game, session)
        except Exception:
            self.unmount(game, session)
            raise

    def check(self, game, session):
        target = plain(game / "mods" / ARCHIVE)
        config = json.loads((self.base / "local.json").read_bytes())
        folder = plain(game / "PhoneSwitcher")
        if (not target.samefile(self.output) or not (session / "before-x64c.rpf").is_file()
                or digest(plain(game / PLUGIN)) != config["checksums"][PLUGIN]
                or not (folder / "settings.ini").is_file()
                or not (folder / "phones.ini").is_file()
                or not (folder / "applied.ini").is_file()):
            raise RuntimeError("Incomplete Phone Switcher profile")

    def unmount(self, game, session):
        """Idempotent recovery, including interrupted moves. Only unlink our own cache link."""
        for src, dst in ((game / PLUGIN, self.plugin), (game / "PhoneSwitcher", self.runtime)):
            if src.exists() or src.is_symlink():
                plain(src)
                if dst.exists() or dst.is_symlink():
                    raise FileExistsError(f"Two copies of {src.name}. Both retained.")
                src.rename(dst)
        original = session / "before-x64c.rpf"
        if original.exists():
            target = plain(game / "mods" / ARCHIVE)
            if target.exists():
                if self.output.exists() and target.samefile(self.output):
                    target.unlink()
                else:
                    target.rename(session / "unexpected-x64c.rpf")
            original.rename(target)
