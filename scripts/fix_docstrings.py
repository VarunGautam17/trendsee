"""Remove incorrectly placed auto-generated docstrings."""

import re
from pathlib import Path

BAD_DOCSTRING = re.compile(r'^\s+"""\s+init\s+\."""\s*$')


def fix_file(filepath: Path) -> int:
    lines = filepath.read_text(encoding="utf-8").split("\n")
    cleaned = [line for line in lines if not BAD_DOCSTRING.match(line)]
    removed = len(lines) - len(cleaned)
    if removed:
        filepath.write_text("\n".join(cleaned), encoding="utf-8")
    return removed


def main() -> None:
    total = 0
    for f in Path("src").rglob("*.py"):
        n = fix_file(f)
        if n:
            print(f"  Fixed {f}: removed {n} bad docstrings")
            total += n
    print(f"\nTotal bad docstrings removed: {total}")


if __name__ == "__main__":
    main()
