"""Run with python run_qa.py from the repo. No production settings needed."""
import os
from pathlib import Path
import sys
import qa_local


def configure():
    for key, value in qa_local.ENV.items():
        os.environ.setdefault(key, value)
    os.environ["no_grpc_proxy"] = "127.0.0.1,localhost"
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    qa_local.require_local()


if __name__ == "__main__":
    configure()
    os.chdir(Path(__file__).resolve().parent)
    os.execv(sys.executable, [sys.executable, "-m", "streamlit", "run", "app.py",
                             "--server.address=127.0.0.1", "--server.port=8512",
                             "--server.headless=true", "--browser.gatherUsageStats=false"])
