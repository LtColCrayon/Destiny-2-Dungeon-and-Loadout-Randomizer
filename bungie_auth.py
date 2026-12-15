import datetime
import http.server
import json
import os
import ssl
import sys
import time
import urllib.parse
import webbrowser
import requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from dotenv import load_dotenv

BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

PUBLIC_CLIENT_ID = "57593"
PUBLIC_API_KEY = "0590de51a8e04a39bc5a264446c1547f"

CLIENT_ID = os.getenv("BUNGIE_CLIENT_ID", PUBLIC_CLIENT_ID).strip()
API_KEY = os.getenv("BUNGIE_API_KEY", PUBLIC_API_KEY).strip()

TOKEN_FILE = os.path.join(BASE_DIR, "bungie_tokens.json")
CERT_FILE = os.path.join(BASE_DIR, "localhost.pem")
KEY_FILE = os.path.join(BASE_DIR, "localhost-key.pem")

HOST = "https://www.bungie.net"
AUTH_URL = HOST + "/en/OAuth/Authorize"
TOKEN_URL = HOST + "/Platform/App/OAuth/token/"

def get_api_key() -> str:
    if not API_KEY:
        raise RuntimeError("BUNGIE_API_KEY is missing.")
    return API_KEY

def ensure_local_ssl_cert():
    if os.path.exists(CERT_FILE) and os.path.exists(KEY_FILE):
        return

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3650))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .sign(key, hashes.SHA256())
    )

    with open(KEY_FILE, "wb") as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        ))
    with open(CERT_FILE, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))

def wait_for_oauth_code(port: int = 8080) -> str:
    ensure_local_ssl_cert()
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

    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "client_id": CLIENT_ID,
        },
        headers={
            "X-API-Key": get_api_key(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    resp.raise_for_status()
    tokens = resp.json()
    tokens["obtained_at"] = time.time()

    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        json.dump(tokens, f, indent=2)
    return tokens

def get_valid_access_token() -> str:
    try:
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            tokens = json.load(f)
    except FileNotFoundError:
        tokens = authorize_new_user()

    if time.time() > tokens["obtained_at"] + tokens["expires_in"] - 60:
        if "refresh_token" in tokens:
            resp = requests.post(
                TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": tokens["refresh_token"],
                    "client_id": CLIENT_ID,
                },
                headers={
                    "X-API-Key": get_api_key(),
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            resp.raise_for_status()
            tokens = resp.json()
            tokens["obtained_at"] = time.time()
            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                json.dump(tokens, f, indent=2)
        else:
            tokens = authorize_new_user()

    return tokens["access_token"]
