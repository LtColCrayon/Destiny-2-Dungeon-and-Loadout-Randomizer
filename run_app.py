import os
import sys
from streamlit.web import cli as stcli

def resolve_path(path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, path)

if __name__ == "__main__":
    app_dir = resolve_path("")
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)

    sys.argv = [
        "streamlit",
        "run",
        resolve_path("app.py"),
        "--global.developmentMode=false",
        "--server.headless=false",
    ]
    sys.exit(stcli.main())
