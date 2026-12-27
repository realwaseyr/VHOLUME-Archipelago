"""Sets up the mod loader (UE4SS) and the in-game mod in the VHOLUME folder."""
import hashlib
import io
import pkgutil
import re
import ssl
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

WIN64 = Path("steamapps/common/VHOLUME/VHOLUME/Binaries/Win64")
# The official release the mod was built against. The hash rejects any other file.
UE4SS_URL = "https://github.com/UE4SS-RE/RE-UE4SS/releases/download/v4.0.0/UE4SS_v4.0.0.zip"
UE4SS_SHA256 = "251ad0d1381a241750e036f5918cbf2b5d7ec58ebc608cb2dd09d459d0c81e45"


def steam_roots() -> list:
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
    except (ImportError, OSError):
        pass
    roots.append(Path(r"C:\Program Files (x86)\Steam"))
    return roots


def find_game(roots=None):
    for root in roots or steam_roots():
        libraries = [root]
        try:
            text = (root / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8", errors="ignore")
            libraries += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)]
        except OSError:
            pass
        for library in libraries:
            if (library / WIN64).is_dir():
                return library / WIN64
    return None


def resolve(folder: str):
    """Accepts the game folder or its Win64 folder."""
    path = Path(folder.strip().strip('"'))
    for candidate in (path, path / "VHOLUME/Binaries/Win64", path / "Binaries/Win64"):
        if (candidate / "VHOLUME-Win64-Shipping.exe").is_file():
            return candidate
    return None


def bundled(name: str) -> bytes:
    return pkgutil.get_data(__package__, f"mod/{name}")


def has_ue4ss(win64: Path) -> bool:
    return (win64 / "ue4ss" / "UE4SS.dll").is_file() and (win64 / "dwmapi.dll").is_file()


def is_ue4ss_loader(path: Path) -> bool:
    """True for UE4SS's own dwmapi.dll, which names the DLL it loads."""
    data = path.read_bytes()
    return b"UE4SS.dll" in data or "UE4SS.dll".encode("utf-16-le") in data


def download(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.read()
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ssl.SSLError):
            raise
        import certifi  # Windows has not cached the root certificate yet
        with urllib.request.urlopen(url, timeout=60, context=ssl.create_default_context(cafile=certifi.where())) as r:
            return r.read()


def install_ue4ss(win64: Path, fetch=download) -> str:
    """Add UE4SS 4.0.0 without overwriting any file that is already there."""
    loader, library = win64 / "dwmapi.dll", win64 / "ue4ss" / "UE4SS.dll"
    if (win64 / "UE4SS.dll").is_file():
        raise OSError(f"An older UE4SS is in {win64}. Delete UE4SS.dll and dwmapi.dll there, then type /install again.")
    leftover = loader.is_file() and not library.is_file()
    if leftover and not is_ue4ss_loader(loader):
        raise OSError(f"{loader} belongs to another mod loader. Remove it first, then type /install again.")
    data = fetch(UE4SS_URL)
    if hashlib.sha256(data).hexdigest() != UE4SS_SHA256:
        raise OSError("The downloaded file is not the expected UE4SS 4.0.0 release, so nothing was installed.")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for entry in archive.infolist():
            target = win64 / entry.filename
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            elif not target.exists() or leftover and target == loader:  # replace a stranded UE4SS loader
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(entry))
    return f"UE4SS 4.0.0 added to {win64}."


def install(win64: Path) -> str:
    ue4ss = win64 / "ue4ss"
    if not has_ue4ss(win64):
        return f"UE4SS (the mod loader) is not set up in {win64}. Type /install to download and add it."
    layout = ue4ss / "MemberVariableLayout.ini"
    if not layout.exists():
        layout.write_bytes(bundled("MemberVariableLayout.ini"))
    mod = ue4ss / "Mods" / "VholumeAP"
    (mod / "Scripts").mkdir(parents=True, exist_ok=True)
    script, new = mod / "Scripts" / "main.lua", bundled("main.lua")
    changed = not script.exists() or script.read_bytes() != new
    script.write_bytes(new)
    (mod / "enabled.txt").write_text("")
    note = " Restart VHOLUME if it is already running." if changed else ""
    return f"Mod installed in {mod}.{note}"
