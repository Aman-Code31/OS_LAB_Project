"""Test package. Logs go to a temp dir so tests never pollute outputs/logs/osim.log."""
import os
import tempfile

os.environ.setdefault("OSIM_LOG_DIR", tempfile.mkdtemp(prefix="osim_test_logs_"))
