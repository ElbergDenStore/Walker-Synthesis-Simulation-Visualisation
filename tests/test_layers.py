"""Imports go one way: a module uses only the layers above it in the table of docs/conventions.md."""

import ast
import re
from pathlib import Path

REPOSITORY = Path(__file__).parents[1]
PACKAGE = REPOSITORY / "src/walkersim"
COMPILED = {"_core", "_gpu"}

KNOWN_EXCEPTIONS = {
    (
        "synthesis/explain.py",
        "plotting",
    ): "`synthesize explain --draw` draws, and imports the viewer only then",
    ("synthesis/star_baseline.py", "certification"): "until the exact check has a package of its own",
}


def layers() -> list[set[str]]:
    """Return the names in each row of the table "Layers", the lowest layer first."""
    document = (REPOSITORY / "docs/conventions.md").read_text(encoding="utf-8")
    section = document.split("## Layers")[1].split("\n## ")[0]
    first_cells = re.findall(r"^\| (`.*?) \|", section, flags=re.MULTILINE)
    return [set(re.findall(r"`(\w+)`", cell)) for cell in first_cells]


def modules_imported_by(path: Path) -> set[str]:
    """Return the parts of `walkersim` that a file imports, also inside functions: "link", "config", ..."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module == "walkersim":
            names |= {f"walkersim.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
        elif isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
    return {name.split(".")[1] for name in names if name.startswith("walkersim.")}


def test_no_module_imports_its_own_or_a_higher_layer() -> None:
    rank = {name: number for number, names in enumerate(layers()) for name in names}
    wrong = set()
    for path in PACKAGE.rglob("*.py"):
        file = path.relative_to(PACKAGE)
        importer = file.parts[0].removesuffix(".py")
        if importer == "__init__":
            continue
        assert importer in rank, f"{importer} is missing in the table of layers in docs/conventions.md"
        for imported in modules_imported_by(path) - COMPILED - {importer}:
            if rank[imported] >= rank[importer]:
                wrong.add((file.as_posix(), imported))
    assert wrong == set(KNOWN_EXCEPTIONS)
