"""Reconstruct the validated release executable and include the offline Vosk files."""

from hashlib import file_digest, sha256
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Checksum mismatch: {path.name}")


staging = Path(__file__).resolve().parent
base_exe = Path("release-base/OKO-1.8.20-api-test-win-x64.exe")
base_archive = Path("release-base/OKO-1.8.20-Vosk-offline.zip")
output = Path("release-1.8.21")
output.mkdir(exist_ok=True)
exe = output / "OKO-1.8.21-api-test-win-x64.exe"
archive = output / "OKO-1.8.21-Vosk-offline.zip"
expected_exe = "ec733e8ea60818c82e36ecaedce6181bf314296f772007a3ac03b00858299afb"

verify(base_exe, "971a9e053c8d6bdbcc783728474a73d607c8d32e7290fd14fc3da210e0b0f0eb")
verify(base_archive, "57b02b41fe617e7e56533ad17d92cb3ff3bc1fee38ea7a494f895bbdcefda204")
subprocess.run(
    ["zstd", "-d", "--force", f"--patch-from={base_exe}",
     str(staging / "OKO.exe.zstd"), "-o", str(exe)],
    check=True,
)
verify(exe, expected_exe)

root = "OKO-1.8.21-Vosk/"
manual = (staging / "ПРОЧИТАЙ.txt").read_text(encoding="utf-8")
files = {"OKO.exe": exe.read_bytes(), "ПРОЧИТАЙ.txt": manual.replace("\n", "\r\n").encode("utf-8-sig")}
with ZipFile(base_archive) as source:
    for source_name in source.namelist():
        name = source_name.split("/", 1)[1]
        if name.startswith(("speech-assets/", "LICENSES/")) or name == "THIRD-PARTY.txt":
            files[name] = source.read(source_name)

manifest = {name: sha256(payload).hexdigest() for name, payload in files.items()}
if len(files) != 25 or not any(name.endswith("/libvosk.dll") for name in files):
    raise ValueError("Incomplete offline package")
files["SHA256SUMS.txt"] = "".join(
    f"{value}  {name}\n" for name, value in sorted(manifest.items())
).encode()
with ZipFile(archive, "w") as bundle:
    for name, payload in sorted(files.items()):
        entry = ZipInfo(root + name, date_time=(2026, 12, 18, 0, 0, 0))
        bundle.writestr(entry, payload, compress_type=ZIP_DEFLATED, compresslevel=5)

with ZipFile(archive) as bundle:
    if set(bundle.namelist()) != {root + name for name in files}:
        raise ValueError("Unexpected archive contents")
    for name, expected in manifest.items():
        with bundle.open(root + name) as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Checksum mismatch in archive: {name}")

(output / "SHA256SUMS.txt").write_text(
    f"{digest(exe)}  {exe.name}\n{digest(archive)}  {archive.name}\n", encoding="ascii"
)
