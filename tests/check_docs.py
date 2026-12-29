from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT / "README.md", ROOT / "README.en.md", ROOT / "AI_GUIDE.md"]


def main() -> None:
    missing: list[str] = []
    for file in FILES:
        text = file.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://", "#", "~")):
                continue
            if not (ROOT / target).exists():
                missing.append(f"{file.name}: {target}")
    if missing:
        raise SystemExit("Missing documentation links:\n" + "\n".join(missing))
    print("documentation link check passed")


if __name__ == "__main__":
    main()
