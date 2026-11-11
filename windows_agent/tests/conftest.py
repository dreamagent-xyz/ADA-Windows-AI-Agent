import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="ada_test_"))

from tests import winstubs  # noqa: E402

winstubs.install()

collect_ignore = ["smoke_robot_window.py", "smoke_app_flow.py"]
if sys.platform != "win32":
    collect_ignore += ["test_os_control.py", "test_hybrid_visual.py", "test_token_manager.py"]
