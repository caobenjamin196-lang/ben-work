"""Exercise the app's reload logic without starting Streamlit or a database."""
import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import sys


class RecipeReload(unittest.TestCase):
    def test_tables_invalidate_cache_and_dependencies_reload_first(self):
        source = Path(__file__).with_name("app.py").read_text(encoding="utf8")
        tree = ast.parse(source)
        tree.body = [n for n in tree.body if
                     (isinstance(n, ast.FunctionDef) and n.name == "_reload_data_modules") or
                     (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "OUR_MODULES" for t in n.targets))]
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "app.py"
            app.touch()
            namespace = dict(__file__=str(app), sys=sys, nutrition=Mock())
            exec(compile(tree, str(app), "exec"), namespace)
            order = namespace["OUR_MODULES"]
            for consumer, dependency in (("cn_index", "cn_library"), ("recipe_preview", "portion_query"),
                                         ("regional_catalog", "six_cuisines"), ("regional_catalog", "rio"),
                                         ("regional_catalog", "latam_recipes"), ("regional_catalog", "chain_menu"),
                                         ("lessons", "chain_menu"), ("meal_parse", "lessons"), ("chain_menu", "cooking"),
                                         ("home_dish", "cn_library"), ("record_page", "moves"), ("record_page", "home_dish")):
                self.assertLess(order.index(dependency), order.index(consumer))
            modules = {name: Mock() for name in order}
            namespace["nutrition"] = modules["nutrition"]
            refresh = namespace["_reload_data_modules"]
            with patch.dict(sys.modules, modules), patch("importlib.reload") as reload:
                refresh()
                reload.reset_mock()
                refresh()
                reload.assert_not_called()
                for table in ("cn_map.txt", "cn_recipes.psv", "cn_index.psv", "regional_catalog.psv",
                              "rio_sources.json", "six_sources.json", "regional_sources.json", "sr_legacy.json.gz"):
                    (app.parent / table).touch()
                    refresh()
                    reload.assert_any_call(modules["record_page"])
                    reload.reset_mock()
