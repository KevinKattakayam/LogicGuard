"""Fail if a hosted browser artifact contains anything beyond its two assets."""
from html.parser import HTMLParser
from pathlib import Path
import re
import sys


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        row = dict(attrs)
        if tag == "script":
            self.links.add(row.get("src"))
        if tag == "link" and row.get("rel") == "stylesheet":
            self.links.add(row.get("href"))


def check(root: Path):
    entries = list(root.rglob("*"))
    if any(path.is_symlink() for path in entries):
        raise ValueError("Hosted artifact contains a symlink")
    files = {path.relative_to(root).as_posix() for path in entries if path.is_file()}
    parser = Assets()
    parser.feed((root / "index.html").read_text())
    if len(parser.links) != 2 or any(not link or not re.fullmatch(r"/assets/index-[\w-]+\.(js|css)", link) for link in parser.links):
        raise ValueError(f"Unexpected hosted asset links: {parser.links}")
    assets = {link.removeprefix("/") for link in parser.links}
    if files != {"index.html"} | assets:
        raise ValueError(f"Unexpected hosted files: {files}")
    for path in files:
        raw = (root / path).read_bytes()
        if any(marker in raw for marker in (b"PRIVATE KEY", b"LOGICGUARD_SIGNING_KEY", b"LOGICGUARD_BOOTSTRAP_TOKEN")):
            raise ValueError(f"Private runtime marker in {path}")
    print("Hosted artifact allowlist verified:", ", ".join(sorted(files)))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
