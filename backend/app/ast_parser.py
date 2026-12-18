"""Parse Python and JavaScript-family files with Tree-sitter."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
import re
from typing import Any

import tree_sitter
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript


class ASTParser:
    """Extract lightweight code structure and resolve imports between tracked files."""

    PYTHON_LANGUAGE = tree_sitter.Language(tree_sitter_python.language())
    JAVASCRIPT_LANGUAGE = tree_sitter.Language(tree_sitter_javascript.language())
    TYPESCRIPT_LANGUAGE = tree_sitter.Language(tree_sitter_typescript.language_typescript())
    TSX_LANGUAGE = tree_sitter.Language(tree_sitter_typescript.language_tsx())
    PYTHON_EXTENSIONS = {".py"}
    JAVASCRIPT_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
    RESOLVABLE_EXTENSIONS = (".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")

    def __init__(self) -> None:
        self._parsers = {
            "python": tree_sitter.Parser(self.PYTHON_LANGUAGE),
            "javascript": tree_sitter.Parser(self.JAVASCRIPT_LANGUAGE),
            "typescript": tree_sitter.Parser(self.TYPESCRIPT_LANGUAGE),
            "tsx": tree_sitter.Parser(self.TSX_LANGUAGE),
        }

    @staticmethod
    def _text(node: Any, source: bytes) -> str:
        return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

    @staticmethod
    def _unwrap_decorated(node: Any) -> Any:
        while node.type == "decorated_definition":
            definition = next(
                (child for child in node.named_children if child.type.endswith("_definition")),
                None,
            )
            if definition is None:
                break
            node = definition
        return node

    @classmethod
    def _python_details(cls, root: Any, source: bytes) -> tuple[list[str], list[str], list[str]]:
        functions: list[str] = []
        classes: list[str] = []
        imports: list[str] = []

        def node_name(node: Any) -> str | None:
            name = node.child_by_field_name("name")
            return cls._text(name, source) if name is not None else None

        for child in root.named_children:
            statement = cls._unwrap_decorated(child)
            if statement.type == "function_definition":
                name = node_name(statement)
                if name:
                    functions.append(name)
            elif statement.type == "class_definition":
                name = node_name(statement)
                if name:
                    classes.append(name)
                body = statement.child_by_field_name("body")
                if body is not None:
                    for member in body.named_children:
                        method = cls._unwrap_decorated(member)
                        if method.type == "function_definition":
                            method_name = node_name(method)
                            if method_name:
                                functions.append(method_name)

        for node in cls._walk(root):
            if node.type == "import_statement":
                text = cls._text(node, source).strip()
                payload = re.sub(r"^import\s+", "", text, count=1).split("#", 1)[0]
                for item in payload.split(","):
                    module = re.split(r"\s+as\s+", item.strip(), maxsplit=1)[0].strip()
                    if module:
                        imports.append(module)
            elif node.type == "import_from_statement":
                text = cls._text(node, source).strip()
                match = re.match(r"from\s+(.+?)\s+import\b", text, re.DOTALL)
                if match:
                    module = match.group(1).strip()
                    if module:
                        imports.append(module)
                        imported_names = re.search(r"\bimport\s+(.+)$", text, re.DOTALL)
                        if imported_names:
                            names = imported_names.group(1).strip().strip("()").split(",")
                            for imported_name in names:
                                name = re.split(r"\s+as\s+", imported_name.strip(), maxsplit=1)[0]
                                name = name.strip()
                                if name and name != "*":
                                    combined = f"{module.rstrip('.')}.{name}" if module.strip(".") else f"{module}{name}"
                                    imports.append(combined)

        source_text = source.decode("utf-8", errors="replace")
        for match in re.finditer(r"(?m)^\s*import\s+([^\s#]+)", source_text):
            module = match.group(1).split(",", 1)[0]
            module = re.split(r"\s+as\s+", module, maxsplit=1)[0].strip()
            if module and module not in imports:
                imports.append(module)
        for match in re.finditer(r"(?m)^\s*from\s+([.\w]+)\s+import\b", source_text):
            module = match.group(1).strip()
            if module and module not in imports:
                imports.append(module)
        return functions, classes, imports

    @classmethod
    def _javascript_details(cls, root: Any, source: bytes) -> tuple[list[str], list[str], list[str]]:
        functions: list[str] = []
        classes: list[str] = []
        imports: list[str] = []

        def name_of(node: Any) -> str | None:
            name = node.child_by_field_name("name")
            if name is not None:
                return cls._text(name, source)
            # Method definitions use the property field in the JS grammar.
            name = node.child_by_field_name("property")
            if name is not None:
                return cls._text(name, source)
            return None

        def visit_top_level(node: Any) -> None:
            # Export declarations wrap their actual declaration in the grammar.
            if node.type in {"export_statement", "statement_block"}:
                for child in node.named_children:
                    visit_top_level(child)
            elif node.type in {"function_declaration", "generator_function_declaration"}:
                name = name_of(node)
                if name:
                    functions.append(name)
            elif node.type in {"class_declaration", "class"}:
                name = name_of(node)
                if name:
                    classes.append(name)
                body = node.child_by_field_name("body")
                if body is not None:
                    for member in body.named_children:
                        if member.type == "method_definition":
                            method_name = name_of(member)
                            if method_name:
                                functions.append(method_name)

        for child in root.named_children:
            visit_top_level(child)

        for node in cls._walk(root):
            if node.type == "import_statement":
                source_node = node.child_by_field_name("source")
                if source_node is not None:
                    imports.append(cls._string_value(cls._text(source_node, source)))
            elif node.type == "call_expression":
                function = node.child_by_field_name("function")
                arguments = node.child_by_field_name("arguments")
                if function is not None and cls._text(function, source) == "require" and arguments:
                    string_node = next(
                        (child for child in arguments.named_children if child.type == "string"),
                        None,
                    )
                    if string_node is not None:
                        imports.append(cls._string_value(cls._text(string_node, source)))

        source_text = source.decode("utf-8", errors="replace")
        import_patterns = (
            r"\bimport\s+(?:[\w$*{},\s]+?\s+from\s*)?['\"]([^'\"]+)['\"]",
            r"\brequire\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
        )
        for pattern in import_patterns:
            for match in re.finditer(pattern, source_text):
                module = match.group(1).strip()
                if module and module not in imports:
                    imports.append(module)
        return functions, classes, imports

    @staticmethod
    def _walk(root: Any):
        stack = [root]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(reversed(node.named_children))

    @staticmethod
    def _string_value(value: str) -> str:
        value = value.strip()
        if len(value) >= 2 and value[0] in {"'", '"', "`"} and value[-1] == value[0]:
            return value[1:-1]
        return value

    @classmethod
    def _resolve_import(
        cls, importer: str, raw_import: str, tracked_paths: list[tuple[str, str]]
    ) -> str | None:
        """Resolve a module string to a tracked repository-relative file."""
        raw = raw_import.strip().replace("\\", "/")
        if not raw:
            return None

        importer_path = PurePosixPath(importer)
        is_relative = raw.startswith(".")
        if raw.startswith("."):
            if importer_path.suffix.lower() == ".py":
                # Python leading dots count package levels: .x is beside this module,
                # while ..x moves to the parent package.
                level = len(raw) - len(raw.lstrip("."))
                remainder = raw[level:].replace(".", "/")
                directory = importer_path.parent
                for _ in range(max(0, level - 1)):
                    directory = directory.parent
                base = str(directory / remainder) if remainder else str(directory)
            else:
                relative_path = importer_path.parent.joinpath(raw)
                if relative_path.suffix.lower() in {".js", ".jsx", ".ts", ".tsx"}:
                    relative_path = relative_path.with_suffix("")
                base = str(relative_path)
        elif raw.startswith("/"):
            base = raw.lstrip("/")
        else:
            # Dotted Python imports map to path components; slash imports stay intact.
            base = raw.replace(".", "/") if "/" not in raw else raw

        base_path = PurePosixPath(base)
        candidates: list[str] = []
        if is_relative and importer_path.suffix.lower() != ".py":
            js_extensions = (".ts", ".tsx", ".js", ".jsx")
            candidates.extend(str(base_path) + suffix for suffix in js_extensions)
            candidates.extend(str(base_path / ("index" + suffix)) for suffix in js_extensions)
        elif base_path.suffix:
            candidates.append(str(base_path))
        else:
            candidates.extend(str(base_path) + suffix for suffix in cls.RESOLVABLE_EXTENSIONS)
            candidates.extend(
                str(base_path / ("index" + suffix)) for suffix in cls.RESOLVABLE_EXTENSIONS
            )
            candidates.append(str(base_path / "__init__.py"))

        # Relative imports are rooted beside the importing file. Python absolute imports
        # are often expressed without the repository's leading directory, so suffix
        # matching also supports forms such as app.utils -> backend/app/utils.py.
        normalized_candidates = {c.replace("\\", "/").lstrip("./") for c in candidates}
        for original, normalized in tracked_paths:
            path = normalized.lstrip("./")
            if path in normalized_candidates:
                return original
            if any(path.endswith("/" + candidate) for candidate in normalized_candidates):
                return original

        # Python's "from package import module" may point to a package and name a
        # submodule only through the combined dotted path. Match each possible suffix.
        if not is_relative and "/" not in raw_import:
            dotted = raw_import.replace(".", "/")
            for original, normalized in tracked_paths:
                path = normalized.lstrip("./")
                if path.rsplit(".", 1)[0].endswith(dotted):
                    return original
        return None

    def parse_repository(self, repo_path: str, tracked_files: list[str]) -> dict:
        """Parse each tracked file and map imports to files in the tracked file set."""
        root = Path(repo_path).resolve()
        tracked_paths: list[tuple[str, str]] = []
        for filepath in tracked_files:
            normalized = filepath.replace("\\", "/")
            tracked_paths.append((filepath, normalized))

        parsed: dict[str, dict[str, Any]] = {}
        raw_imports_by_file: dict[str, list[str]] = {}

        for filepath in tracked_files:
            result: dict[str, Any] = {
                "loc": 0,
                "functions": [],
                "classes": [],
                "internal_imports": [],
            }
            parsed[filepath] = result
            try:
                # Keep paths inside the repository even if caller supplied an absolute path.
                candidate = (root / filepath).resolve()
                candidate.relative_to(root)
                source = candidate.read_bytes()
                result["loc"] = sum(1 for line in source.splitlines() if line.strip())
                suffix = candidate.suffix.lower()
                if suffix in self.PYTHON_EXTENSIONS:
                    language = self.PYTHON_LANGUAGE
                    parser = self._parsers["python"]
                    detail_fn = self._python_details
                elif suffix in self.JAVASCRIPT_EXTENSIONS:
                    if suffix == ".tsx":
                        language = self.TSX_LANGUAGE
                        parser = self._parsers["tsx"]
                    elif suffix == ".ts":
                        language = self.TYPESCRIPT_LANGUAGE
                        parser = self._parsers["typescript"]
                    else:
                        language = self.JAVASCRIPT_LANGUAGE
                        parser = self._parsers["javascript"]
                    detail_fn = self._javascript_details
                else:
                    raw_imports_by_file[filepath] = []
                    continue

                # Parser.set_language remains available across supported versions and
                # allows this instance to reuse its parser for both grammars.
                if parser.language != language:
                    parser.language = language
                tree = parser.parse(source)
                functions, classes, raw_imports = detail_fn(tree.root_node, source)
                result["functions"] = functions
                result["classes"] = classes
                raw_imports_by_file[filepath] = raw_imports
            except (OSError, UnicodeError, ValueError, TypeError):
                # A missing, unreadable, or malformed file should not stop the scan.
                raw_imports_by_file[filepath] = []
            except Exception:
                # Tree-sitter can reject malformed input; isolate unexpected parser
                # failures to this file and continue with the rest of the repository.
                raw_imports_by_file[filepath] = []

        for filepath, raw_imports in raw_imports_by_file.items():
            resolved: list[str] = []
            for raw_import in raw_imports:
                target = self._resolve_import(filepath.replace("\\", "/"), raw_import, tracked_paths)
                if target is not None and target != filepath and target not in resolved:
                    resolved.append(target)
            parsed[filepath]["internal_imports"] = resolved

        return parsed
