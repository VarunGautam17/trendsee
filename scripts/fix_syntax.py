"""Find and fix syntax errors caused by incorrectly placed docstrings."""

import ast
import re
from pathlib import Path


def fix_syntax_errors(root: Path) -> int:
    total_fixed = 0
    for f in root.rglob("*.py"):
        try:
            ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            # Try removing suspicious docstring lines one by one
            lines = f.read_text(encoding="utf-8").split("\n")
            # Find lines that look like auto-generated docstrings placed after def/class
            bad_indices = []
            for i, line in enumerate(lines):
                stripped = line.strip()
                # Pattern: """ word . """ or """ word word . """
                if re.match(r'^(\s+)"""[\w\s]+\."""\s*$', stripped):
                    # Check if previous line is a def/class line that doesn't end with :
                    if i > 0:
                        prev = lines[i - 1].strip()
                        if prev.startswith(("def ", "class ")):
                            bad_indices.append(i)
            if bad_indices:
                for idx in sorted(bad_indices, reverse=True):
                    del lines[idx]
                f.write_text("\n".join(lines), encoding="utf-8")
                # Verify
                try:
                    ast.parse(f.read_text(encoding="utf-8"))
                    total_fixed += len(bad_indices)
                    print(f"  Fixed {f}: removed {len(bad_indices)} bad docstrings")
                except SyntaxError as e:
                    print(f"  WARNING: {f} still has syntax error after fix: {e}")
    return total_fixed


def main() -> None:
    total = fix_syntax_errors(Path("src"))
    print(f"\nTotal bad docstrings removed: {total}")


if __name__ == "__main__":
    main()
