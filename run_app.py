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

    web_mode = "--web" in sys.argv or os.getenv("BUNGIE_WEB_MODE", "0").strip() == "1"

    if web_mode:
        os.environ["BUNGIE_WEB_MODE"] = "1"
        os.environ.setdefault("BUNGIE_REDIRECT_URI", "https://d2dungeonrando.hatworks.net")
        sys.argv = [
            "streamlit",
            "run",
            resolve_path("app.py"),
            "--global.developmentMode=false",
            "--server.headless=true",
            "--server.port=8501",
            "--server.address=127.0.0.1",
            "--server.enableCORS=false",
            "--server.enableXsrfProtection=false",
        ]
    else:
        sys.argv = [
            "streamlit",
            "run",
            resolve_path("app.py"),
            "--global.developmentMode=false",
            "--server.headless=false",
        ]

    sys.exit(stcli.main())
