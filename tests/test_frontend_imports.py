"""Regression tests for the Streamlit entry-point import bootstrap.

The frontend entry point used to be called `app/frontend/app.py`. Because
`streamlit run` puts the script's own directory FIRST on sys.path, `import app`
then resolved to that *file* instead of the `app/` package, producing:

    ModuleNotFoundError: No module named 'app.frontend'; 'app' is not a package

Also asserts the frontend never imports a bare top-level module that could be
shadowed by a file inside app/frontend/.
"""
from __future__ import annotations

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "app" / "frontend"
ENTRY = FRONTEND / "streamlit_app.py"
PROFILE_VIEW = FRONTEND / "views" / "profile_view.py"


class TestEntryPoint:
    def test_entry_point_exists(self):
        assert ENTRY.is_file(), "frontend entry point is missing"

    def test_no_app_py_shadow_in_frontend(self):
        """A file named app.py inside app/frontend shadows the app/ package."""
        assert not (FRONTEND / "app.py").exists(), (
            "app/frontend/app.py would shadow the top-level `app` package "
            "because Streamlit puts the script directory first on sys.path"
        )

    def test_no_top_level_module_shadows_package(self):
        """No sibling file may share a name with a top-level package."""
        packages = {"app"}
        for path in FRONTEND.rglob("*.py"):
            assert path.stem not in packages, f"{path} shadows the `{path.stem}` package"

    def test_bootstrap_puts_root_first_and_drops_script_dir(self):
        source = ENTRY.read_text(encoding="utf-8")
        assert "sys.path = [str(_ROOT)]" in source or "sys.path.insert(0, str(_ROOT))" in source
        assert "sys.modules.pop" in source, "must evict a previously cached shadowed module"

    def test_entry_point_syntax_is_valid(self):
        ast.parse(ENTRY.read_text(encoding="utf-8"))


class TestImportUnderStreamlitPathOrder:
    """Reproduce Streamlit's sys.path layout in a fresh interpreter."""

    def _run(self, script: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True, text=True, cwd=str(ROOT), timeout=120,
        )

    def test_app_package_resolves_with_script_dir_first(self):
        """Exactly what `streamlit run` does: script dir at sys.path[0]."""
        script = f"""
import sys
sys.path.insert(0, {str(FRONTEND)!r})   # streamlit: script directory first
sys.path.append({str(ROOT)!r})           # project root, but LATER

# the bootstrap the entry point performs
HERE = {str(FRONTEND)!r}
ROOT = {str(ROOT)!r}
sys.path = [ROOT] + [p for p in sys.path if p not in (HERE, ROOT)]

import app as app_pkg
assert hasattr(app_pkg, "__path__"), "app must resolve to the package, not a file"
from app.frontend import theme
from app.frontend.api_client import Api
from app.frontend.components import ui
print("OK", app_pkg.__file__)
"""
        result = self._run(script)
        assert result.returncode == 0, result.stderr
        assert "OK" in result.stdout

    def test_eviction_recovers_from_a_cached_shadow(self, tmp_path):
        """If a bad import already cached a fake `app` module, the bootstrap must
        evict it so the real package still loads (survives Streamlit reruns)."""
        shadow = tmp_path / "app.py"
        shadow.write_text("X = 1  # a fake, non-package app module\n", encoding="utf-8")

        script = f"""
import sys, types
sys.path.insert(0, {str(tmp_path)!r})
import app                      # caches the fake, non-package module
assert not hasattr(app, "__path__")

# --- the entry-point bootstrap ---
HERE = {str(FRONTEND)!r}
ROOT = {str(ROOT)!r}
sys.path = [ROOT] + [p for p in sys.path if p not in (HERE, ROOT)]
shadowed = sys.modules.get("app")
if shadowed is not None and not hasattr(shadowed, "__path__"):
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        sys.modules.pop(name, None)

from app.frontend import theme
import app as app_pkg
assert hasattr(app_pkg, "__path__")
print("RECOVERED", app_pkg.__file__)
"""
        result = self._run(script)
        assert result.returncode == 0, result.stderr
        assert "RECOVERED" in result.stdout

    def test_importing_the_entry_point_module_does_not_crash(self):
        """Importing the entry point as a module must not raise.

        Streamlit's bare-mode warnings are expected; we only assert that no
        ModuleNotFoundError/ImportError escapes.
        """
        script = f"""
import sys
sys.path.insert(0, {str(FRONTEND)!r})
sys.path.append({str(ROOT)!r})
import importlib.util
spec = importlib.util.spec_from_file_location("sp_frontend_entry", {str(ENTRY)!r})
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)          # runs the bootstrap + streamlit calls
print("RAN")
"""
        result = self._run(script)
        assert "ModuleNotFoundError" not in result.stderr, result.stderr
        assert "is not a package" not in result.stderr, result.stderr
        assert result.returncode == 0, result.stderr[-2000:]
        assert "RAN" in result.stdout


class TestAllViewImports:
    def test_every_view_imports_cleanly(self):
        """Views must import with only the project root on sys.path."""
        modules = [
            "app.frontend.theme", "app.frontend.api_client",
            "app.frontend.components.ui",
            "app.frontend.views.dashboard_view", "app.frontend.views.profile_view",
            "app.frontend.views.search_view", "app.frontend.views.recommendations_view",
            "app.frontend.views.saved_view", "app.frontend.views.compare_view",
            "app.frontend.views.applications_view", "app.frontend.views.planner_view",
            "app.frontend.views.documents_view", "app.frontend.views.sop_view",
            "app.frontend.views.settings_view",
        ]
        script = (
            "import importlib\n"
            f"for m in {modules!r}:\n"
            "    importlib.import_module(m)\n"
            "print('ALL OK')\n"
        )
        result = subprocess.run([sys.executable, "-c", script], capture_output=True,
                                text=True, cwd=str(ROOT), timeout=120)
        assert result.returncode == 0, result.stderr
        assert "ALL OK" in result.stdout


class TestUiCopyRules:
    """The UI is a student-facing product: internal implementation vocabulary
    (agent names, protocols, framework names) must never leak into it."""

    FRONTEND_FILES = [ENTRY, FRONTEND / "theme.py", FRONTEND / "components" / "ui.py",
                      *sorted((FRONTEND / "views").glob("*_view.py"))]
    BANNED = ["langgraph", "agent 1", "agent 2", "research agent", "planning agent",
              "a2a protocol", "mcp transport", "mcp tool"]

    def test_no_internal_vocabulary_in_user_facing_strings(self):
        import re
        offenders = []
        for path in self.FRONTEND_FILES:
            # ignore comments/docstrings: strip them before checking
            src = path.read_text(encoding="utf-8")
            src = re.sub(r'""".*?"""', "", src, flags=re.S)
            src = re.sub(r"'''.*?'''", "", src, flags=re.S)
            src = re.sub(r"#.*", "", src)
            low = src.lower()
            for term in self.BANNED:
                if term in low:
                    offenders.append((path.name, term))
        assert not offenders, f"internal vocabulary leaked into the UI: {offenders}"

    def test_landing_page_exists_for_signed_out_visitors(self):
        source = ENTRY.read_text(encoding="utf-8")
        assert "def render_landing" in source
        assert "render_landing()" in source
        # signed-out branch must render the landing page, not the auth wall.
        # `main()` asks the shared session helper rather than poking
        # st.session_state directly, so accept either form.
        signed_out_guard = (
            'if not st.session_state.get("token"):\n        render_landing()' in source
            or "if not session.is_signed_in():\n        render_landing()" in source
        )
        assert signed_out_guard, "the signed-out branch no longer renders the landing page"

    def test_sidebar_nav_uses_state_preserving_buttons(self):
        """<a href> reloads the page and wipes the Streamlit session (logs the
        student out). Navigation must be st.button keyed nav_*."""
        source = ENTRY.read_text(encoding="utf-8")
        assert 'key=f"nav_{key}"' in source
        assert "sp-nav\">" not in source, "raw <a href> nav was reintroduced"


class TestComponentContracts:
    def test_program_card_is_a_complete_wrapped_card(self):
        from app.frontend.components import ui
        html = ui.program_card_html({"name": "MSc CS", "university_name": "Sapienza",
                                     "country": "Italy", "degree_level": "Masters",
                                     "field": "Computer Science", "annual_tuition": 2900,
                                     "currency": "EUR"})
        assert html.startswith('<div class="sp-card">') and html.endswith("</div>")
        assert html.count('class="sp-card"') == 1

    def test_program_card_hides_absent_match_facts(self):
        """A saved programme has no score snapshot — never render '0.0 / 100'."""
        from app.frontend.components import ui
        program = {"name": "MSc CS", "university_name": "Padova", "country": "Italy",
                   "degree_level": "Masters", "field": "CS", "annual_tuition": 2700,
                   "currency": "EUR"}
        without = ui.program_card_html(program, {"bucket": None})
        assert "Match score" not in without
        assert "Est. total / year" not in without
        with_rec = ui.program_card_html(
            program, {"score": 96.9, "bucket": "safer", "eligibility": "eligible",
                      "estimated_annual_cost": 9000, "cost_currency": "EUR"})
        assert "Match score" in with_rec and "96.9 / 100" in with_rec

    def test_stat_compact_variant_is_available(self):
        from app.frontend.components import ui
        assert "sp-stat-value-sm" in ui.stat("Status", "Preparing documents", compact=True)
        assert "sp-stat-value-sm" not in ui.stat("Status", "Preparing documents")

    def test_program_card_renders_no_empty_pills(self):
        """A saved programme carries a bucket but no eligibility — don't render
        an empty pill for the missing value."""
        from app.frontend.components import ui
        program = {"name": "MSc CS", "university_name": "Padova", "country": "Italy",
                   "degree_level": "Masters", "field": "CS", "annual_tuition": 2700,
                   "currency": "EUR"}
        html = ui.program_card_html(program, {"bucket": None})
        # an empty pill would be <span class="sp-pill grey"></span>
        assert '<span class="sp-pill grey"></span>' not in html
        assert "sp-pill grey\"> </span>" not in html


class TestProfilePageContracts:
    """Guards for the profile wizard's form behaviour."""

    def test_profile_view_never_reassigns_a_widget_key(self):
        """Writing st.session_state["p_*"] after the widget exists raises
        StreamlitWidgetAlreadyInstantiatedError and silently breaks the Save
        button (the whole render aborts before the API call)."""
        import re
        source = PROFILE_VIEW.read_text(encoding="utf-8")
        assignments = re.findall(r'st\.session_state\[["\']p_[a-z_]+["\']\]\s*=', source)
        assert not assignments, f"widget key reassigned: {assignments}"

    def test_profile_view_marks_the_five_required_fields(self):
        source = PROFILE_VIEW.read_text(encoding="utf-8")
        for label in ("Degree *", "Major / field of study *", "CGPA / percentage *",
                      "Desired degree *", "Preferred field of study *"):
            assert label in source, f"required field label missing: {label}"

    def test_profile_view_exposes_save_and_continue(self):
        source = PROFILE_VIEW.read_text(encoding="utf-8")
        assert "Save & continue" in source
        assert "_form_actions" in source

    def test_profile_view_shows_a_saved_readback(self):
        source = PROFILE_VIEW.read_text(encoding="utf-8")
        assert "Saved on your account" in source
        assert "sp-recap-row" in source
