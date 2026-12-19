"""
Import this first in every test module: points the shared data folder at a
throwaway temp dir so tests never read, overwrite or delete the user's real
settings (position, design, API key) in %APPDATA%\\GeminiWidget.
"""

import atexit
import os
import shutil
import tempfile

if not os.environ.get("GEMINI_WIDGET_DATA_DIR"):
    _tmp = tempfile.mkdtemp(prefix="gemini_widget_test_")
    os.environ["GEMINI_WIDGET_DATA_DIR"] = _tmp
    atexit.register(shutil.rmtree, _tmp, True)

import layout  # noqa: E402

# widgets rewrite the committed default_layout.json on save; keep tests away from it
layout.LAYOUT_FILE = os.path.join(os.environ["GEMINI_WIDGET_DATA_DIR"], "default_layout.json")
