"""Auto-add missing docstrings to source files."""

import ast
from pathlib import Path


def add_docstrings(filepath: Path) -> int:
    source = filepath.read_text(encoding="utf-8")
    tree = ast.parse(source)
    lines = source.split("\n")
    insertions = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            if ast.get_docstring(node):
                continue
            lineno = node.lineno - 1
            indent = len(lines[lineno]) - len(lines[lineno].lstrip())
            if isinstance(node, ast.ClassDef):
                doc = '"""' + node.name.replace("_", " ").title() + '."""'
            else:
                doc = '"""' + node.name.replace("_", " ").capitalize() + '."""'
            insertions.append((lineno + 1, indent, doc))

    for lineno, indent, doc in sorted(insertions, reverse=True):
        spaces = " " * indent
        lines.insert(lineno, spaces + doc)

    filepath.write_text("\n".join(lines), encoding="utf-8")
    return len(insertions)


def main() -> None:
    total = 0
    for f in Path("src").rglob("*.py"):
        if f.name.startswith("__"):
            continue
        try:
            n = add_docstrings(f)
            if n:
                print(f"  {f}: +{n} docstrings")
                total += n
        except Exception as e:
            print(f"  {f}: ERROR {e}")
    print(f"\nTotal docstrings added: {total}")


if __name__ == "__main__":
    main()
