import http.server
import json
import os
import ssl
import sys
import time
import urllib.parse
import webbrowser
import requests
from dotenv import load_dotenv

BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
BUNDLE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)

load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

PUBLIC_CLIENT_ID = "57593"
PUBLIC_API_KEY = "0590de51a8e04a39bc5a264446c1547f"

CLIENT_ID = os.getenv("BUNGIE_CLIENT_ID", PUBLIC_CLIENT_ID).strip()
API_KEY = os.getenv("BUNGIE_API_KEY", PUBLIC_API_KEY).strip()

WEB_MODE = os.getenv("BUNGIE_WEB_MODE", "0").strip().lower() in ("1", "true", "yes")
WEB_REDIRECT_URI = os.getenv("BUNGIE_REDIRECT_URI", "https://d2dungeonrando.hatworks.net").strip()

TOKEN_FILE = os.path.join(BASE_DIR, "bungie_tokens.json")
CERT_FILE = os.path.join(BUNDLE_DIR, "localhost.pem")
KEY_FILE = os.path.join(BUNDLE_DIR, "localhost-key.pem")

HOST = "https://www.bungie.net"
AUTH_URL = HOST + "/en/OAuth/Authorize"
TOKEN_URL = HOST + "/Platform/App/OAuth/token/"


def get_api_key() -> str:
    if not API_KEY:
        raise RuntimeError("BUNGIE_API_KEY is missing.")
    return API_KEY


def is_web_mode() -> bool:
    return WEB_MODE


def get_web_auth_url(state: str = "fireteam") -> str:
    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": WEB_REDIRECT_URI,
        "state": state,
    }
    return f"{AUTH_URL}?{urllib.parse.urlencode(params)}"


def _exchange_code(code: str, include_redirect_uri: bool = False) -> dict:
    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": CLIENT_ID,
    }
    if include_redirect_uri:
        payload["redirect_uri"] = WEB_REDIRECT_URI

    resp = requests.post(
        TOKEN_URL,
        data=payload,
        headers={
            "X-API-Key": get_api_key(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        timeout=15,
    )
    resp.raise_for_status()
    tokens = resp.json()
    tokens["obtained_at"] = time.time()
    return tokens


def _refresh_tokens(refresh_token: str) -> dict:
    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": CLIENT_ID,
        },
        headers={
            "X-API-Key": get_api_key(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        timeout=15,
    )
    resp.raise_for_status()
    tokens = resp.json()
    tokens["obtained_at"] = time.time()
    return tokens


def handle_web_oauth_callback() -> dict | None:
    import streamlit as st

    if "bungie_tokens" in st.session_state:
        return st.session_state["bungie_tokens"]

    code = st.query_params.get("code")
    if code:
        tokens = _exchange_code(code, include_redirect_uri=False)
        st.session_state["bungie_tokens"] = tokens
        st.query_params.clear()
        st.rerun()

    return None


def wait_for_oauth_code(port: int = 8080) -> str:
    captured_code = None

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal captured_code
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/callback":
                params = urllib.parse.parse_qs(parsed.query)
                captured_code = params.get("code", [None])[0]

                self.send_response(200)
                self.send_header("Content-type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h2>Authorization complete! You can close this tab and return to the app.</h2>")
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            pass

    server = http.server.HTTPServer(("localhost", port), CallbackHandler)
    server.timeout = 1
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)
    server.socket = context.wrap_socket(server.socket, server_side=True)

    while captured_code is None:
        server.handle_request()

    server.server_close()
    return captured_code


def authorize_new_user() -> dict:
    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
    webbrowser.open(url)

    code = wait_for_oauth_code(port=8080)
    tokens = _exchange_code(code, include_redirect_uri=False)

    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(tokens, f, indent=2)
    return tokens


def get_valid_access_token() -> str:
    if WEB_MODE:
        import streamlit as st

        tokens = st.session_state.get("bungie_tokens")
        if not tokens:
            raise RuntimeError("User is not authenticated in this browser session.")

        if time.time() > tokens["obtained_at"] + tokens["expires_in"] - 60:
            if "refresh_token" in tokens:
                tokens = _refresh_tokens(tokens["refresh_token"])
                st.session_state["bungie_tokens"] = tokens
            else:
                del st.session_state["bungie_tokens"]
                raise RuntimeError("Session expired. Please log in again.")

        return tokens["access_token"]

    try:
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            tokens = json.load(f)
    except FileNotFoundError:
        tokens = authorize_new_user()

    if time.time() > tokens["obtained_at"] + tokens["expires_in"] - 60:
        if "refresh_token" in tokens:
            tokens = _refresh_tokens(tokens["refresh_token"])
            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                json.dump(tokens, f, indent=2)
        else:
            tokens = authorize_new_user()

    return tokens["access_token"]
