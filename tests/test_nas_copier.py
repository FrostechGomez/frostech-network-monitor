"""The one-line command for ZimaOS must run exactly the script in deploy/nas/docker-compose.yml."""
import base64
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _compose_script() -> str:
    text = (ROOT / "deploy/nas/docker-compose.yml").read_text()
    block = text.split("    command:\n      - |\n", 1)[1]
    lines = [ln[8:] if ln.startswith("        ") else ln.strip() for ln in block.splitlines()]
    # Compose turns $$ into a literal $.
    return "\n".join(lines).replace("$$", "$").strip() + "\n"


def test_zimaos_one_liner_matches_the_compose_script():
    line = (ROOT / "deploy/nas/zimaos-command.txt").read_text().strip()
    m = re.fullmatch(r"echo ([A-Za-z0-9+/=]+) \| base64 -d \| sh", line)
    assert m, "the one-liner must be: echo <base64> | base64 -d | sh"
    assert base64.b64decode(m.group(1)).decode() == _compose_script()


def test_script_has_no_unescaped_dollar_for_compose():
    block = (ROOT / "deploy/nas/docker-compose.yml").read_text().split("command:", 1)[1]
    assert not re.search(r"(?<!\$)\$(?!\$)", block.replace("$$", "")), "use $$ for shell variables in compose"
