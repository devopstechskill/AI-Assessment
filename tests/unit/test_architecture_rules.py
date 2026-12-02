import ast
import unittest
from pathlib import Path

PACKAGE_ROOT = Path(__file__).parents[2] / "course_registration"


class ArchitectureRulesTest(unittest.TestCase):
    def test_cli_does_not_depend_on_composition_or_persistence(self) -> None:
        imports = _imports("cli.py")

        self.assertFalse(
            {
                "course_registration.bootstrap",
                "course_registration.repository",
                "course_registration.clock",
                "course_registration.models",
            }
            & imports
        )

    def test_services_do_not_depend_on_transport_or_composition(self) -> None:
        imports = _imports("services.py")

        self.assertFalse(
            {
                "course_registration.cli",
                "course_registration.bootstrap",
                "course_registration.cli_errors",
            }
            & imports
        )

    def test_domain_and_repository_do_not_depend_on_upper_layers(self) -> None:
        forbidden = {
            "course_registration.services",
            "course_registration.cli",
            "course_registration.bootstrap",
            "course_registration.cli_errors",
            "course_registration.results",
        }
        for module in ("models.py", "repository.py"):
            with self.subTest(module=module):
                self.assertFalse(forbidden & _imports(module))


def _imports(filename: str) -> set[str]:
    tree = ast.parse((PACKAGE_ROOT / filename).read_text(encoding="utf-8"))
    imported_modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported_modules.add(node.module)
    return imported_modules
