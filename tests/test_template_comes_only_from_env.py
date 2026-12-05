"""The suite finds its template ONLY through KIRBY_COST_HDT.

conftest.py used to fall back to an untracked ``HERODesignerSource/
template/Main6E.hdt`` in the checkout when the variable was unset. That is a
silent default (Peter's no-defaults rule): a run with the variable unset was
not a "no template" run on any machine holding that folder, so the CI-shaped
run could not be reproduced locally. Found 2026-12-05.

The check imports a copy of conftest from a scratch repository root that
DOES hold that folder, with the variable unset, so it means the same thing on
every machine (CI has no such folder, so checking the real root would pass
vacuously there).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

_TESTS = Path(__file__).resolve().parent


def test_conftest_ignores_a_template_folder_in_the_checkout(tmp_path):
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    for name in ("__init__.py", "conftest.py", "corpus.py"):
        shutil.copy(_TESTS / name, root / "tests" / name)
    template = root / "HERODesignerSource" / "template" / "Main6E.hdt"
    template.parent.mkdir(parents=True)
    template.write_text("<TEMPLATE />")

    env = {k: v for k, v in os.environ.items() if k != "KIRBY_COST_HDT"}
    env["PYTHONPATH"] = str(root)
    probe = ("import os, tests.conftest as c; "
             "print(c.TEMPLATE_CONFIGURED, os.environ.get('KIRBY_COST_HDT'))")
    out = subprocess.run([sys.executable, "-c", probe], cwd=root, env=env,
                         capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["False", "None"]
