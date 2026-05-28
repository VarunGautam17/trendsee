"""Aggressively remove all auto-generated bad docstrings from src/."""

import ast
import re
from pathlib import Path


def is_bad_docstring_line(line: str) -> bool:
    """Check if a line looks like an auto-generated bad docstring."""
    stripped = line.strip()
    # Must be exactly a docstring on its own line, short, ending with period
    if not (stripped.startswith('"""') and stripped.endswith('"""')):
        return False
    # Must be short (single line docstring)
    if stripped.count('"""') != 2:
        return False
    inner = stripped[3:-3].strip()
    # Heuristic: auto-generated docstrings are short and have a period
    if len(inner) > 60:
        return False
    if '.' not in inner:
        return False
    # Exclude legitimate docstrings that are longer
    if len(inner) > 30 and ' ' in inner:
        return False
    return True


def fix_file(filepath: Path) -> int:
    original = filepath.read_text(encoding="utf-8")
    lines = original.split("\n")
    bad_indices = []

    for i, line in enumerate(lines):
        if not is_bad_docstring_line(line):
            continue
        # Check if previous line is a def/class that ends with :
        if i == 0:
            continue
        prev = lines[i - 1].strip()
        if prev.startswith(("def ", "class ")):
            bad_indices.append(i)

    if not bad_indices:
        return 0

    for idx in sorted(bad_indices, reverse=True):
        del lines[idx]

    new_text = "\n".join(lines)
    filepath.write_text(new_text, encoding="utf-8")

    # Verify syntax is now valid
    try:
        ast.parse(filepath.read_text(encoding="utf-8"))
        return len(bad_indices)
    except SyntaxError:
        # Revert if we made it worse
        filepath.write_text(original, encoding="utf-8")
        return 0


def main() -> None:
    total = 0
    fixed_files = []
    for f in Path("src").rglob("*.py"):
        n = fix_file(f)
        if n:
            fixed_files.append((f, n))
            total += n

    for f, n in fixed_files:
        print(f"  Fixed {f}: removed {n} bad docstrings")
    print(f"\nTotal bad docstrings removed: {total}")


if __name__ == "__main__":
    main()
