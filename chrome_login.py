#!/usr/bin/env python3
"""
AsadSave - "Chrome se YouTube Login" module (ikattha update ke liye, local).

Masla: Chrome/Edge ki cookies Windows par app-bound encryption se band
hain, yt-dlp unhein parh nahi sakta ("Failed to decrypt with DPAPI"),
chahe Chrome mein YouTube login open ho. Ye Google ki security hai,
is ko todna na mumkin hai na sahi.

Hal (ye module): AsadSave Chrome/Edge ko apne ALAG profile folder ke
saath kholta hai (--user-data-dir + --remote-debugging-port=0, sirf
127.0.0.1). User us window mein ek dafa apne account se YouTube login
karta hai. Phir AsadSave live session se CDP (Storage.getCookies) ke
zariye cookies parh kar Netscape cookies.txt bana kar sirf user ke PC
par save karta hai. DPAPI decryption ki zaroorat nahi parti kyunke
cookies browser ke andar se decrypted milti hain. Download ke waqt ye
saved login fallback tartib mein try hota hai (integration notes dekhen).

Sach limits (user ko saaf batana hai):
- Alag profile hai, ek dafa dobara login karna hoga. Purane Chrome
  profile ka login khud nahi uthayega.
- Cookies file login ke barabar hai: sirf user ke PC par rehti hai,
  kahin upload nahi hoti. "Login hatao" se file + profile dono delete.
- Apna hi account use karen, sirf apni/permission wali video ke liye.
  YouTube account band karne ka risk yt-dlp docs mein likha hai.
- IP bohat flagged ho to login ke baad bhi bot check aa sakta hai.
  100% guarantee nahi hai.

Sirf Python standard library use hoti hai (koi nayi dependency nahi),
taake PyInstaller onefile build waisi hi rahe. CDP ke liye chhota sa
WebSocket client isi file mein hai.

Ye module akela kuch live nahi karta: asadsave.py mein merge karne ka
tareeqa INTEGRATION_NOTES.md mein hai.
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

# Login window yahan khulegi: seedha YouTube sign-in, login ke baad
# youtube.com par wapas aa jata hai.
LOGIN_URL = "https://accounts.google.com/ServiceLogin?service=youtube&continue=https://www.youtube.com/"

PROFILE_DIR_NAME = "chrome-login-profile"
COOKIES_FILE_NAME = "chrome-login-cookies.txt"

# Sirf ye domains save hote hain (privacy: baaki sites ki cookies
# bilkul nahi uthayi jateen). YouTube login cookies .youtube.com aur
# .google.com par hoti hain.
ALLOWED_COOKIE_DOMAINS = ("youtube.com", "google.com", "youtube-nocookie.com")

# In mein se koi cookie mojood ho to samjho login ho gaya hai.
LOGIN_COOKIE_NAMES = ("SAPISID", "__Secure-3PSID", "__Secure-1PSID",
                      "LOGIN_INFO", "SID")

# Settings screen par dikhane ke liye saaf warning (Roman Urdu).
LOGIN_RISK_NOTE = (
    "Ye login sirf aap ke PC par save hota hai, kahin upload nahi hota. "
    "Apna hi account use karen aur sirf apni ya permission wali video "
    "download karen. YouTube account par pabandi ka risk ho sakta hai, "
    "aur login ke baad bhi har video ki guarantee nahi hai."
)


class ChromeLoginError(Exception):
    """User ko dikhane layak saaf Roman Urdu error."""


# ----------------------------------------------------------------------
# Jagah (paths)
# ----------------------------------------------------------------------

def default_app_data_dir() -> Path:
    """asadsave.py ke app_data_dir() jaisa hi; merge ke waqt wahi
    function pass karna behtar hai taake ek hi jagah rahe."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path.home() / ".config"
    d = base / "AsadSave"
    d.mkdir(parents=True, exist_ok=True)
    return d


def profile_dir(app_data=None) -> Path:
    return Path(app_data or default_app_data_dir()) / PROFILE_DIR_NAME


def cookies_path(app_data=None) -> Path:
    return Path(app_data or default_app_data_dir()) / COOKIES_FILE_NAME


def saved_cookies_file(app_data=None):
    """Fallback ke liye: saved login file ka path, ya None agar nahi hai."""
    p = cookies_path(app_data)
    try:
        if p.exists() and p.stat().st_size > 0:
            return p
    except OSError:
        pass
    return None


def login_status(app_data=None) -> dict:
    """Settings label ke liye: login save hai ya nahi, kab save hua."""
    p = saved_cookies_file(app_data)
    if p is None:
        return {"saved": False, "path": None, "saved_at": None}
    try:
        saved_at = time.strftime("%d %b %Y, %I:%M %p",
                                 time.localtime(p.stat().st_mtime))
    except OSError:
        saved_at = None
    return {"saved": True, "path": str(p), "saved_at": saved_at}


# ----------------------------------------------------------------------
# Chrome / Edge dhoondna
# ----------------------------------------------------------------------

_BROWSER_CANDIDATES = {
    "chrome": (
        ("ProgramFiles", r"Google\Chrome\Application\chrome.exe"),
        ("ProgramFiles(x86)", r"Google\Chrome\Application\chrome.exe"),
        ("LOCALAPPDATA", r"Google\Chrome\Application\chrome.exe"),
    ),
    "edge": (
        ("ProgramFiles(x86)", r"Microsoft\Edge\Application\msedge.exe"),
        ("ProgramFiles", r"Microsoft\Edge\Application\msedge.exe"),
        ("LOCALAPPDATA", r"Microsoft\Edge\Application\msedge.exe"),
    ),
}
_BROWSER_WHICH = {
    "chrome": ("google-chrome", "google-chrome-stable", "chromium",
               "chromium-browser", "chrome"),
    "edge": ("microsoft-edge", "microsoft-edge-stable", "msedge"),
}
_BROWSER_REGISTRY = {
    "chrome": r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
    "edge": r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe",
}
BROWSER_LABELS = {"chrome": "Google Chrome", "edge": "Microsoft Edge"}


def _registry_browser_path(name):
    """Windows registry App Paths se path (sirf Windows par)."""
    if os.name != "nt":
        return None
    try:
        import winreg
    except ImportError:
        return None
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, _BROWSER_REGISTRY[name]) as key:
                value, _ = winreg.QueryValueEx(key, None)
            if value and Path(value).exists():
                return value
        except OSError:
            continue
    return None


def find_browser(prefer=("chrome", "edge"), env=None, exists=None,
                 which=None, registry=None):
    """Chrome pehle, na ho to Edge. Returns (name, path) ya None.

    env/exists/which/registry test ke liye inject ho sakte hain.
    """
    env = os.environ if env is None else env
    exists = (lambda p: Path(p).exists()) if exists is None else exists
    which = shutil.which if which is None else which
    registry = _registry_browser_path if registry is None else registry
    for name in prefer:
        for env_key, rel in _BROWSER_CANDIDATES.get(name, ()):
            base = env.get(env_key)
            if base:
                candidate = str(Path(base) / rel)
                if exists(candidate):
                    return name, candidate
        reg_path = registry(name)
        if reg_path and exists(reg_path):
            return name, reg_path
        for exe in _BROWSER_WHICH.get(name, ()):
            found = which(exe)
            if found:
                return name, found
    return None


# ----------------------------------------------------------------------
# Login window kholna
# ----------------------------------------------------------------------

def build_launch_command(browser_path, prof_dir, url=LOGIN_URL):
    """Alag profile + debugging port 0 (Chrome khud free port chunta
    hai, asal port DevToolsActivePort file mein likhta hai).
    Chrome 136+ mein default profile par debugging band hai, alag
    profile par chalti hai — is liye --user-data-dir zaroori hai."""
    return [
        str(browser_path),
        f"--user-data-dir={prof_dir}",
        "--remote-debugging-port=0",
        "--remote-debugging-address=127.0.0.1",
        "--no-first-run",
        "--no-default-browser-check",
        url,
    ]


def launch_login_window(app_data=None, prefer=("chrome", "edge"),
                        popen=None, browser=None):
    """Chrome/Edge login window kholo. Returns dict:
    {browser, browser_label, profile_dir, process}.

    popen/browser test ke liye inject ho sakte hain.
    """
    found = browser or find_browser(prefer=prefer)
    if not found:
        raise ChromeLoginError(
            "Is PC par Google Chrome ya Microsoft Edge nahi mila. "
            "Chrome install karke dobara try karen, ya Firefox wala "
            "tareeqa use karen.")
    name, path = found
    prof = profile_dir(app_data)
    try:
        prof.mkdir(parents=True, exist_ok=True)
        # Purani DevToolsActivePort file hata do, warna purana (band)
        # port parh liya jayega.
        stale = prof / "DevToolsActivePort"
        if stale.exists():
            stale.unlink()
    except OSError as e:
        raise ChromeLoginError(
            f"Login folder nahi ban saka ({e}). PC par jagah/permission "
            "check karke dobara try karen.") from e
    cmd = build_launch_command(path, prof)
    popen = subprocess.Popen if popen is None else popen
    try:
        proc = popen(cmd, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    except OSError as e:
        raise ChromeLoginError(
            f"{BROWSER_LABELS.get(name, name)} khul nahi saka ({e}). "
            "Browser band karke dobara try karen.") from e
    return {"browser": name, "browser_label": BROWSER_LABELS.get(name, name),
            "profile_dir": prof, "process": proc}


def read_devtools_port(prof_dir, timeout=20.0, poll_interval=0.25,
                       sleep=time.sleep, now=time.monotonic):
    """DevToolsActivePort file se (port, ws_path) parho.

    File ki pehli line port, doosri line browser websocket ka path
    (masalan /devtools/browser/<id>) hoti hai.
    """
    port_file = Path(prof_dir) / "DevToolsActivePort"
    deadline = now() + timeout
    while True:
        try:
            lines = port_file.read_text(encoding="utf-8",
                                        errors="replace").splitlines()
            if lines and lines[0].strip().isdigit():
                port = int(lines[0].strip())
                ws_path = lines[1].strip() if len(lines) > 1 else ""
                if 0 < port < 65536:
                    return port, ws_path
        except OSError:
            pass
        if now() >= deadline:
            raise ChromeLoginError(
                "Browser window se rabta nahi ho saka. Window khuli "
                "rakhen, thodi dair ruk kar \"Login Save Karo\" dobara "
                "dabayen. Phir bhi na ho to window band karke dobara "
                "kholen.")
        sleep(poll_interval)


# ----------------------------------------------------------------------
# Chhota WebSocket client (sirf CDP ke liye, stdlib only)
# ----------------------------------------------------------------------

class _WebSocket:
    """RFC 6455 client ka utna hissa jitna CDP ko chahiye:
    handshake, masked text frames, fragmentation, ping/pong."""

    def __init__(self, url, timeout=15.0):
        parsed = urlparse(url)
        if parsed.scheme not in ("ws", "wss") or not parsed.hostname:
            raise ChromeLoginError("Browser se rabta nahi ho saka (ghalat address).")
        # Hifazat: sirf isi PC (127.0.0.1/localhost) se rabta hoga.
        if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ChromeLoginError("Browser se rabta sirf isi PC par hota hai.")
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        self._sock = socket.create_connection((parsed.hostname, port),
                                              timeout=timeout)
        self._sock.settimeout(timeout)
        self._buf = b""
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        handshake = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {parsed.hostname}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n")
        self._sock.sendall(handshake.encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise ChromeLoginError("Browser ne rabta band kar diya.")
            response += chunk
            if len(response) > 65536:
                raise ChromeLoginError("Browser se rabta nahi ho saka.")
        head, _, rest = response.partition(b"\r\n\r\n")
        if b" 101" not in head.split(b"\r\n", 1)[0]:
            raise ChromeLoginError(
                "Browser se rabta nahi ho saka. Window khuli rakhen aur "
                "dobara try karen.")
        self._buf = rest

    def _read_exact(self, n):
        while len(self._buf) < n:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise ChromeLoginError("Browser ne rabta band kar diya.")
            self._buf += chunk
        data, self._buf = self._buf[:n], self._buf[n:]
        return data

    def _send_frame(self, opcode, payload: bytes):
        mask = os.urandom(4)
        header = bytes([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header += bytes([0x80 | length])
        elif length < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", length)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", length)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(header + mask + masked)

    def send_text(self, text: str):
        self._send_frame(0x1, text.encode("utf-8"))

    def recv_text(self) -> str:
        """Agla poora text message (fragments jod kar)."""
        parts = []
        while True:
            first, second = self._read_exact(2)
            fin = bool(first & 0x80)
            opcode = first & 0x0F
            masked = bool(second & 0x80)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length) if length else b""
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:      # ping -> pong
                self._send_frame(0xA, payload)
                continue
            if opcode == 0x8:      # close
                raise ChromeLoginError("Browser ne rabta band kar diya.")
            if opcode in (0x1, 0x2, 0x0):
                parts.append(payload)
                if fin:
                    return b"".join(parts).decode("utf-8", errors="replace")
            # pong waghera ignore

    def close(self):
        try:
            self._send_frame(0x8, b"")
        except Exception:
            pass
        try:
            self._sock.close()
        except Exception:
            pass


# ----------------------------------------------------------------------
# CDP se cookies lena
# ----------------------------------------------------------------------

def _http_get_json(url, timeout=10.0, opener=None):
    opener = urllib.request.urlopen if opener is None else opener
    with opener(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _cdp_call(ws, method, params=None, msg_id=1):
    ws.send_text(json.dumps({"id": msg_id, "method": method,
                             "params": params or {}}))
    while True:
        msg = json.loads(ws.recv_text())
        if msg.get("id") != msg_id:
            continue  # event hai, ignore
        if "error" in msg:
            raise ChromeLoginError(
                f"Browser se login parha nahi gaya ({method}: "
                f"{msg['error'].get('message', 'unknown error')}).")
        return msg.get("result") or {}


def fetch_cookies_via_cdp(port, http_get=None, ws_factory=None):
    """Live browser session se saari cookies (CDP Storage.getCookies).

    Pehle browser-level websocket try hota hai; purane Chrome mein
    Storage domain wahan na ho to page target par Network.getAllCookies
    fallback hai. Returns CDP cookie dicts ki list.
    """
    http_get = _http_get_json if http_get is None else http_get
    ws_factory = _WebSocket if ws_factory is None else ws_factory
    base = f"http://127.0.0.1:{port}"
    errors = []
    # 1) Browser target: Storage.getCookies
    try:
        version = http_get(f"{base}/json/version")
        ws_url = version.get("webSocketDebuggerUrl")
        if ws_url:
            ws = ws_factory(ws_url)
            try:
                result = _cdp_call(ws, "Storage.getCookies")
                return result.get("cookies") or []
            finally:
                ws.close()
    except Exception as e:
        errors.append(str(e))
    # 2) Page target fallback: Network.getAllCookies / Storage.getCookies
    try:
        targets = http_get(f"{base}/json/list")
        for target in targets or []:
            ws_url = target.get("webSocketDebuggerUrl")
            if not ws_url or target.get("type") not in ("page", "webview"):
                continue
            ws = ws_factory(ws_url)
            try:
                try:
                    result = _cdp_call(ws, "Storage.getCookies")
                except ChromeLoginError:
                    result = _cdp_call(ws, "Network.getAllCookies",
                                       msg_id=2)
                return result.get("cookies") or []
            finally:
                ws.close()
    except Exception as e:
        errors.append(str(e))
    raise ChromeLoginError(
        "Browser window se login parha nahi gaya. Window khuli rakhen, "
        "YouTube login mukammal karke \"Login Save Karo\" dobara dabayen."
        + (f" (detail: {errors[-1]})" if errors else ""))


# ----------------------------------------------------------------------
# Cookies -> Netscape cookies.txt (yt-dlp yahi format parhta hai)
# ----------------------------------------------------------------------

def _domain_allowed(domain: str) -> bool:
    d = (domain or "").lstrip(".").lower()
    return any(d == allowed or d.endswith("." + allowed)
               for allowed in ALLOWED_COOKIE_DOMAINS)


def filter_youtube_cookies(cookies):
    """Sirf YouTube/Google cookies rakho, baaki sab phenk do."""
    return [c for c in cookies or []
            if _domain_allowed(c.get("domain", "")) and c.get("name")]


def has_youtube_login(cookies) -> bool:
    names = {c.get("name") for c in filter_youtube_cookies(cookies)}
    return bool(names & set(LOGIN_COOKIE_NAMES))


def cookies_to_netscape(cookies) -> str:
    """CDP cookies ko Netscape cookies.txt text mein badlo.

    Har line: domain, subdomains?, path, secure?, expiry, name, value
    (tab-separated). HttpOnly cookies par #HttpOnly_ prefix lagta hai
    (yt-dlp/curl dono samajhte hain). Session cookies ki expiry 0.
    """
    lines = [
        "# Netscape HTTP Cookie File",
        "# AsadSave ne aap ke apne Chrome/Edge login se banayi hai.",
        "# Ye file login ke barabar hai - kisi ko na bhejen, kahin upload na karen.",
        "",
    ]
    for c in filter_youtube_cookies(cookies):
        name = str(c.get("name", ""))
        value = str(c.get("value", ""))
        domain = str(c.get("domain", ""))
        path = str(c.get("path") or "/")
        # Tab/newline wali value file kharab kar degi; aisi cookie skip.
        if any(ch in name + value + domain + path for ch in "\t\r\n"):
            continue
        include_sub = "TRUE" if domain.startswith(".") else "FALSE"
        secure = "TRUE" if c.get("secure") else "FALSE"
        expires = c.get("expires")
        try:
            expiry = int(float(expires)) if expires and float(expires) > 0 else 0
        except (TypeError, ValueError):
            expiry = 0
        prefix = "#HttpOnly_" if c.get("httpOnly") else ""
        lines.append("\t".join([
            prefix + domain, include_sub, path, secure,
            str(expiry), name, value]))
    return "\n".join(lines) + "\n"


def save_cookies_file(cookies, app_data=None) -> Path:
    """Login check karke cookies.txt atomically save karo."""
    if not has_youtube_login(cookies):
        raise ChromeLoginError(
            "YouTube login nazar nahi aya. Khuli hui window mein pehle "
            "apne account se YouTube login mukammal karen (video chal "
            "jaye), phir \"Login Save Karo\" dabayen.")
    dest = cookies_path(app_data)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(cookies_to_netscape(cookies), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)  # Windows par asar kam, Linux par kaam ka
    except OSError:
        pass
    os.replace(tmp, dest)
    return dest


def collect_and_save(app_data=None, prof_dir=None, timeout=20.0,
                     fetch=None, read_port=None):
    """\"Login Save Karo\" button ka kaam: port parho, CDP se cookies
    lo, file save karo. Returns (cookies_file_path, cookie_count)."""
    prof = Path(prof_dir) if prof_dir else profile_dir(app_data)
    read_port = read_devtools_port if read_port is None else read_port
    fetch = fetch_cookies_via_cdp if fetch is None else fetch
    port, _ws_path = read_port(prof, timeout=timeout)
    cookies = fetch(port)
    dest = save_cookies_file(cookies, app_data=app_data)
    return dest, len(filter_youtube_cookies(cookies))


# ----------------------------------------------------------------------
# Login hatao (delete)
# ----------------------------------------------------------------------

def delete_login(app_data=None) -> dict:
    """Saved cookies file + alag browser profile dono delete karo.

    Hifazat: sirf app_data ke andar wali maloom jagahen hi delete hoti
    hain (naam match lazmi hai), kahin aur haath nahi lagta.
    Returns {"cookies_file": bool, "profile_dir": bool}.
    """
    base = Path(app_data or default_app_data_dir())
    removed = {"cookies_file": False, "profile_dir": False}
    dest = base / COOKIES_FILE_NAME
    prof = base / PROFILE_DIR_NAME
    try:
        if dest.is_file():
            dest.unlink()
            removed["cookies_file"] = True
    except OSError as e:
        raise ChromeLoginError(
            f"Login file delete nahi hui ({e}). Browser window band "
            "karke dobara try karen.") from e
    try:
        if prof.is_dir() and prof.parent == base and \
                prof.name == PROFILE_DIR_NAME:
            shutil.rmtree(prof)
            removed["profile_dir"] = True
    except OSError as e:
        raise ChromeLoginError(
            f"Login profile delete nahi hua ({e}). Chrome/Edge ki wo "
            "window pehle band karen, phir \"Login hatao\" dobara "
            "dabayen.") from e
    return removed


if __name__ == "__main__":  # sirf manual check ke liye, GUI nahi
    found = find_browser()
    print("Browser:", found if found else "nahi mila")
    print("Login status:", login_status())
    sys.exit(0)
