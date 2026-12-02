"""/usr/local/lib/fnm/release.py: checks a downloaded FNM release before it runs.

fnm-update and scripts/sign-release.sh both use it, so the Pi checks a
release exactly the way it was signed.

  release.py check ARCHIVE WORK VERSION
      The archive holds a single folder with FNM's installer, at VERSION, and
      nothing that could extract outside it. Extracts it into WORK/src and
      writes the folder's path to WORK/root.
  release.py manifest ROOT VERSION
      Prints the release manifest: the SHA-256 of every file under ROOT.
  release.py verify ROOT VERSION MANIFEST SIGNATURE SIGNERS
      The signature over MANIFEST is valid for a key in SIGNERS (an OpenSSH
      allowed_signers file), and MANIFEST is exactly the manifest of ROOT.
  release.py verify-deb DEB VERSION ARCH SIGNATURE SIGNERS
      The signature over the .deb file is valid for a key in SIGNERS, and the
      package inside is frostech-network-monitor at VERSION for ARCH.

For the source, what gets signed is the manifest, not the archive, because GitHub does not
promise that the archive it generates for a tag keeps the same bytes. The
signature is an OpenSSH one (``ssh-keygen -Y``), so nothing new has to be
installed to check it.

Only the standard library. Run it with ``python3 -I``.
"""

from __future__ import annotations

import hashlib
import io
import re
import subprocess
import sys
import tarfile
from pathlib import Path

FORMAT = "fnm-release-manifest 1"
PRINCIPAL = "fnm-release"
NAMESPACE = "fnm-release"
PACKAGE = "frostech-network-monitor"
NEEDED = ("install.sh", "update.sh", "fnm/__init__.py", "pyproject.toml")
VERSION_RE = re.compile(r"\d+\.\d+\.\d+")


class Refused(Exception):
    pass


def check(archive: Path, work: Path, version: str) -> Path:
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        tops = {m.name.split("/", 1)[0] for m in members}
        if len(tops) != 1 or any(m.name.startswith("/") or ".." in Path(m.name).parts for m in members):
            raise Refused("unexpected layout")
        # Only plain files and folders (FNM has no links), so nothing can point outside.
        if any(not (m.isfile() or m.isdir()) for m in members):
            raise Refused("unexpected file type")
        if hasattr(tarfile, "data_filter"):
            tar.extractall(work / "src", filter="data")
        else:  # Python < 3.11.4: the checks above already rule out unsafe members
            tar.extractall(work / "src")
    root = work / "src" / tops.pop()
    for need in NEEDED:
        if not (root / need).is_file():
            raise Refused(f"missing {need}")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', (root / "fnm/__init__.py").read_text())
    if not m or m.group(1) != version:
        raise Refused(f"version inside is {m.group(1) if m else '?'}, expected {version}")
    (work / "root").write_text(str(root))
    return root


def manifest(root: Path, version: str) -> str:
    if not VERSION_RE.fullmatch(version):
        raise Refused(f"'{version}' is not a version")
    lines = [FORMAT, f"version {version}"]
    files = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise Refused(f"link in the release: {path.relative_to(root)}")
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            if any(c in rel for c in "\n\r"):
                raise Refused("file name with a line break")
            files.append((rel, hashlib.sha256(path.read_bytes()).hexdigest()))
    if not files:
        raise Refused("empty release")
    lines += [f"{digest}  {rel}" for rel, digest in sorted(files)]
    return "\n".join(lines) + "\n"


def _check_signature(data: bytes, sig: Path, signers: Path) -> None:
    if not signers.is_file() or not any(
            line.strip() and not line.lstrip().startswith("#") for line in signers.read_text().splitlines()):
        raise Refused(f"no release signing key in {signers}")
    r = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", PRINCIPAL,
                        "-n", NAMESPACE, "-s", str(sig)],
                       input=data, capture_output=True)
    if r.returncode != 0:
        why = (r.stderr or r.stdout).decode(errors="replace").strip().splitlines()
        raise Refused("bad signature" + (f" ({why[-1]})" if why else ""))


def verify(root: Path, version: str, manifest_file: Path, sig: Path, signers: Path) -> None:
    signed = manifest_file.read_bytes()
    _check_signature(signed, sig, signers)
    # Only after the signature: the manifest is trusted, now the files must match it.
    if signed.decode("utf-8", errors="replace") != manifest(root, version):
        raise Refused("the files do not match the signed manifest")


def deb_control(data: bytes) -> dict[str, str]:
    """The fields of a .deb's control file (an ar archive holding control.tar.*)."""
    if not data.startswith(b"!<arch>\n"):
        raise Refused("not a .deb package")
    pos = 8
    while pos + 60 <= len(data):
        name = data[pos:pos + 16].decode(errors="replace").strip().rstrip("/")
        size = int(data[pos + 48:pos + 58].decode().strip() or 0)
        body = data[pos + 60:pos + 60 + size]
        if name.startswith("control.tar"):
            with tarfile.open(fileobj=io.BytesIO(body)) as tar:
                member = next((m for m in tar.getmembers() if m.name in ("control", "./control")), None)
                if member is None or not member.isfile():
                    raise Refused("the package has no control file")
                text = tar.extractfile(member).read().decode("utf-8", errors="replace")
            fields = {}
            for line in text.splitlines():
                m = re.match(r"([A-Za-z0-9-]+):\s*(.*)", line)
                if m:
                    fields[m.group(1)] = m.group(2).strip()
            return fields
        pos += 60 + size + (size % 2)
    raise Refused("the package has no control file")


def verify_deb(deb: Path, version: str, arch: str, sig: Path, signers: Path) -> None:
    data = deb.read_bytes()
    _check_signature(data, sig, signers)
    control = deb_control(data)
    want = {"Package": PACKAGE, "Version": version, "Architecture": arch}
    for field, value in want.items():
        if control.get(field) != value:
            raise Refused(f"{field} in the package is {control.get(field, '?')}, expected {value}")


def main(argv: list[str]) -> int:
    try:
        match argv:
            case ["check", archive, work, version]:
                check(Path(archive), Path(work), version)
            case ["manifest", root, version]:
                sys.stdout.write(manifest(Path(root), version))
            case ["verify", root, version, manifest_file, sig, signers]:
                verify(Path(root), version, Path(manifest_file), Path(sig), Path(signers))
            case ["verify-deb", deb, version, arch, sig, signers]:
                verify_deb(Path(deb), version, arch, Path(sig), Path(signers))
            case _:
                print(__doc__.split("\n\n")[2], file=sys.stderr)
                return 2
    except (Refused, OSError, tarfile.TarError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
