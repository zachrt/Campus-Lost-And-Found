import ast
import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent


def count_code_loc(path: Path) -> int:
    lines = path.read_text(encoding="utf-8").splitlines()
    return sum(1 for line in lines if line.strip() and not line.strip().startswith("#"))


def analyze_file(path: Path) -> Dict[str, object]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: List[str] = []
    classes = 0
    functions = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            imports.append(mod)
        elif isinstance(node, ast.ClassDef):
            classes += 1
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions += 1

    return {
        "file": str(path.relative_to(ROOT)),
        "code_loc": count_code_loc(path),
        "classes": classes,
        "functions": functions,
        "imports": sorted(set(imports)),
        "import_count": len(set(imports)),
    }


def main() -> None:
    targets = [
        ROOT / "intake" / "app.py",
        ROOT / "search" / "app.py",
        ROOT / "db" / "storage.py",
    ]
    report = [analyze_file(p) for p in targets if p.exists()]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()