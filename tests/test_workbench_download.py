"""Exercise the host sink with real Web Streams, without modifying upstream."""
from pathlib import Path
import subprocess


def test_host_download_sink_streams_and_hands_off_safely():
    root = Path(__file__).resolve().parents[1]
    subprocess.run(['node', str(root/'tests/browser/workbench_download.cjs')], check=True, cwd=root)
