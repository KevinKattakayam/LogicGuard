"""Verify that the public deployment artifact contains only the expected static files."""

from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import urljoin


class AssetLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "script":
            self.links.add(attributes.get("src"))
        if tag == "link":
            self.links.add(attributes.get("href"))


def check(root: Path):
    entries = list(root.rglob("*"))
    if any(path.is_symlink() for path in entries):
        raise ValueError("The Pages artifact must not contain symlinks.")
    files = {path.relative_to(root).as_posix() for path in entries if path.is_file()}
    parser = AssetLinks()
    parser.feed((root / "index.html").read_text())
    if len(parser.links) != 2 or any(
        not link or not re.fullmatch(r"\./assets/index-[\w-]+\.(?:js|css)", link)
        for link in parser.links
    ):
        raise ValueError(f"Unexpected asset references: {parser.links}")
    assets = {link.removeprefix("./") for link in parser.links}
    if files != {"index.html", "health.txt", "third-party-notices.txt"} | assets:
        raise ValueError(f"Unexpected Pages contents: {files}")
    if (root / "health.txt").read_text().strip() != "ok":
        raise ValueError("Invalid static health probe.")
    if not (root / "third-party-notices.txt").stat().st_size:
        raise ValueError("Missing dependency notices.")
    for link in parser.links:
        location = urljoin("https://example.invalid/LogicGuard/", link)
        if not location.startswith("https://example.invalid/LogicGuard/assets/"):
            raise ValueError(f"Asset resolves outside project site: {location}")
    print("Verified /LogicGuard/ assets and static allowlist:", ", ".join(sorted(files)))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
