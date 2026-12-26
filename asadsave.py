#!/usr/bin/env python3
"""
AsadSave by Asad Tech - PC video downloader.
YouTube, TikTok, Instagram ke ilawa doosri websites ka public video link
bhi try hota hai (generic support). Har website ki guarantee nahi hai:
private, login-only, DRM ya copyright-restricted video download nahi hogi,
aur kuch websites block bhi kar sakti hain.
Download user ke PC aur internet se hota hai, server kharcha nahi.
Sirf apni ya permission wali video download karen.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import webbrowser
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlparse

try:
    import chrome_login
except Exception:  # module na ho to baaki software chalta rahe
    chrome_login = None
try:
    import userid_plan
except Exception:
    userid_plan = None


# --- Kaali console window kabhi na khule (Windows) ---
# Download ke waqt ffmpeg/deno console window khul jati thi (owner ki
# photo 26 Dec 2026). Har subprocess call par CREATE_NO_WINDOW +
# startupinfo hide lagta hai. yt-dlp library andar se jo ffmpeg/deno
# chalati hai woh bhi isi patch se chhup jata hai. Chrome/Edge login
# window GUI hai, woh kabhi hide nahi hoti.
CREATE_NO_WINDOW = 0x08000000
_HIDE_CONSOLE_TOOLS = ("ffmpeg", "ffprobe", "deno", "yt-dlp", "powershell",
                       "pwsh", "cmd", "conhost")

def _hidden_startupinfo():
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return si

def _hidden_kwargs():
    """subprocess.run/Popen ke liye chhupi window wale kwargs."""
    if os.name != "nt":
        return {}
    return {"creationflags": CREATE_NO_WINDOW,
            "startupinfo": _hidden_startupinfo()}

def _is_console_tool(args):
    try:
        cmd = args[0] if args else ""
        if isinstance(cmd, (list, tuple)):
            cmd = cmd[0] if cmd else ""
        name = str(cmd).replace("\\", "/").rsplit("/", 1)[-1].lower()
        if name.endswith(".exe"):
            name = name[:-4]
        return name in _HIDE_CONSOLE_TOOLS
    except Exception:
        return False

_RealPopen = subprocess.Popen

class _NoWindowPopen(_RealPopen):
    """Windows par console tools ki kaali window chhupao.

    yt-dlp ke andar wale ffmpeg merge aur deno challenge subprocess
    bhi yahin se guzarte hain, is liye woh bhi nahi dikhte. Browser
    (Chrome/Edge) GUI launch is se mutasir nahi hota.
    """
    def __init__(self, *args, **kwargs):
        if os.name == "nt" and _is_console_tool(args):
            kwargs["creationflags"] = (kwargs.get("creationflags", 0)
                                       | CREATE_NO_WINDOW)
            kwargs.setdefault("startupinfo", _hidden_startupinfo())
        super().__init__(*args, **kwargs)

if os.name == "nt":
    subprocess.Popen = _NoWindowPopen

APP_NAME = "AsadSave"
COMPANY = "Asad Tech"
VERSION = "1.1.23.0"

# Approved professional logo (navy rounded square, safed "A", neela download
# arrow) code ke andar hai, taake single-file .exe mein bhi wahi logo sidebar,
# splash screen aur window icon par aye — alag file ki zaroorat nahi.
# Asal file: assets/AsadSave-Logo.png (256px version yahan embed hai,
# bahar wale safed corners transparent kar diye gaye hain).
LOGO_PNG_B64 = """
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
cAmUlQAAAABJRU5ErkJggg==
"""


def logo_png_bytes() -> bytes:
    """Embedded AsadSave logo (PNG, 256x256) ke bytes."""
    return base64.b64decode(LOGO_PNG_B64)


# ---------- start (splash) animation ----------
# Software khulte hi kul 2 second: pehle ASAD TECH bara, phir AsadSave
# logo + naam, phir download screen. Click/key se skip ho jati hai aur
# Settings se band bhi ho sakti hai (show_splash).
SPLASH_TOTAL_MS = 2000
SPLASH_COMPANY_MS = 900


def splash_phase(elapsed_ms) -> str:
    """Elapsed time se splash ka hissa: company -> app -> done."""
    try:
        elapsed = float(elapsed_ms)
    except (TypeError, ValueError):
        elapsed = 0
    if elapsed < SPLASH_COMPANY_MS:
        return "company"
    if elapsed < SPLASH_TOTAL_MS:
        return "app"
    return "done"


def splash_progress(elapsed_ms) -> float:
    """Splash progress bar 0-100, hamesha isi range mein."""
    try:
        elapsed = float(elapsed_ms)
    except (TypeError, ValueError):
        elapsed = 0
    return max(0.0, min(100.0, elapsed * 100.0 / SPLASH_TOTAL_MS))


def splash_enabled(settings) -> bool:
    """Start animation default ON; Settings se band ki ho to OFF."""
    if not isinstance(settings, dict):
        return True
    return bool(settings.get("show_splash", True))


# ---------- Meta-style smooth animation helpers (pure, testable) ----------
def animations_enabled(settings) -> bool:
    """Smooth animations default ON; Settings se band ho sakti hain."""
    if not isinstance(settings, dict):
        return True
    return bool(settings.get("smooth_animations", True))


def _clamp01(t):
    try:
        t = float(t)
    except (TypeError, ValueError):
        t = 0.0
    return max(0.0, min(1.0, t))


def ease_out_cubic(t) -> float:
    """Meta jaisi tez shuruaat, naram rukna (cubic-bezier feel)."""
    t = _clamp01(t)
    return 1 - (1 - t) ** 3


def ease_out_back(t, overshoot=1.35) -> float:
    """Logo pop: halka sa bara hokar wapas size par (scale .4 -> 1.05 -> 1)."""
    t = _clamp01(t)
    c = overshoot
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def anim_offset(t, dx=34, dy=26):
    """Page/card ka offset: neeche-right se smooth apni jagah par."""
    e = ease_out_cubic(t)
    return (round(dx * (1 - e)), round(dy * (1 - e)))


def lerp_color(c1, c2, t) -> str:
    """Do hex rangon ke darmiyan smooth rang (hover/fade ke liye)."""
    def rgb(c):
        c = str(c).lstrip("#")
        return tuple(int(c[i:i+2], 16) for i in (0, 2, 4))
    a, b, e = rgb(c1), rgb(c2), _clamp01(t)
    return "#" + "".join(f"{round(a[i] + (b[i]-a[i]) * e):02X}" for i in range(3))


def stagger_delay(index, step_ms=55, cap_ms=330) -> int:
    """Cards/rows ek ek karke aayein, zyada dair bhi na lage."""
    return min(cap_ms, max(0, int(index)) * step_ms)
# Queue mein 50 ya is se zyada links bhi add ho sakti hain, software down
# nahi hota: ek time par 10 downloads saath chalti hain, baaki queue mein
# apni baari ka intezar karti hain. Is se PC/internet stable rehta hai.
MAX_PARALLEL_DOWNLOADS = 10
CONCURRENT_FRAGMENTS = 4

PLATFORMS = {
    "youtube": ("youtube.com", "youtu.be", "youtube-nocookie.com"),
    "tiktok": ("tiktok.com",),
    "instagram": ("instagram.com",),
}

# Doosri har website ke liye generic try: link public ho aur website
# download ki ijazat de to video aa jayegi, warna saaf error milega.
# Ye har website ki guarantee nahi hai.
GENERIC_PLATFORM = "website"

PLATFORM_LABELS = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "instagram": "Instagram",
    GENERIC_PLATFORM: "Website (generic try)",
}


def platform_label(platform):
    return PLATFORM_LABELS.get(platform, "Website (generic try)")

def _quality_format(height):
    # LCD-safe pehle: H.264 (avc1/h264) video + AAC (mp4a/aac) audio MP4 mein.
    # VP9/Opus phone par chal jata hai lekin LCD/TV par awaz nahi aati.
    # Tartib: 1) alag H.264 + AAC, 2) combined MP4 H.264+AAC (TikTok/
    # Instagram type), 3) H.264 video + koi bhi audio (audio baad mein
    # AAC convert hoga), 4) combined MP4 H.264, 5) koi bhi best.
    # Aakhri fallback bhi chup-chaap user ko nahi milta: download ke baad
    # ensure_lcd_safe_mp4() final file ko H.264+AAC MP4 bana kar hi deta
    # hai, warna saaf error aata hai. Sirf .mp4 naam lagana kaafi nahi.
    return (f"bv[vcodec~='^(avc1|h264)'][height<={height}]"
            f"+ba[acodec~='^(mp4a|aac)']/"
            f"b[ext=mp4][vcodec~='^(avc1|h264)'][acodec~='^(mp4a|aac)']"
            f"[height<={height}]/"
            f"bv[vcodec~='^(avc1|h264)'][height<={height}]+ba/"
            f"b[ext=mp4][vcodec~='^(avc1|h264)'][height<={height}]/"
            f"bv*[height<={height}]+ba/b[height<={height}]/b")


QUALITIES = {
    "144p": {"format": _quality_format(144), "pro": False},
    "240p": {"format": _quality_format(240), "pro": False},
    "360p": {"format": _quality_format(360), "pro": False},
    "480p": {"format": _quality_format(480), "pro": False},
    "720p HD": {"format": _quality_format(720), "pro": False},
    "1080p Full HD": {"format": _quality_format(1080), "pro": False},
    "MP3 Audio": {"format": "bestaudio/best", "pro": False, "audio_only": True},
    "4K Ultra HD": {"format": _quality_format(2160), "pro": True},
    "8K": {"format": _quality_format(4320), "pro": True},
}

# 144p sirf 31 December 2026 tak: 1 January 2027 se khud (auto) leave ho
# jayegi. Saved quality 144p ho to software khud 360p par le jayega.
QUALITY_144P_LAST_DAY = date(2026, 12, 31)
PAID_PLANS = {"4K Ultra HD": {"price_rs_month": 299, "label": "4K Plan"},
              "8K": {"price_rs_month": 499, "label": "8K Plan"}}
LOCK_LABELS = {name: f"🔒 {name} — {plan['label']} Rs {plan['price_rs_month']}/month"
               for name, plan in PAID_PLANS.items()}

# Upgrade par tap karte hi ye WhatsApp number aayega: user is par rabta
# karke apni User ID bhejega, payment ke baad plan active hoga.
WHATSAPP_NUMBER = "03039929254"
WHATSAPP_INTL = "923039929254"


def upgrade_whatsapp_message(quality="4K Ultra HD", user_id=""):
    """WhatsApp par bhejne ke liye tayyar message (plan + User ID)."""
    quality = resolve_quality(quality) if quality in PAID_PLANS or str(quality).startswith("🔒") else quality
    if quality in PAID_PLANS:
        plan = PAID_PLANS[quality]
        msg = (f"Assalamualaikum, mujhe AsadSave ka {plan['label']} "
               f"(Rs {plan['price_rs_month']}/month) active karwana hai, "
               f"taake {quality} quality mil jaye.")
    else:
        msg = "Assalamualaikum, mujhe AsadSave ka Paid Plan active karwana hai."
    if user_id:
        msg += f" Meri User ID: {user_id}."
    msg += " Please mera plan active kar den."
    return msg


def upgrade_whatsapp_url(quality="4K Ultra HD", user_id=""):
    """Upgrade button se khulne wala WhatsApp link (message tayyar)."""
    return (f"https://wa.me/{WHATSAPP_INTL}?text="
            f"{quote(upgrade_whatsapp_message(quality, user_id))}")


def quality_144p_available(today=None):
    return (today or date.today()) <= QUALITY_144P_LAST_DAY


def quality_unlocked(name, unlock_4k=False, unlock_8k=False):
    """Paid quality is plan mein khuli hai? 4K plan sirf 4K, 8K dono."""
    if name == "4K Ultra HD":
        return bool(unlock_4k or unlock_8k)
    if name == "8K":
        return bool(unlock_8k)
    return True


def available_quality_labels(today=None, unlock_4k=False, unlock_8k=False):
    """Dropdown: Free qualities + Paid. Jo quality plan mein active hai
    wo baghair tala ke aati hai, baaki 🔒 price ke saath."""
    labels = []
    for name, q in QUALITIES.items():
        if q["pro"]:
            continue
        if name == "144p" and not quality_144p_available(today):
            continue
        labels.append(name)
    for name in ("4K Ultra HD", "8K"):
        labels.append(name if quality_unlocked(name, unlock_4k, unlock_8k)
                      else LOCK_LABELS[name])
    return labels


def resolve_quality(label, today=None):
    """Dropdown label -> asal quality naam. 144p expire ho chuki ho to 360p."""
    label = str(label or "").strip()
    for name, lock in LOCK_LABELS.items():
        if label == lock or label.startswith("🔒 " + name):
            return name
    if label == "144p" and not quality_144p_available(today):
        return "360p"
    if label in QUALITIES:
        return label
    return "720p HD"


FREE_FALLBACK_QUALITY = "1080p Full HD"


def is_locked_quality(label, today=None, unlock_4k=False, unlock_8k=False):
    """True agar quality Paid hai aur is plan mein khuli nahi hai."""
    quality = resolve_quality(label, today)
    return (QUALITIES[quality]["pro"]
            and not quality_unlocked(quality, unlock_4k, unlock_8k))


def quality_after_select(label, previous_free=FREE_FALLBACK_QUALITY, today=None,
                         unlock_4k=False, unlock_8k=False):
    """Dropdown select ka nateeja: (use honay wali quality, locked quality ya None).

    🔒 4K/8K select karne par wo quality USE nahi hogi — selection wapas
    pichli Free quality par chali jayegi aur caller Upgrade popup dikhayega.
    Free quality select ho to wahi use hogi, popup nahi aayega.
    """
    quality = resolve_quality(label, today)
    if QUALITIES[quality]["pro"] and not quality_unlocked(
            quality, unlock_4k, unlock_8k):
        prev = resolve_quality(previous_free, today)
        if QUALITIES[prev]["pro"] and not quality_unlocked(
                prev, unlock_4k, unlock_8k):
            prev = FREE_FALLBACK_QUALITY
        return prev, quality
    return quality, None


def normalize_saved_quality(label, today=None, unlock_4k=False, unlock_8k=False):
    """Purani saved setting ko aaj ki list ke mutabiq karo, error kabhi nahi.

    Saved quality 🔒 4K/8K ho to wo use nahi hogi — software Free ki sab se
    oonchi quality (1080p) par khulega, tala dropdown mein waisa hi rahega.
    """
    quality = resolve_quality(label, today)
    if QUALITIES[quality]["pro"] and not quality_unlocked(
            quality, unlock_4k, unlock_8k):
        return FREE_FALLBACK_QUALITY
    return quality


class DownloadCancelled(Exception):
    pass


def detect_platform(url: str):
    """Known platform ka naam, warna doosri website ke liye "website".

    Ghalat link (scheme/host na ho) par None. Generic website ka matlab
    sirf try hai — har website download honay ki guarantee nahi.
    """
    try:
        parsed = urlparse((url or "").strip())
        host = (parsed.hostname or "").lower()
    except Exception:
        return None
    if parsed.scheme.lower() not in ("http", "https") or not host:
        return None
    for name, domains in PLATFORMS.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return name
    return GENERIC_PLATFORM


def validate_url(url: str):
    url = (url or "").strip()
    if not url:
        return False, "Please paste a video link."
    if not re.match(r"^https?://", url, re.I):
        return False, "The link must start with https://."
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "That link does not look right. Please copy it again and paste it here."
    if parsed.username or parsed.password:
        return False, "That link contains a password part. Please remove it and paste the link again."
    if not parsed.hostname or "." not in parsed.hostname:
        return False, "That link does not look right. Please paste the full website link."
    platform = detect_platform(url)
    if platform is None:
        return False, "That link does not look right. Please paste the full website link."
    return True, platform


def default_download_dir() -> Path:
    return Path.home() / "Downloads" / "AsadSave"


def app_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path.home() / ".config"
    d = base / "AsadSave"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_json(name, fallback):
    try:
        return json.loads((app_data_dir() / name).read_text(encoding="utf-8"))
    except Exception:
        return fallback


def save_json(name, data):
    try:
        (app_data_dir() / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def find_ffmpeg():
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        for name in ("ffmpeg.exe", "ffmpeg"):
            p = Path(meipass) / name
            if p.exists():
                return str(p)
    exe_dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    for name in ("ffmpeg.exe", "ffmpeg"):
        p = exe_dir / name
        if p.exists():
            return str(p)
    return shutil.which("ffmpeg")


def find_deno():
    """Bundled deno.exe (YouTube challenge solver ke liye JS runtime)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        for name in ("deno.exe", "deno"):
            p = Path(meipass) / name
            if p.exists():
                return str(p)
    exe_dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    for name in ("deno.exe", "deno"):
        p = exe_dir / name
        if p.exists():
            return str(p)
    return shutil.which("deno")


# Bot check aaye to in browsers ka apna YouTube login try hoga (user ki
# ijazat se, GUI checkbox). Firefox PEHLE: Chrome/Edge/Brave ki cookies
# Windows par app-bound encryption se band hain, yt-dlp unhein parh hi
# nahi sakta ("Failed to decrypt with DPAPI") chahe login ho. Firefox
# ki cookies parhi ja sakti hain, is liye wahi asal login wala hal hai.
BROWSER_LOGIN_ORDER = ("firefox", "edge", "chrome", "brave")
# Login se pehle YouTube ke doosre player clients bhi try hote hain;
# kabhi ek client par bot check aata hai, doosra chal jata hai.
YOUTUBE_CLIENT_FALLBACKS = ("mweb", "tv")


def is_cookie_load_error(exc: Exception) -> bool:
    """Browser cookies parhne ki nakami (login hone ke bawajood).

    Chrome/Edge ka asal error sirf "Failed to decrypt with DPAPI" hota
    hai, us mein lafz "cookie" nahi hota — pehle ye pehchana nahi jata
    tha aur software agla browser try kiye baghair ruk jata tha.
    """
    low = str(exc).lower()
    return any(k in low for k in (
        "dpapi", "decrypt", "could not copy", "cookie database",
        "could not find", "no such file", "profile not found",
        "database is locked", "cookies are no longer valid",
        "failed to load cookies", "unable to read cookies"))


def is_bot_check_error(exc: Exception) -> bool:
    low = str(exc).lower()
    return ("not a bot" in low or "sign in to confirm" in low
            or "login_required" in low or "bot check" in low)


def friendly_error(exc: Exception) -> str:
    if isinstance(exc, WatermarkError):
        return str(exc)
    msg = str(exc)
    low = msg.lower()
    if isinstance(exc, DownloadCancelled):
        return "The download was cancelled."
    if "private" in low:
        return "This video is private and cannot be downloaded."
    if "sign in" in low or "login" in low or "cookies" in low or "bot" in low:
        return ("YouTube bot check mang raha hai. Hal: Settings mein "
                "\"Chrome se YouTube Login\" dabakar ek dafa login save karen, "
                "ya Firefox mein youtube.com par login karke dobara try karen. "
                "Login save ho to software khud use karega. Phir bhi bot check "
                "aye to internet badal kar (mobile hotspot) ya thodi dair baad "
                "try karen. Har video ki guarantee nahi hai.")
    if "age-restricted" in low or "confirm your age" in low:
        return "This is an age-restricted video. Downloading it is not supported."
    if "unavailable" in low or "not available" in low or "removed" in low:
        return "This video is not available. It may have been deleted or blocked in your region."
    if "ffmpeg" in low:
        return "The video tool is missing. Please download the latest AsadSave by Asad Tech."
    if "urlopen" in low or "timed out" in low or "network" in low or "connection" in low:
        return "There is an internet connection problem. Please check your connection and try again."
    if "copyright" in low:
        return "This video is copyright-restricted and cannot be downloaded."
    if "drm" in low:
        return "This video is DRM-protected. Downloading it is not supported."
    if "unsupported url" in low or "no video formats" in low or "unable to extract" in low:
        return ("No video was found on this website. Not every website is "
                "supported — if the link is a public video, please try again.")
    if "403" in low or "forbidden" in low:
        return "The website stopped this download. Please try again later, or this site may not be supported yet."
    if "geo" in low or "not available in your country" in low or "region" in low:
        return "This video is not available in your region."
    return msg[:300]


def build_ydl_opts(quality: str, out_dir, progress_hook=None, is_pro=False, cookies_browser=None, today=None,
                   unlock_4k=False, unlock_8k=False, playlist=False, subtitles=False):
    quality = resolve_quality(quality, today)
    q = QUALITIES[quality]
    if q["pro"] and not is_pro and not quality_unlocked(
            quality, unlock_4k, unlock_8k):
        plan = PAID_PLANS[quality]
        raise PermissionError(f"🔒 {quality} {plan['label']} mein hai — Rs {plan['price_rs_month']}/month. Upgrade ke liye WhatsApp {WHATSAPP_NUMBER} par rabta karen aur apni User ID bhejen. Free mein 1080p tak hai.")
    out_dir = Path(out_dir)
    opts = {
        "format": q["format"],
        "outtmpl": str(out_dir / "%(title).150s [%(id)s].%(ext)s"),
        "noplaylist": not playlist,
        "quiet": True,
        "no_warnings": True,
        "windowsfilenames": True,
        "retries": 10,
        "fragment_retries": 10,
        "concurrent_fragment_downloads": CONCURRENT_FRAGMENTS,
        "socket_timeout": 30,
    }
    ffmpeg = find_ffmpeg()
    if ffmpeg:
        opts["ffmpeg_location"] = ffmpeg
    deno = find_deno()
    if deno:
        # YouTube ke JS challenge/PO-token ke liye zaroori; is ke baghair
        # bot check zyada aata hai.
        opts["js_runtimes"] = {"deno": {"path": deno}}
    if cookies_browser:
        opts["cookiesfrombrowser"] = (cookies_browser,)
    if subtitles and not q.get("audio_only"):
        opts.update({"writesubtitles": True, "writeautomaticsub": True,
                     "subtitleslangs": ["en.*", "ur.*"], "subtitlesformat": "vtt/best"})
    if q.get("audio_only"):
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    else:
        opts["merge_output_format"] = "mp4"
    if progress_hook:
        opts["progress_hooks"] = [progress_hook]
    return opts


def _yt_dlp():
    try:
        import yt_dlp
        return yt_dlp
    except ImportError:
        raise RuntimeError("Download engine (yt-dlp) installed nahi. Pehle: pip install yt-dlp")


def _extract_with_fallback(url, base_opts, use_browser_login=True, cookies_file=None):
    """Bot check ke khilaf tartib-war koshishen:

    1. Baghair login (default client)
    2. YouTube ke doosre player clients (mweb, tv) — baghair login
    3. cookies.txt file agar user ne di ho
    4. Saved Chrome login (Settings se save kiya hua), phir Firefox, phir Edge/Chrome/Brave
    Sirf user ke apne browser/file ka login use hota hai, sirf tab jab
    use_browser_login on ho (GUI checkbox, default on).
    """
    yt_dlp = _yt_dlp()
    is_youtube = detect_platform(url) == "youtube"
    attempts = [{}]
    if is_youtube:
        attempts += [{"extractor_args": {"youtube": {"player_client": [c]}}}
                     for c in YOUTUBE_CLIENT_FALLBACKS]
    if use_browser_login:
        if cookies_file and Path(cookies_file).exists():
            attempts.append({"cookiefile": str(cookies_file)})
        if chrome_login is not None:
            saved = chrome_login.saved_cookies_file(app_data_dir())
            if saved is not None:
                attempts.append({"cookiefile": str(saved)})
        attempts += [{"cookiesfrombrowser": (b,)} for b in BROWSER_LOGIN_ORDER]
    last_exc = None
    for i, extra in enumerate(attempts):
        opts = dict(base_opts)
        opts.update(extra)
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url.strip(), download=bool(opts.pop("_download", False)))
        except Exception as e:
            last_exc = e
            if isinstance(e, DownloadCancelled):
                raise
            # Agli koshish sirf tab jab masla bot check ya cookies parhne
            # ka ho; private/DRM/unsupported par retry ka faida nahi.
            if not (is_bot_check_error(e) or is_cookie_load_error(e)
                    or "requested format is not available" in str(e).lower()):
                raise
    # Aakhri error cookies parhne ka ho to asal wajah bot check hi hai;
    # user ko wahi saaf message mile.
    if last_exc is not None and is_cookie_load_error(last_exc) \
            and not is_bot_check_error(last_exc):
        raise RuntimeError("Sign in to confirm you're not a bot") from last_exc
    raise last_exc


def fetch_info(url: str, use_browser_login=True, cookies_file=None) -> dict:
    ok, info = validate_url(url)
    if not ok:
        raise ValueError(info)
    base = {"quiet": True, "no_warnings": True, "noplaylist": True}
    deno = find_deno()
    if deno:
        base["js_runtimes"] = {"deno": {"path": deno}}
    r = _extract_with_fallback(url, base, use_browser_login, cookies_file)
    return {
        "title": r.get("title") or "(title nahi mila)",
        "uploader": r.get("uploader") or r.get("channel") or "",
        "duration": r.get("duration"),
        "thumbnail": r.get("thumbnail") or "",
        "platform": info,
        "id": r.get("id"),
        "filesize_approx": r.get("filesize") or r.get("filesize_approx") or sum(
            (f.get("filesize") or f.get("filesize_approx") or 0)
            for f in (r.get("requested_formats") or [])) or None,
    }


def format_duration(seconds) -> str:
    if not seconds:
        return "?"
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def format_size(num_bytes) -> str:
    if not num_bytes:
        return "—"
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit in ("B", "KB") else f"{size:.1f} {unit}"
        size /= 1024


def format_speed(bytes_per_sec) -> str:
    if not bytes_per_sec:
        return ""
    return format_size(bytes_per_sec) + "/s"


def format_eta(seconds) -> str:
    if seconds is None:
        return ""
    return "ETA " + format_duration(seconds)


class DownloadItem:
    """Table ki ek row: Thumbnail | Source | Destination | Quality |
    Duration | Size | Status. Status: Queued, Finding source, Downloading,
    Paused, Completed, Failed, Cancelled."""

    def __init__(self, item_id, url, quality):
        self.id = item_id
        self.url = url
        self.quality = quality
        self.status = "Queued"
        self.title = ""
        self.destination = ""
        self.duration = None
        self.size_bytes = 0
        self.pct = 0.0
        self.speed = 0
        self.eta = None
        self.file = ""
        self.error = ""
        self.pause_requested = False
        self.cancel_event = threading.Event()

    def status_text(self) -> str:
        if self.status == "Downloading":
            parts = [f"Downloading: {self.pct:.0f}%"]
            if self.speed:
                parts.append(format_speed(self.speed))
            if self.eta is not None:
                parts.append(format_eta(self.eta))
            return "  •  ".join(parts)
        if self.status == "Completed":
            return "Completed 100%"
        if self.status == "Failed":
            return "Failed: " + (self.error[:90] if self.error else "error")
        if self.status == "Paused":
            return f"Paused {self.pct:.0f}%"
        if self.status == "Finding source":
            return "Finding source..."
        return self.status


def probe_codecs(path, ffmpeg=None):
    """File ke asal video/audio codec ffmpeg se parho: (video, audio).

    Extension par bharosa nahi: VP9/Opus ko .mp4 naam de dene se LCD par
    awaz nahi aati, is liye andar ke codec check hote hain. Audio na ho
    to audio None aata hai.
    """
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return None, None
    try:
        proc = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)],
                              capture_output=True, text=True, timeout=60,
                              **_hidden_kwargs())
    except Exception:
        return None, None
    text = (proc.stderr or "") + (proc.stdout or "")
    vm = re.search(r"Stream #[^\n]*: Video: ([A-Za-z0-9_]+)", text)
    am = re.search(r"Stream #[^\n]*: Audio: ([A-Za-z0-9_]+)", text)
    return (vm.group(1).lower() if vm else None,
            am.group(1).lower() if am else None)


def ensure_lcd_safe_mp4(path, ffmpeg=None):
    """Final file lazmi H.264 video + AAC audio MP4 ho, warna convert karo.

    - Pehle se H.264+AAC MP4 hai to file waisi hi rehti hai (koi re-encode
      nahi, quality aur time dono bachte hain).
    - Video H.264 hai lekin audio Opus waghera hai to video copy, sirf
      audio AAC convert hota hai (tez).
    - Video VP9/AV1/HEVC hai to H.264 mein convert hota hai; 4K/8K par
      is mein waqt lag sakta hai, lekin LCD par awaz ke liye yehi hal hai.
    - Convert na ho sake (ffmpeg na mile ya fail ho) to silent file ko
      kamyabi keh kar nahi diya jata, saaf error aata hai.
    Asal video mein audio stream hi na ho to awaz banana mumkin nahi;
    file waisi hi wapas milti hai.
    """
    src = Path(path)
    tmp = src.with_name(src.stem + ".lcd-safe-tmp.mp4")

    def fail(reason):
        # Gon ka rule: jis file ki awaz LCD support na kare aur convert bhi
        # na ho, woh file user ko mile hi nahi. Aadhi/unsupported file
        # delete karke saaf error do, silent file kabhi deliver mat karo.
        tmp.unlink(missing_ok=True)
        src.unlink(missing_ok=True)
        raise RuntimeError(
            "Ye video LCD awaz ke saath download nahi ho saki, is liye "
            f"file nahi di gayi. {reason} Dobara try karen ya doosri "
            "quality chunen.")

    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        fail("LCD-safe check ke liye ffmpeg nahi mila.")
    vcodec, acodec = probe_codecs(src, ffmpeg)
    if vcodec is None and acodec is None:
        fail("Download hui file ka format check nahi ho saka.")
    if acodec is None:
        return str(src)  # asal video mein awaz hi nahi thi
    if src.suffix.lower() == ".mp4" and vcodec == "h264" and acodec == "aac":
        return str(src)
    final = src.with_suffix(".mp4")
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-i", str(src), "-map", "0:v:0", "-map", "0:a:0"]
    if vcodec == "h264":
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(tmp)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                                  **_hidden_kwargs())
    except RuntimeError:
        raise
    except Exception:
        fail("LCD-safe MP4 banane mein masla aaya.")
    if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        fail("LCD-safe MP4 banane mein masla aaya.")
    ov, oa = probe_codecs(tmp, ffmpeg)
    if ov != "h264" or oa != "aac":
        fail("Converted file bhi LCD-safe verify nahi hui.")
    tmp.replace(final)
    if final != src:
        src.unlink(missing_ok=True)  # silent WebM/MKV user ke paas na rahe
    return str(final)


def download(url: str, quality: str, out_dir, progress_hook=None, is_pro=False,
             cancel_event=None, use_browser_login=True, cookies_file=None,
             unlock_4k=False, unlock_8k=False, playlist=False, subtitles=False):
    ok, info = validate_url(url)
    if not ok:
        raise ValueError(info)
    yt_dlp = _yt_dlp()
    Path(out_dir).mkdir(parents=True, exist_ok=True)

    def hook(d):
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled()
        if progress_hook:
            progress_hook(d)

    opts = build_ydl_opts(quality, out_dir, hook, is_pro,
                          unlock_4k=unlock_4k, unlock_8k=unlock_8k,
                          playlist=playlist, subtitles=subtitles)
    opts["_download"] = True
    result = _extract_with_fallback(url, opts, use_browser_login, cookies_file)

    def finish(fp):
        # MP3 ke ilawa har video final H.264+AAC MP4 ho kar hi milegi,
        # taake LCD/TV par awaz aaye. Selector fallback VP9/Opus le bhi
        # aaye to yahan convert ho jata hai, silent file nahi milti.
        if resolve_quality(quality) == "MP3 Audio":
            return str(fp)
        return add_watermark_name(ensure_lcd_safe_mp4(fp))

    downloads = result.get("requested_downloads") or []
    finished = []
    for d in downloads:
        fp = d.get("filepath")
        if fp and Path(fp).exists():
            # Playlist ki HAR video finish ho (LCD MP4 + Asad Tech mark),
            # sirf pehli nahi.
            finished.append(finish(fp))
    if finished:
        return finished[0]
    vid = str(result.get("id") or "")
    candidates = sorted(Path(out_dir).glob(f"*[{vid}]*"),
                          key=lambda p: p.stat().st_mtime, reverse=True)
    if candidates:
        return finish(candidates[0])
    raise RuntimeError("The download finished but the file could not be found. Please check the save folder.")




WATERMARK_TEXT = "AsadSaveByAsadTech"
FONT_FILE = "AsadSaveFont-Bold.ttf"
FONT_B64 = """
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
dfoDdBsDc/oDcn0Dcf4DcG8sBW8sA276A236A2z6A2v+A2r+A2n+A2hjDAVoMgNn/gNmMgNlZAoF
Zf4DZAoDZEAEY2IKBWMMA2IKA2FgFQVhlgNgAREFYBUDXwoDXv4DXf4DXAERBVz+A1taGwVb/gNa
AREFWhsDWf4DWPoDV/4DVgERBUD/Vv4DVf4DVB4DUxQDUlEZBVL6A1EBEQVRGQNQTxkFUPoDT04R
BU8ZA04RA00eA0xLFAVMFQNLShEFSxQDSkkOBUoRA0kOA0j6A0dGFAVHFQNGFANF+gNEQw4FRA8D
Qw4DQkElBUL6A0EBEQVBJQNAPw8FQP4DPz4OBT8PAz4OAz08DQU9FgM8DQM7ZAM6/gM5FAM4/gM3
EwM2NRoFNiUDNTQUBTUaAzXABDQKDQU0FAM0gAQzMgwFMxQDM0AEMgwDMTCmBTH+AzABEQUwpgMv
DAMuEwMtLDoFLfoDLBUlBSw6AytkAypkAyn+AygVAycXEQUnHgMmIAMlHgMkIxEFQCskHgMjEQMi
AA0FIvoDIQ8DIUAEIBQDHwoDHh4DHRwZBR0lAxwPEwUcGQMcuAEAQJEEGw0DGhlLBRp9AxkBEQUZ
SwMY/gMXEQMWFSUFFvoDFQERBRUlAxRkAxMRAxL+AxEBEQUR/gMQZAMPDhAFDxMDD8AEDhADDoAE
DQERBQ36AwwyAwsKDQULFgMLgAQKDQMKQAQJ/gMI/gMH/gMGBQoFBv4DBQoDBUAEBPoDA2QDAgER
BQL+AwEADQUBEQMADQMBuAFkhY0BKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKwArKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysr
KysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysrKysdAAFmATMBZgC8AOkAAAE9
AKIA+gMfAAIAAgBmAWYAAgACAKwBVADsALwAYgFmAYEEhQFUAWYBbQSkAAIBZgB/BM0AAAACATMA
YgBxAAAAJQSkAbwAugDlAGYBgQGNBUgFWgFmAW0AAAAAAAIAAgD2BcMB8AU5AjkAWARtBD0EsgSB
BLIBZgF1BGYEgQCwBGYEOQLRBJwEewTPBHsAWAEzAWYBTAFmAUwAAgCsAJoBSgEjAJoCmgFEARkB
RALNAMEAAAFmAT8BmgE7BcsFywDVANUBUACsAKwAdwIKAccB8gEvAVgBsgEjAPYA9gEfAS8BNQI1
Ae4B5wEzAJgA0QNYBQoAmgCPARIAmAC8AM0A5QDlAPIAcwQAAWYAjwXVAisF1QDDAOEA1wDlAAAA
agECAAAAHQMtBdUF1QXwAKgAagDsAOEBAgXVBhQHIQRmAvgA7AGDAqYC+AEjAQIBAgESAR8DHwBe
A80EYATHBIkA7AG8ALoBAgMzAx8DQgMzA1wBEgEfBdUBmgCaAOEGZgF5BGAEYARgBHsAAADsAsMC
uALNAL4A3QDVAAAAagJcAnsCmgDdAa4BugESAAAAhQGuBGAHYgQbAJoGmgRYAO4AmgKaANECzQGa
AVAFywXLAIsAiwYxAPYEBgDwA0wBYASoAMEAAAAlBcEBAAEhB0oGEgCWAUoHgwCoAAADNwB7ABQA
AADJAQAFwQXBBcEFwQEAAQgGHQCWBCcDngDsAQICfQEzAJgA0QNYAXkAzQI5A2IAnACcAJwAkwG4
AJMAuABzAAAUAAMmAAAABwBaAAMAAQQJAAABMAAAAAMAAQQJAAEAFgEwAAMAAQQJAAIACAFGAAMA
AQQJAAMAIAFOAAMAAQQJAAQAIAFOAAMAAQQJAAUAGAFuAAMAAQQJAAYAHgGGAEMAbwBwAHkAcgBp
AGcAaAB0ACAAKABjACkAIAAyADAAMAAzACAAYgB5ACAAQgBpAHQAcwB0AHIAZQBhAG0ALAAgAEkA
bgBjAC4AIABBAGwAbAAgAFIAaQBnAGgAdABzACAAUgBlAHMAZQByAHYAZQBkAC4ACgBDAG8AcAB5
AHIAaQBnAGgAdAAgACgAYwApACAAMgAwADAANgAgAGIAeQAgAFQAYQB2AG0AagBvAG4AZwAgAEIA
YQBoAC4AIABBAGwAbAAgAFIAaQBnAGgAdABzACAAUgBlAHMAZQByAHYAZQBkAC4ACgBEAGUAagBh
AFYAdQAgAGMAaABhAG4AZwBlAHMAIABhAHIAZQAgAGkAbgAgAHAAdQBiAGwAaQBjACAAZABvAG0A
YQBpAG4ACgBEAGUAagBhAFYAdQAgAFMAYQBuAHMAQgBvAGwAZABEAGUAagBhAFYAdQAgAFMAYQBu
AHMAIABCAG8AbABkAFYAZQByAHMAaQBvAG4AIAAyAC4AMwA3AEQAZQBqAGEAVgB1AFMAYQBuAHMA
LQBCAG8AbABkAAAAAwAAAAAAAP/YAFoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAIACAAC//8AAwAB
AAAADAAAAAAAAAACAAEAAQANAAEAAAABAAAACgAuADwAAkRGTFQADmxhdG4AGAAEAAAAAP//AAAA
BAAAAAD//wABAAAAAWtlcm4ACAAAAAEAAAABAAQAAgAAAAEACAACAJwABAAAAKwAyAAHAAoAAAAA
AAD/YQAAAAAAAAAA/7f/twAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP+kAAAAAAAAAAAAAAAAAAAA
AP9hAAAAL/74/vD+8P7wAAD/DQAAAAAAAAAAAAAAAAAAAAAAAP/BAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACAAIAAgAGAAAADAANAAUAAQADAAsAAQACAAMABAAAAAAA
AAAAAAAABQAGAAEAAgAMAAEAAAACAAMABAAFAAAABgAAAAcACAAJAAAAAQAAAAoAkgCUABRERkxU
AHphcmFiAIRhcm1uAIRicmFpAIRjYW5zAIRjaGVyAIRjeXJsAIRnZW9yAIRncmVrAIRoYW5pAIRo
ZWJyAIRrYW5hAIRsYW8gAIRsYXRuAIRtYXRoAIRua28gAIRvZ2FtAIRydW5yAIR0Zm5nAIR0aGFp
AIQABAAAAAD//wAAAAAAAAAAAAAAAA==
"""

class WatermarkError(RuntimeError):
    """Asad Tech mark na lage to saaf error, chup-chaap asal file nahi."""

def bundled_font_path():
    """App ke saath bundle font (PyInstaller _MEIPASS ya script folder),
    warna Windows ki apni font. None ho to mark fail saaf batao."""
    roots = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass))
    roots.append(Path(__file__).resolve().parent)
    roots.append(Path(sys.executable).resolve().parent)
    for r in roots:
        f = r / FONT_FILE
        if f.exists():
            return str(f)
    # App ke andar bundle font (subset, sirf mark ke haroof) — har PC par
    # naam lage, bahar ki font file par inhisaar nahi.
    try:
        dest = app_data_dir() / FONT_FILE
        if not dest.exists() or dest.stat().st_size < 1000:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(base64.b64decode(FONT_B64))
        if dest.exists():
            return str(dest)
    except Exception:
        pass
    windir = os.environ.get("WINDIR") or r"C:\Windows"
    for name in ("segoeuib.ttf", "arialbd.ttf", "segoeui.ttf", "arial.ttf"):
        f = Path(windir) / "Fonts" / name
        if f.exists():
            return str(f)
    return None

def _drawtext_escape(path):
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")

def add_watermark_name(fp):
    """Har download video ke neeche right corner par chhota naam
    AsadSaveByAsadTech, bundle font ke saath. Fail ho to WatermarkError
    saaf message ke saath — asal file chup-chaap nahi di jati."""
    fp = Path(fp)
    if fp.suffix.lower() != ".mp4":
        return str(fp)
    ffmpeg = find_ffmpeg()
    if not ffmpeg or not fp.exists():
        raise WatermarkError(
            "Your video downloaded, but the Asad Tech mark could not be "
            "added because the video tool is missing. Please update "
            "AsadSave by Asad Tech and try again.")
    font = bundled_font_path()
    if not font:
        raise WatermarkError(
            "Your video downloaded, but the Asad Tech mark could not be "
            "added because the bundled font is missing. Please download "
            "the latest AsadSave by Asad Tech and try again.")
    out = fp.with_name(fp.stem + ".wm.mp4")
    vf = ("drawtext=fontfile='" + _drawtext_escape(font) + "'"
          ":text='AsadSaveByAsadTech':fontsize=h/28:fontcolor=white:"
          "box=1:boxcolor=black@0.45:boxborderw=6:x=w-tw-12:y=h-th-10")
    try:
        r = subprocess.run([ffmpeg, "-y", "-i", str(fp), "-vf", vf,
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                            "-c:a", "aac", "-movflags", "+faststart", str(out)],
                           capture_output=True, timeout=3600, **_hidden_kwargs())
    except Exception as exc:
        out.unlink(missing_ok=True)
        raise WatermarkError(
            "Your video downloaded, but adding the Asad Tech mark failed. "
            "The file was not handed over without the mark. Please try "
            "again, or contact Asad Tech on WhatsApp.") from exc
    if r.returncode == 0 and out.exists() and out.stat().st_size > 1000:
        out.replace(fp)
        return str(fp)
    out.unlink(missing_ok=True)
    raise WatermarkError(
        "Your video downloaded, but adding the Asad Tech mark failed. "
        "The file was not handed over without the mark. Please try "
        "again, or contact Asad Tech on WhatsApp.")

def find_duplicate(url, quality, history=None):
    """History mein same link+quality pehle ho to woh entry, warna None."""
    hist = load_json("history.json", []) if history is None else history
    for e in hist:
        if e.get("url") == url and e.get("quality") == quality and e.get("file"):
            return e
    return None

def send_selected_to_usb(files, dest_dir):
    """Selected files USB/folder mein copy. Asal rehti hai, overwrite nahi.
    Returns (copied, skipped[(file, wajah)])."""
    dest = Path(dest_dir)
    if not dest.exists() or not dest.is_dir():
        raise FileNotFoundError("USB drive not found. Connect the USB and try again.")
    total = sum(Path(f).stat().st_size for f in files if Path(f).exists())
    if shutil.disk_usage(dest).free < total:
        raise OSError("Not enough space on the USB drive.")
    copied, skipped = [], []
    for f in files:
        src = Path(f)
        if not src.exists():
            skipped.append((str(f), "file nahi mili")); continue
        target = dest / src.name
        if target.exists():
            skipped.append((str(f), "USB par pehle se hai")); continue
        shutil.copy2(src, target); copied.append(str(target))
    return copied, skipped

def wifi_speed_test(down_bytes=10_000_000, up_bytes=2_000_000, opener=None):
    """Cloudflare se asal download/upload/ping naapo. Fake number nahi."""
    import time
    from urllib.request import Request, urlopen
    def fetch(url, data=None):
        req = Request(url, data=data, headers={"User-Agent": "AsadSave"})
        t0 = time.time()
        with urlopen(req, timeout=30) as resp:
            n = 0
            while True:
                chunk = resp.read(262144)
                if not chunk: break
                n += len(chunk)
        return n, max(time.time() - t0, 0.001)
    _, ping_t = fetch("https://speed.cloudflare.com/__down?bytes=0")
    dn, dt = fetch(f"https://speed.cloudflare.com/__down?bytes={down_bytes}")
    _, ut = fetch("https://speed.cloudflare.com/__up", data=b"0" * up_bytes)
    return {"download_mbps": dn * 8 / dt / 1e6,
            "upload_mbps": up_bytes * 8 / ut / 1e6,
            "ping_ms": ping_t * 1000}

def notify_complete(title, message):
    """Windows notification; na ho to khamoshi, download nahi rukega."""
    try:
        if os.name == "nt":
            ps = ("[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,"
                  "ContentType=WindowsRuntime]>$null;$t=[Windows.UI.Notifications.ToastNotificationManager]"
                  "::GetTemplateContent(0);$t.GetElementsByTagName('text')[0].InnerText='"
                  + message.replace("'", "''")[:120] + "';"
                  "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('AsadSave')"
                  ".Show([Windows.UI.Notifications.ToastNotification]::new($t))")
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps],
                             creationflags=0x08000000)
            return True
    except Exception:
        pass
    return False


def parse_links(text):
    """Ek ya bohat saare links alag karo (space/comma/new line)."""
    return [x for x in re.split(r"[\s,]+", (text or "").strip()) if x]


def unique_urls(urls):
    """Duplicate links ek hi dafa download hon, order waisa hi rahe."""
    seen, out = set(), []
    for u in urls:
        u = (u or "").strip()
        if u and u not in seen:
            seen.add(u); out.append(u)
    return out


def run_downloads(urls, quality, out_dir, progress_hook=None,
                  cancel_event=None, downloader=None,
                  max_workers=MAX_PARALLEL_DOWNLOADS, use_browser_login=True, cookies_file=None):
    """Queue ki saari downloads parallel chalao (ek time par max_workers).

    progress_hook(index, total, progress_dict) har download ke liye bulta hai.
    Returns (done_files, errors). Speed user ke internet aur platform par
    depend karti hai; parallel hone se total bandwidth nahi barhti.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    urls = unique_urls(urls)
    total = len(urls)
    done_files, errors = [], []
    if not urls:
        return done_files, errors
    dl = downloader or download

    def one(i, u):
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled()
        def hook(d):
            if progress_hook:
                progress_hook(i, total, d)
        try:
            path = dl(u, quality, out_dir, hook, cancel_event=cancel_event,
                      use_browser_login=use_browser_login, cookies_file=cookies_file)
        except TypeError:
            path = dl(u, quality, out_dir, hook, cancel_event=cancel_event)
        add_history({"url": u, "quality": quality, "file": path})
        return path

    workers = max(1, min(max_workers, total))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, i, u) for i, u in enumerate(urls, 1)]
        for fut in as_completed(futures):
            try:
                done_files.append(fut.result())
            except Exception as e:
                errors.append(friendly_error(e))
    return done_files, list(dict.fromkeys(errors))


_history_lock = threading.Lock()


def add_history(entry: dict):
    with _history_lock:
        hist = load_json("history.json", [])
        hist.insert(0, entry)
        save_json("history.json", hist[:100])


def engine_version() -> str:
    try:
        import yt_dlp
        return yt_dlp.version.__version__
    except Exception:
        return "not installed"


UPDATE_API = ("https://api.github.com/repos/3brotherawm-art/"
              "asadsave-download/releases/latest")
UPDATE_PAGE = "https://asadtech.vercel.app/asadsave.html"
UPDATE_DOWNLOAD_URL = ("https://github.com/3brotherawm-art/"
                       "asadsave-download/releases/latest/download/AsadSave.exe")


def download_update(dest_dir, latest_tag="", opener=None):
    """Nayi AsadSave.exe khud download karo (auto update).

    Chalti hui exe ko Windows mein overwrite nahi kar sakte, is liye nayi
    file alag naam se save hoti hai; user use khol kar purani band kar de.
    File adhoori/ghalat ho to error, purani file ko kuch nahi hota.
    """
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = f"AsadSave-{latest_tag}.exe" if latest_tag else "AsadSave-new.exe"
    dest = dest_dir / name
    tmp = dest_dir / (name + ".part")
    if opener is None:
        from urllib.request import Request, urlopen
        req = Request(UPDATE_DOWNLOAD_URL, headers={"User-Agent": "AsadSave"})
        with urlopen(req, timeout=60) as resp, open(tmp, "wb") as fh:
            shutil.copyfileobj(resp, fh, length=1024 * 256)
    else:
        tmp.write_bytes(opener(UPDATE_DOWNLOAD_URL))
    data = tmp.read_bytes()[:2]
    if tmp.stat().st_size < 1_000_000 or data != b"MZ":
        tmp.unlink(missing_ok=True)
        raise RuntimeError("Update file theek download nahi hui. "
                           "Website se khud download karen: " + UPDATE_PAGE)
    tmp.replace(dest)
    return str(dest)


def parse_version(text):
    """'v1.1.10.0' -> (1, 1, 10, 0); ghalat ho to (0,)."""
    parts = []
    for chunk in str(text or "").strip().lstrip("vV").split("."):
        digits = "".join(c for c in chunk if c.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def check_for_update(current=VERSION, opener=None):
    """Naya version ho to (True, latest_tag), warna (False, latest_tag).

    Internet na ho ya koi masla ho to khamoshi se (False, None) — software
    kabhi update check ki wajah se nahi rukega.
    """
    try:
        if opener is None:
            from urllib.request import Request, urlopen
            req = Request(UPDATE_API, headers={"User-Agent": "AsadSave"})
            with urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        else:
            data = opener(UPDATE_API)
        latest = str(data.get("tag_name") or "").strip()
        if not latest:
            return False, None
        cur, new = parse_version(current), parse_version(latest)
        pad = max(len(cur), len(new))
        cur += (0,) * (pad - len(cur)); new += (0,) * (pad - len(new))
        if new <= cur:
            return False, latest
        # Sirf tab update ka message do jab Windows exe waqai release mein
        # maujood ho. APK-only release par purani app ko ghalat update
        # message aur download error nahi aana chahiye.
        assets = data.get("assets")
        if isinstance(assets, list) and not any(
                isinstance(a, dict) and a.get("name") == "AsadSave.exe"
                for a in assets):
            return False, latest
        return True, latest
    except Exception:
        return False, None


def update_available_message(current, latest):
    """User ko dikhne wala saaf new-version message."""
    return (f"A new version of AsadSave by Asad Tech is available: {latest}.\n"
            f"You are using v{current}.\n\n"
            "Download the new version for the latest design and fixes. "
            "If you ignore this message, your current version keeps working.")


def run_gui(show_splash=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    # Real professional flat design: solid navy/white, hard borders.
    # Table layout Internet Video Downloader jaisa: sidebar + toolbar +
    # Thumbnail | Source | Destination | Quality | Duration | Size | Status.
    NAVY, NAVY2, YELLOW, GREY, LINE = "#0F2A4A", "#163A63", "#FFC400", "#5A6B7C", "#C9D2DC"
    GREEN = "#1E9E50"
    DARK_BG, DARK_PANEL, DARK_FG, DARK_MUTED = "#121A24", "#1C2836", "#E8EEF4", "#9FB0C1"

    def logo_photo(size):
        """Approved logo safed rounded tile par (navy par navy na ghule)."""
        try:
            from io import BytesIO
            from PIL import Image, ImageDraw, ImageTk
            tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                [0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
            tile.paste(Image.new("RGBA", (size, size), (255, 255, 255, 255)),
                       (0, 0), mask)
            inner = int(size * 0.92)
            logo = Image.open(BytesIO(logo_png_bytes())).convert("RGBA")
            logo = logo.resize((inner, inner), Image.LANCZOS)
            tile.alpha_composite(logo, ((size - inner) // 2, (size - inner) // 2))
            return ImageTk.PhotoImage(tile)
        except Exception:
            return None

    settings = load_json("settings.json", {})
    if show_splash is None:
        show_splash = splash_enabled(settings) and \
            os.environ.get("ASADSAVE_NO_SPLASH", "").lower() not in ("1", "true", "yes")
    dark_mode = {"on": bool(settings.get("dark_mode", False))}
    BG = DARK_BG if dark_mode["on"] else "#FBFCFE"
    FG = DARK_FG if dark_mode["on"] else "#17202A"
    root = tk.Tk()
    root.title(f"{APP_NAME} by {COMPANY}")
    root.geometry("1180x780")
    root.minsize(980, 640)
    root.configure(bg=BG)
    if show_splash:
        root.withdraw()   # pehle splash, main screen baad mein (flash na ho)
    try:
        _ico = Path(sys.executable).parent / "asadsave.ico"
        if _ico.exists():
            root.iconbitmap(str(_ico))
    except Exception:
        pass
    try:
        _logo_icon = tk.PhotoImage(data=LOGO_PNG_B64)
        root.iconphoto(True, _logo_icon)
        root._logo_icon = _logo_icon   # reference zinda rakho
    except Exception:
        pass

    style = ttk.Style()
    try:
        style.theme_use("vista")
    except tk.TclError:
        pass
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=FG,
                    font=("Segoe UI", 10))
    style.configure("Head.TLabel", font=("Segoe UI", 11, "bold"),
                    foreground="#BFD3EA" if dark_mode["on"] else NAVY)
    style.configure("Small.TLabel", font=("Segoe UI", 9),
                    foreground=DARK_MUTED if dark_mode["on"] else GREY)
    style.configure("TEntry", fieldbackground=DARK_PANEL if dark_mode["on"] else "white",
                    foreground=FG)
    style.configure("TCombobox", fieldbackground=DARK_PANEL if dark_mode["on"] else "white",
                    foreground=FG)
    style.configure("Treeview", font=("Segoe UI", 10), rowheight=58,
                    background=BG, fieldbackground=BG, foreground=FG)
    style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                    foreground="#BFD3EA" if dark_mode["on"] else NAVY,
                    background=DARK_PANEL if dark_mode["on"] else "#EDF1F5")

    # ---------- state ----------
    items = []               # DownloadItem list, table ki har row
    items_lock = threading.Lock()
    active_ids = set()
    next_id = {"n": 1}
    info_sem = threading.Semaphore(3)   # thumbnail/info fetch ek time par 3
    thumb_refs = {}          # PhotoImage references zinda rakho

    # Plan state: pehle cache (offline mein expiry tak), phir backend se
    # fresh check background mein. Expiry guzar jaye to khud Free.
    if userid_plan is not None:
        plan_state = userid_plan.cached_plan_state(settings.get("plan_cache"))
    else:
        plan_state = {"effective_plan": "FREE", "status": "free",
                      "unlock_4k": False, "unlock_8k": False,
                      "expires_at": None}
    ui_refs = {}   # quality_box waghera baad mein bante hain

    folder_var = tk.StringVar(value=settings.get("folder", str(default_download_dir())))
    login_var = tk.BooleanVar(value=settings.get("browser_login", True))
    cookies_var = tk.StringVar(value=settings.get("cookies_file", ""))
    quality_var = tk.StringVar(value=normalize_saved_quality(
        settings.get("quality", "720p HD"),
        unlock_4k=plan_state.get("unlock_4k"),
        unlock_8k=plan_state.get("unlock_8k")))
    # Aakhri Free quality yaad rakho: 🔒 4K/8K select ho to selection isi par
    # wapas jayegi, locked quality kabhi selected/use nahi hogi.
    last_free_quality = {"label": quality_var.get()}
    dark_var = tk.BooleanVar(value=dark_mode["on"])
    auto_update_var = tk.BooleanVar(value=settings.get("auto_update", True))
    splash_var = tk.BooleanVar(value=splash_enabled(settings))
    anim_var = tk.BooleanVar(value=animations_enabled(settings))
    url_var = tk.StringVar()
    playlist_var = tk.BooleanVar(value=settings.get("playlist", False))
    subtitles_var = tk.BooleanVar(value=settings.get("subtitles", False))
    status_var = tk.StringVar(value="Ready. Link paste karke + dabayen.")
    plan_label_var = tk.StringVar(
        value=userid_plan.plan_label(plan_state) if userid_plan else "Plan: Free")
    footer_plan_var = tk.StringVar()

    def save_settings():
        # Locked (4K/8K) quality kabhi save nahi hogi, warna agli dafa
        # software usi locked quality par khul jata tha.
        save_json("settings.json", {"quality": normalize_saved_quality(
                                        quality_var.get(),
                                        unlock_4k=plan_state.get("unlock_4k"),
                                        unlock_8k=plan_state.get("unlock_8k")),
                                    "folder": folder_var.get(),
                                    "browser_login": login_var.get(),
                                    "cookies_file": cookies_var.get(),
                                    "dark_mode": dark_var.get(),
                                    "auto_update": auto_update_var.get(),
                                    "show_splash": splash_var.get(),
                                    "smooth_animations": anim_var.get(),
                                    "user_id": settings.get("user_id", ""),
                                    "plan_cache": settings.get("plan_cache")})

    def current_user_id():
        uid = settings.get("user_id", "")
        if userid_plan is not None and not userid_plan.is_valid_user_id(uid):
            uid = userid_plan.generate_user_id()
            settings["user_id"] = uid
        return uid

    def footer_plan_text():
        u4 = "4K Ultra HD Active" if plan_state.get("unlock_4k") else \
            "🔒 4K Ultra HD — Rs 299/month"
        u8 = "8K Active" if plan_state.get("unlock_8k") else \
            "🔒 8K — Rs 499/month"
        return ("FREE: 144p (31 Dec 2026 tak) • 240p • 360p • 480p • "
                f"720p HD • 1080p Full HD • MP3   |   {u4}   {u8}")

    def apply_plan_state(state):
        """Naya plan state lagao: dropdown tala, footer, settings label."""
        plan_state.clear(); plan_state.update(state)
        settings["plan_cache"] = {k: state.get(k) for k in
                                  ("plan", "effective_plan", "status",
                                   "unlock_4k", "unlock_8k", "expires_at",
                                   "price_pkr", "checked_at")}
        if userid_plan is not None:
            plan_label_var.set(userid_plan.plan_label(plan_state))
        footer_plan_var.set(footer_plan_text())
        box = ui_refs.get("quality_box")
        if box is not None:
            box.configure(values=available_quality_labels(
                unlock_4k=plan_state.get("unlock_4k"),
                unlock_8k=plan_state.get("unlock_8k")))
            # Selected quality ab locked ho gayi (expiry) to Free par wapas
            current = resolve_quality(quality_var.get())
            if QUALITIES[current]["pro"] and not quality_unlocked(
                    current, plan_state.get("unlock_4k"),
                    plan_state.get("unlock_8k")):
                quality_var.set(last_free_quality["label"])
            elif QUALITIES[current]["pro"]:
                quality_var.set(current)  # tala wala label saaf naam ho jaye
        save_settings()

    def refresh_plan_async(on_done=None, announce=False):
        """Backend par User ID register + plan check (background thread).

        Internet na ho to cached plan expiry tak chalta rehta hai,
        software rukta nahi. on_done(state, error) UI thread par bulta hai.
        """
        if userid_plan is None:
            if on_done:
                on_done(plan_state, "Plan module available nahi")
            return
        uid = current_user_id()
        def work():
            try:
                state = userid_plan.register_and_check(
                    uid, platform="windows", app_version=VERSION,
                    device="Windows PC")
                error = None
            except Exception as e:
                state, error = None, str(e)
            def done():
                if state is not None:
                    apply_plan_state(state)
                    if announce or plan_state.get("effective_plan") != "FREE":
                        status_var.set(userid_plan.plan_label(plan_state))
                elif announce:
                    status_var.set("Plan check nahi hua (internet check "
                                   "karen). " +
                                   userid_plan.plan_label(plan_state))
                if on_done:
                    on_done(plan_state, error)
            root.after(0, done)
        threading.Thread(target=work, daemon=True).start()

    def show_upgrade_popup(quality="4K Ultra HD"):
        """Lock/Upgrade par tap: WhatsApp number bara dikhao, rabta karwao."""
        quality = resolve_quality(quality) if quality in PAID_PLANS or str(quality).startswith("🔒") else quality
        uid = current_user_id()
        bg = DARK_BG if dark_mode["on"] else "white"
        fg = DARK_FG if dark_mode["on"] else "#17202A"
        win = tk.Toplevel(root)
        win.title("Upgrade Your Plan")
        win.configure(bg=bg)
        win.resizable(False, False)
        win.transient(root)
        tk.Label(win, text="🔒  Upgrade Your Plan", font=("Segoe UI", 16, "bold"),
                 bg=NAVY, fg="white", padx=18, pady=12).pack(fill="x")
        if quality in PAID_PLANS:
            plan = PAID_PLANS[quality]
            head = f"{quality} — {plan['label']} Rs {plan['price_rs_month']}/month"
        else:
            head = "Playlist / Batch — Paid Plan"
        tk.Label(win, text=head, font=("Segoe UI", 12, "bold"), bg=bg, fg=fg).pack(padx=18, pady=(14, 4))
        tk.Label(win, text="🔒 4K Ultra HD — Rs 299/month      🔒 8K — Rs 499/month",
                 font=("Segoe UI", 10), bg=bg, fg=fg).pack(padx=18)
        tk.Label(win, text="Upgrade ke liye is WhatsApp number par rabta karen:",
                 font=("Segoe UI", 11), bg=bg, fg=fg).pack(padx=18, pady=(14, 4))
        tk.Label(win, text=WHATSAPP_NUMBER, font=("Segoe UI", 24, "bold"),
                 bg="#128C4B", fg="white", padx=22, pady=10).pack(padx=18)
        tk.Label(win, text=f"Apni User ID bhejen: {uid}\n"
                           "Payment ke baad aap ka plan active ho jayega aur tala khul jayega.",
                 font=("Segoe UI", 10), bg=bg, fg=fg, justify="center").pack(padx=18, pady=10)
        brow = tk.Frame(win, bg=bg); brow.pack(padx=18, pady=(2, 16))
        def _open_whatsapp():
            webbrowser.open(upgrade_whatsapp_url(quality, uid))
        tk.Button(brow, text="WhatsApp par Rabta Karo", command=_open_whatsapp,
                  bg="#128C4B", fg="white", activebackground=GREEN,
                  activeforeground="white", font=("Segoe UI", 11, "bold"),
                  relief="flat", bd=0, padx=14, pady=8, cursor="hand2").pack(side="left")
        def _copy_number():
            root.clipboard_clear(); root.clipboard_append(WHATSAPP_NUMBER)
            status_var.set(f"WhatsApp number copy ho gaya: {WHATSAPP_NUMBER}")
        tk.Button(brow, text="Number Copy Karo", command=_copy_number,
                  font=("Segoe UI", 11), padx=12, pady=8, cursor="hand2").pack(side="left", padx=8)
        def _check_plan():
            status_var.set("Plan check ho raha hai...")
            def _done(state, error):
                if quality in PAID_PLANS and quality_unlocked(
                        quality, state.get("unlock_4k"),
                        state.get("unlock_8k")):
                    quality_var.set(quality)
                    status_var.set(f"{quality} active hai — tala khul gaya!")
                    win.destroy()
                elif error:
                    status_var.set("Plan check nahi hua, internet check karen.")
                else:
                    status_var.set("Plan abhi active nahi hai. Payment ke "
                                   "baad dobara Plan Check karen.")
            refresh_plan_async(on_done=_done)
        tk.Button(brow, text="Plan Check Karo", command=_check_plan,
                  font=("Segoe UI", 11, "bold"), padx=12, pady=8,
                  cursor="hand2").pack(side="left", padx=(0, 8))
        tk.Button(brow, text="Abhi Nahi", command=win.destroy,
                  font=("Segoe UI", 11), padx=12, pady=8, cursor="hand2").pack(side="left")
        win.grab_set()
        return win

    def apply_theme():
        """Dark/Light mode foran lagao, restart ki zaroorat nahi."""
        dark = dark_var.get()
        dark_mode["on"] = dark
        bg = DARK_BG if dark else "white"
        fg = DARK_FG if dark else "#17202A"
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("Head.TLabel", foreground="#BFD3EA" if dark else NAVY)
        style.configure("Small.TLabel", foreground=DARK_MUTED if dark else GREY)
        style.configure("TEntry", fieldbackground=DARK_PANEL if dark else "white", foreground=fg)
        style.configure("TCombobox", fieldbackground=DARK_PANEL if dark else "white", foreground=fg)
        style.configure("Treeview", background=bg, fieldbackground=bg, foreground=fg)
        style.configure("Treeview.Heading",
                        foreground="#BFD3EA" if dark else NAVY,
                        background=DARK_PANEL if dark else "#EDF1F5")
        bg_map = {"white": DARK_BG, DARK_BG: "white",
                  "#EDF1F5": DARK_PANEL, DARK_PANEL: "#EDF1F5"}
        fg_map = {"#17202A": DARK_FG, DARK_FG: "#17202A",
                  GREY: DARK_MUTED, DARK_MUTED: GREY,
                  NAVY: "#BFD3EA", "#BFD3EA": NAVY}
        def walk(widget):
            yield widget
            for child in widget.winfo_children():
                yield from walk(child)
        for widget in walk(root):
            # sidebar hamesha navy rehta hai
            if widget is sidebar or str(widget).startswith(str(sidebar) + "."):
                continue
            try:
                cur_bg = str(widget.cget("bg"))
            except Exception:
                cur_bg = ""
            want_bg = bg if cur_bg in ("white", DARK_BG) else bg_map.get(cur_bg)
            if want_bg and want_bg != cur_bg:
                try:
                    widget.configure(bg=want_bg)
                except Exception:
                    pass
            try:
                cur_fg = str(widget.cget("fg"))
            except Exception:
                cur_fg = ""
            # navy/green buttonon ka safed text waisa hi rahe
            if cur_bg not in (NAVY, NAVY2, GREEN) and cur_fg in fg_map:
                try:
                    widget.configure(fg=fg_map[cur_fg] if dark else
                                     {v: k for k, v in fg_map.items()}.get(cur_fg, cur_fg))
                except Exception:
                    pass
        root.configure(bg=bg)
        save_settings()
        status_var.set("Dark Mode is on." if dark else "Light Mode is on.")


    # ---------- layout: sidebar + pages ----------
    sidebar = tk.Frame(root, bg=NAVY, width=228)
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)
    sidebar_logo_photo = logo_photo(96)
    if sidebar_logo_photo is not None:
        tk.Label(sidebar, image=sidebar_logo_photo, bg=NAVY).pack(pady=(16, 6))
    else:
        # PIL na ho to purana AS box (software phir bhi chalega)
        logo = tk.Frame(sidebar, bg=NAVY, highlightbackground="white",
                        highlightthickness=2, width=54, height=54)
        logo.pack(pady=(16, 6)); logo.pack_propagate(False)
        tk.Label(logo, text="AS", font=("Segoe UI", 20, "bold"),
                 bg=NAVY, fg="white").pack(pady=(4, 0))
        tk.Frame(logo, bg=YELLOW, height=4, width=34).pack()
    tk.Label(sidebar, text=APP_NAME, font=("Segoe UI", 24, "bold"),
             bg=NAVY, fg="white").pack()
    tk.Label(sidebar, text=f"by {COMPANY}", font=("Segoe UI", 11, "bold"),
             bg=NAVY, fg="white").pack()
    tk.Label(sidebar, text="Technology for Everyone", font=("Segoe UI", 9),
             bg=NAVY, fg="#8FA8C4").pack(pady=(2, 18))

    content = tk.Frame(root, bg=BG)
    content.pack(side="left", fill="both", expand=True)
    pages = {}
    for name in ("download", "history", "speed", "settings", "about"):
        pages[name] = tk.Frame(content, bg=BG)
    nav_buttons = {}

    # ---------- Meta-style smooth animation engine ----------
    # Har animation ~60fps (16ms), ease-out cubic/back, kul 250-450ms.
    # Settings > Smooth animations OFF ho to sab foran (bina animation).
    anim_state = {"progress": 0.0, "target": 0.0, "prog_job": None,
                  "page_job": None, "toast_job": None}

    def _anim_on():
        try:
            return bool(anim_var.get())
        except Exception:
            return True

    def animate_progress():
        """Progress bar Meta jaisi smooth fill, jhatka na mare."""
        anim_state["prog_job"] = None
        cur, tgt = anim_state["progress"], anim_state["target"]
        if not _anim_on() or abs(tgt - cur) < 0.4:
            anim_state["progress"] = tgt
            progress.configure(value=tgt)
            return
        # ease-out: farq ka 18% har frame, aakhir mein naram
        anim_state["progress"] = cur + (tgt - cur) * 0.18
        progress.configure(value=anim_state["progress"])
        anim_state["prog_job"] = root.after(16, animate_progress)

    def set_progress_smooth(value):
        anim_state["target"] = max(0.0, min(100.0, float(value)))
        if anim_state["prog_job"] is None:
            animate_progress()

    def slide_in(frame, step=0, steps=18):
        """Poora page neeche-right se smooth upar aaye (fade-up feel)."""
        if anim_state["page_job"] is not None:
            try:
                root.after_cancel(anim_state["page_job"])
            except Exception:
                pass
            anim_state["page_job"] = None
        if not _anim_on():
            frame.place_forget()
            frame.pack(fill="both", expand=True)
            return
        try:
            if step <= steps:
                x, y = anim_offset(step / steps)
                frame.place(x=x, y=y, relwidth=1, relheight=1)
                anim_state["page_job"] = root.after(
                    16, lambda: slide_in(frame, step + 1, steps))
            else:
                anim_state["page_job"] = None
                frame.place_forget()
                frame.pack(fill="both", expand=True)
                stagger_children(frame)
        except Exception:
            frame.place_forget()
            frame.pack(fill="both", expand=True)

    def stagger_children(frame):
        """Page ke sections/cards ek ek karke halka sa ubhar kar aayein.

        Tk pack layout tode baghair: har top-level section ko bari bari
        halki highlight border se ubhara jata hai (55ms stagger).
        """
        if not _anim_on():
            return
        try:
            kids = [w for w in frame.winfo_children()
                    if w.winfo_manager() == "pack"]
        except Exception:
            return
        for i, w in enumerate(kids[:8]):
            def _pulse(widget=w):
                try:
                    old = str(widget.cget("highlightbackground"))
                    widget.configure(highlightbackground="#35C759",
                                     highlightthickness=1)
                    root.after(180, lambda: widget.configure(
                        highlightbackground=old, highlightthickness=0))
                except Exception:
                    pass
            root.after(stagger_delay(i), _pulse)

    def hover_animate(button, normal_bg, hover_bg):
        """Button hover par rang smooth badle, press par halka dabay."""
        state = {"job": None, "t": 0.0}
        def _step(target):
            if state["job"] is not None:
                try:
                    root.after_cancel(state["job"])
                except Exception:
                    pass
            def tick():
                state["t"] += 0.25 if target > state["t"] else -0.25
                state["t"] = max(0.0, min(1.0, state["t"]))
                try:
                    button.configure(bg=lerp_color(normal_bg, hover_bg,
                                                   state["t"]))
                except Exception:
                    return
                if state["t"] != target:
                    state["job"] = root.after(16, tick)
            tick()
        if _anim_on():
            button.bind("<Enter>", lambda e: _step(1.0), add="+")
            button.bind("<Leave>", lambda e: _step(0.0), add="+")
            # press scale feel: padding halka kam, chorne par wapas
            def _press(_e):
                try:
                    button.configure(padx=max(4, int(button.cget("padx")) - 1))
                except Exception:
                    pass
            def _release(_e):
                try:
                    button.configure(padx=int(button.cget("padx")) + 1)
                except Exception:
                    pass
            button.bind("<ButtonPress-1>", _press, add="+")
            button.bind("<ButtonRelease-1>", _release, add="+")

    def show_toast(message):
        """Notification neeche-right se slide-in hokar aaye, khud jaye."""
        try:
            toast = tk.Label(root, text="  ✓  " + message + "  ",
                             font=("Segoe UI", 10, "bold"), bg=NAVY,
                             fg="white", padx=14, pady=10)
            if not _anim_on():
                toast.place(relx=1.0, rely=1.0, x=-18, y=-18, anchor="se")
                root.after(3200, toast.destroy)
                return
            def _in(step=0, steps=16):
                try:
                    x, y = anim_offset(step / steps, dx=0, dy=70)
                    toast.place(relx=1.0, rely=1.0, x=-18,
                                y=-18 + y, anchor="se")
                    if step < steps:
                        root.after(16, lambda: _in(step + 1, steps))
                    else:
                        root.after(3000, lambda: _out())
                except Exception:
                    pass
            def _out(step=0, steps=12):
                try:
                    x, y = anim_offset(1 - step / steps, dx=0, dy=70)
                    toast.place(relx=1.0, rely=1.0, x=-18,
                                y=-18 + y, anchor="se")
                    if step < steps:
                        root.after(16, lambda: _out(step + 1, steps))
                    else:
                        toast.destroy()
                except Exception:
                    pass
            _in()
        except Exception:
            pass

    def show_page(name):
        for n, frame in pages.items():
            frame.pack_forget()
            frame.place_forget()
        slide_in(pages[name])
        for n, btn in nav_buttons.items():
            btn.configure(bg=NAVY2 if n == name else NAVY,
                          fg="white" if n == name else "#BFD3EA")
        if name == "history":
            refresh_history()

    for label, name in (("⬇  Download", "download"),
                        ("🕘  History", "history"),
                        ("📶  Wi-Fi Speed Test", "speed"),
                        ("⚙  Settings", "settings"),
                        ("ℹ  About Asad Tech", "about")):
        btn = tk.Button(sidebar, text=label, anchor="w", relief="flat", bd=0,
                        bg=NAVY, fg="#BFD3EA", activebackground=NAVY2,
                        activeforeground="white", font=("Segoe UI", 11),
                        padx=16, pady=9, cursor="hand2",
                        command=lambda n=name: show_page(n))
        btn.pack(fill="x")
        hover_animate(btn, NAVY, NAVY2)
        if name not in nav_buttons:
            nav_buttons[name] = btn
    _planbox = tk.Frame(sidebar, bg=NAVY2)
    _planbox.pack(side="bottom", fill="x", padx=14, pady=(10, 6))
    tk.Label(_planbox, text="Free plan", font=("Segoe UI", 11, "bold"),
             bg=NAVY2, fg="white").pack(anchor="w", padx=12, pady=(10, 0))
    tk.Label(_planbox, text="Downloads up to 1080p, free forever.\n4K Rs 299/month · 8K Rs 499/month",
             font=("Segoe UI", 9), bg=NAVY2, fg="#B9C9DE",
             justify="left").pack(anchor="w", padx=12, pady=(2, 10))
    tk.Label(sidebar, text=f"AsadSave v{VERSION} for Windows\n© {COMPANY}. All rights reserved.",
             font=("Segoe UI", 8), bg=NAVY, fg="#8FA8C4",
             justify="left").pack(side="bottom", anchor="w", padx=16, pady=(0, 14))

    page = pages["download"]
    tk.Label(page, text="ASADSAVE BY ASAD TECH", font=("Segoe UI", 9, "bold"),
             bg=BG, fg="#1877F2").pack(anchor="w", padx=18, pady=(18, 2))
    tk.Label(page, text="Save your video, the simple way.",
             font=("Segoe UI", 24, "bold"), bg=BG,
             fg=DARK_FG if dark_mode["on"] else "#16233A").pack(anchor="w", padx=18)
    tk.Label(page, text="Paste a link to a video you own or have permission to download. "
                        "AsadSave saves it as a clean MP4 that plays everywhere — "
                        "your phone, your TV and your LCD, with sound. "
                        "We show the size and quality before anything downloads.",
             font=("Segoe UI", 10), bg=BG, wraplength=880, justify="left",
             fg=DARK_MUTED if dark_mode["on"] else GREY).pack(anchor="w", padx=18, pady=(4, 8))

    # ---------- toolbar ----------
    toolbar = tk.Frame(page, bg=BG)
    toolbar.pack(fill="x", padx=14, pady=6)

    def tool_btn(text, command, bg=None, fg=None, bold=False):
        bg = BG if bg is None else bg
        fg = ("#BFD3EA" if dark_mode["on"] else NAVY) if fg is None else fg
        plain = bg in ("white", DARK_BG)
        b = tk.Button(toolbar, text=text, command=command, bg=bg, fg=fg,
                      activebackground=("#EDF1F5" if not dark_mode["on"] else DARK_PANEL) if plain else NAVY2,
                      activeforeground=fg, relief="solid" if plain else "flat",
                      bd=1 if plain else 0,
                      font=("Segoe UI", 10, "bold" if bold else "normal"),
                      padx=8, pady=6, cursor="hand2")
        b.pack(side="left", padx=(0, 6))
        hover_bg = "#EDF1F5" if plain and not dark_mode["on"] else NAVY2
        try:
            hover_animate(b, bg if str(bg).startswith("#") else "#FFFFFF",
                          hover_bg)
        except Exception:
            b.bind("<Enter>", lambda e, b=b: b.configure(bg=hover_bg))
            b.bind("<Leave>", lambda e, b=b, bg=bg: b.configure(bg=bg))
        return b

    tool_btn("⬇  Paste link & Download", lambda: paste_and_start(), bg="#1877F2", fg="white", bold=True)
    ttk.Label(toolbar, text="Quality:").pack(side="left", padx=(4, 2))
    quality_box = ttk.Combobox(toolbar, textvariable=quality_var, state="readonly", width=21,
                 values=available_quality_labels(
                     unlock_4k=plan_state.get("unlock_4k"),
                     unlock_8k=plan_state.get("unlock_8k")))
    quality_box.pack(side="left", padx=(0, 8))
    ui_refs["quality_box"] = quality_box
    footer_plan_var.set(footer_plan_text())
    def _quality_selected(_event=None):
        use_label, locked = quality_after_select(
            quality_var.get(), last_free_quality["label"],
            unlock_4k=plan_state.get("unlock_4k"),
            unlock_8k=plan_state.get("unlock_8k"))
        if locked:
            # Tala wali quality select/use nahi hogi: dropdown wapas Free
            # quality par, aagay sirf Upgrade popup aayega.
            quality_var.set(use_label)
            plan = PAID_PLANS[locked]
            status_var.set(f"🔒 {locked} — {plan['label']} Rs {plan['price_rs_month']}/month. "
                           f"Free quality {use_label} hi rahegi. Upgrade ke liye "
                           f"WhatsApp {WHATSAPP_NUMBER} par rabta karen.")
            show_upgrade_popup(locked)
        else:
            quality_var.set(use_label)
            if not QUALITIES[use_label]["pro"]:
                last_free_quality["label"] = use_label
    quality_box.bind("<<ComboboxSelected>>", _quality_selected)
    tool_btn("▶ Start All", lambda: start_all())
    tool_btn("⏸ Pause All", lambda: pause_all())
    tool_btn("↻ Retry", lambda: retry_selected())
    tool_btn("🗑 Remove", lambda: remove_selected())
    tool_btn("Remove Completed", lambda: remove_completed())
    ttk.Checkbutton(toolbar, text="Full playlist", variable=playlist_var).pack(side="left", padx=4)
    ttk.Checkbutton(toolbar, text="Subtitles where available", variable=subtitles_var).pack(side="left", padx=4)
    tool_btn("Wi-Fi Speed Test", lambda: run_speed_test())

    # ---------- link + folder rows ----------
    url_row = tk.Frame(page, bg=BG)
    url_row.pack(fill="x", padx=14, pady=(2, 4))
    url_entry = ttk.Entry(url_row, textvariable=url_var, font=("Segoe UI", 11))
    url_entry.pack(side="left", fill="x", expand=True)
    url_entry.bind("<Return>", lambda e: plus_add_and_start())
    url_entry.focus_set()
    ttk.Button(url_row, text="Paste", command=lambda: paste_only()).pack(side="left", padx=(8, 0))
    tk.Button(url_row, text="Download", command=lambda: plus_add_and_start(),
              bg=NAVY, fg="white", activebackground=NAVY2, activeforeground="white",
              font=("Segoe UI", 12, "bold"), relief="flat", bd=0, padx=26, pady=8,
              cursor="hand2").pack(side="left", padx=(8, 0))

    frow = tk.Frame(page, bg=BG)
    frow.pack(fill="x", padx=14, pady=(0, 6))
    ttk.Label(frow, text="Save Folder:").pack(side="left")
    ttk.Entry(frow, textvariable=folder_var).pack(side="left", fill="x", expand=True, padx=6)
    ttk.Button(frow, text="Browse", command=lambda: folder_var.set(
        filedialog.askdirectory() or folder_var.get())).pack(side="left")
    ttk.Button(frow, text="Open Folder", command=lambda: open_path(folder_var.get())).pack(side="left", padx=6)
    ttk.Label(frow, text="MP4 only · LCD ready · Asad Tech mark on every video",
              style="Small.TLabel").pack(side="right")

    # ---------- table ----------
    bottom = tk.Frame(page, bg=BG)
    bottom.pack(side="bottom", fill="x")
    table_frame = tk.Frame(page, bg=BG, highlightbackground=LINE, highlightthickness=1)
    table_frame.pack(fill="both", expand=True, padx=14)
    columns = ("source", "destination", "quality", "duration", "size", "status")
    tree = ttk.Treeview(table_frame, columns=columns, show="tree headings",
                        selectmode="extended")
    tree.heading("#0", text="Thumbnail")
    for col, text, width in (("source", "Source", 205), ("destination", "Destination", 205),
                             ("quality", "Quality", 92), ("duration", "Duration", 72),
                             ("size", "Size", 82), ("status", "Status", 215)):
        tree.heading(col, text=text)
        tree.column(col, width=width, anchor="w")
    tree.column("#0", width=112, anchor="center", stretch=False)
    vsb = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    tree.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")
    tree.tag_configure("completed", foreground=GREEN)
    tree.tag_configure("failed", foreground="#C0392B")
    tree.tag_configure("paused", foreground=GREY)

    progress = ttk.Progressbar(bottom, mode="determinate", maximum=100)
    progress.pack(fill="x", padx=14, pady=(8, 4))
    ttk.Label(bottom, textvariable=status_var, wraplength=980).pack(anchor="w", padx=14)
    tk.Frame(bottom, bg=LINE, height=1).pack(fill="x", padx=14, pady=(6, 6))
    ttk.Label(bottom, textvariable=footer_plan_var,
              style="Small.TLabel").pack()
    ttk.Label(bottom, text=f"Upgrade WhatsApp: {WHATSAPP_NUMBER}   |   AsadSave Version v{VERSION}  |  by {COMPANY}",
              style="Small.TLabel").pack(pady=(2, 10))

    # ---------- thumbnails ----------
    def placeholder_thumb(platform):
        key = f"ph-{platform}"
        if key in thumb_refs:
            return thumb_refs[key]
        try:
            from PIL import Image, ImageDraw, ImageTk
            img = Image.new("RGB", (96, 54), NAVY)
            d = ImageDraw.Draw(img)
            label = {"youtube": "YouTube", "tiktok": "TikTok",
                     "instagram": "Instagram"}.get(platform, "Website")
            d.text((48, 27), label, fill="white", anchor="mm")
            photo = ImageTk.PhotoImage(img)
        except Exception:
            photo = None
        thumb_refs[key] = photo
        return photo

    def set_thumb(item, photo):
        if photo is None:
            return
        thumb_refs[item.id] = photo
        if tree.exists(str(item.id)):
            tree.item(str(item.id), image=photo)

    def load_real_thumb(item, thumb_url):
        try:
            from io import BytesIO
            from urllib.request import Request, urlopen
            from PIL import Image, ImageTk
            req = Request(thumb_url, headers={"User-Agent": "AsadSave"})
            with urlopen(req, timeout=10) as resp:
                data = resp.read(2_000_000)
            img = Image.open(BytesIO(data)).convert("RGB")
            img.thumbnail((96, 54))
            canvas = Image.new("RGB", (96, 54), NAVY)
            canvas.paste(img, ((96 - img.width) // 2, (54 - img.height) // 2))
            photo = ImageTk.PhotoImage(canvas)
            root.after(0, lambda: set_thumb(item, photo))
        except Exception:
            pass

    # ---------- table helpers ----------
    def row_values(item):
        ok, platform = validate_url(item.url)
        source = f"[{platform_label(platform) if ok else '?'}] {item.url}"
        dest = item.destination or item.title or "—"
        return (source, dest, item.quality, format_duration(item.duration),
                format_size(item.size_bytes), item.status_text())

    def insert_row(item):
        ok, platform = validate_url(item.url)
        photo = placeholder_thumb(platform if ok else GENERIC_PLATFORM)
        tree.insert("", "end", iid=str(item.id), text="", image=photo or "",
                    values=row_values(item), tags=("newrow",))
        tree.see(str(item.id))
        if _anim_on():
            # Nayi row halki green chamak se ubhre, phir normal
            tree.tag_configure("newrow", background="#E8F7EE")
            root.after(650, lambda: tree.tag_configure(
                "newrow", background=BG))

    def update_row(item):
        if not tree.exists(str(item.id)):
            return
        tag = {"Completed": "completed", "Failed": "failed",
               "Paused": "paused", "Cancelled": "paused"}.get(item.status, "")
        tree.item(str(item.id), values=row_values(item), tags=(tag,) if tag else ())
        refresh_overall()

    def refresh_overall():
        with items_lock:
            live = [i for i in items if i.status in ("Downloading", "Finding source", "Queued")]
            done = [i for i in items if i.status == "Completed"]
        if live:
            set_progress_smooth(sum(i.pct for i in live) / len(live))
        elif done:
            set_progress_smooth(100)
        else:
            set_progress_smooth(0)

    def selected_items():
        ids = {int(i) for i in tree.selection()}
        with items_lock:
            return [i for i in items if i.id in ids]

    def open_path(path):
        p = Path(path)
        try:
            if p.is_dir():
                p.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(p))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(p)])
            else:
                subprocess.Popen(["xdg-open", str(p)])
        except Exception as e:
            messagebox.showerror(APP_NAME, friendly_error(e))

    def run_speed_test():
        status_var.set("Wi-Fi speed test chal raha hai... download, upload aur ping naap raha hai.")
        def work():
            try:
                r = wifi_speed_test()
                msg = (f"Wi-Fi Speed: Download {r['download_mbps']:.1f} Mbps  •  "
                       f"Upload {r['upload_mbps']:.1f} Mbps  •  Ping {r['ping_ms']:.0f} ms")
            except Exception as e:
                msg = "Speed test nahi ho saka: " + friendly_error(e)
            root.after(0, lambda: (status_var.set(msg),
                                   messagebox.showinfo(APP_NAME + " — Wi-Fi Speed Test", msg)))
        threading.Thread(target=work, daemon=True).start()

    # ---------- add / info ----------
    def fetch_item_info(item):
        with info_sem:
            try:
                info = fetch_info(item.url, use_browser_login=login_var.get(),
                                  cookies_file=cookies_var.get() or None)
            except Exception:
                return  # info na mile to bhi download try hogi, table mein link hai
        item.title = info.get("title") or item.title
        item.duration = info.get("duration") or item.duration
        if info.get("filesize_approx"):
            item.size_bytes = int(info["filesize_approx"])
        root.after(0, lambda: update_row(item))
        if info.get("thumbnail"):
            load_real_thumb(item, info["thumbnail"])

    def add_links(links, start=True):
        quality_label = quality_var.get()
        quality = resolve_quality(quality_label)
        if QUALITIES[quality]["pro"] and not quality_unlocked(
                quality, plan_state.get("unlock_4k"),
                plan_state.get("unlock_8k")):
            # Kisi bhi raaste se locked quality aa jaye to download shuru
            # nahi hogi, selection Free par wapas aur Upgrade popup aayega.
            quality_var.set(last_free_quality["label"])
            plan = PAID_PLANS[quality]
            status_var.set(f"🔒 {quality} — {plan['label']} Rs {plan['price_rs_month']}/month — "
                           f"Upgrade ke liye WhatsApp {WHATSAPP_NUMBER} par rabta karen. "
                           "Abhi Free mein 1080p tak hai.")
            show_upgrade_popup(quality)
            return 0
        added = bad = dup = 0
        new_items = []
        with items_lock:
            existing = {i.url for i in items}
            for link in links:
                ok, _ = validate_url(link)
                if not ok:
                    bad += 1; continue
                if link in existing:
                    dup += 1; continue
                prev = find_duplicate(link, quality)
                if prev and not messagebox.askyesno(
                        APP_NAME, "Already downloaded — ye video pehle download ho chuki hai:\n"
                        + str(prev.get("file", "")) + "\n\nDobara download karen?"):
                    dup += 1; continue
                item = DownloadItem(next_id["n"], link, quality)
                next_id["n"] += 1
                items.append(item); existing.add(link); new_items.append(item)
                added += 1
        for item in new_items:
            insert_row(item)
            threading.Thread(target=fetch_item_info, args=(item,), daemon=True).start()
        save_settings()
        msg = f"Queue mein kul {len(items)} download hain. Ek time par {MAX_PARALLEL_DOWNLOADS} chalengi, baaki baari se."
        if bad:
            msg += f" {bad} link theek nahi thay, add nahi hue."
        if dup:
            msg += f" {dup} link pehle se table mein thay."
        status_var.set(msg)
        if start and new_items:
            pump()
        return added

    def paste_only():
        try:
            url_var.set(root.clipboard_get().strip())
        except tk.TclError:
            pass

    def paste_and_start():
        paste_only()
        plus_add_and_start()

    def plus_add_and_start():
        links = parse_links(url_var.get())
        if not links:
            status_var.set("Paste a video link first, then press Download.")
            url_entry.focus_set(); return
        if add_links(links, start=True):
            url_var.set("")

    # ---------- download engine (per-item, pause/resume/retry) ----------
    def pump():
        with items_lock:
            slots = MAX_PARALLEL_DOWNLOADS - len(active_ids)
            to_start = []
            for item in items:
                if slots <= 0:
                    break
                if item.status == "Queued":
                    item.status = "Finding source"
                    item.pause_requested = False
                    item.cancel_event = threading.Event()
                    active_ids.add(item.id)
                    to_start.append(item)
                    slots -= 1
        for item in to_start:
            update_row(item)
            threading.Thread(target=worker, args=(item,), daemon=True).start()

    success_refs = {"photo": None, "win": None}
    def show_success(path):
        """Logo wala success screen: Asad Tech logo pop + saaf wording."""
        try:
            old = success_refs.get("win")
            if old is not None and old.winfo_exists():
                old.destroy()
            win = tk.Toplevel(root)
            success_refs["win"] = win
            win.title(f"{APP_NAME} by {COMPANY}")
            win.resizable(False, False); win.transient(root)
            win.configure(bg="white")
            holder = tk.Frame(win, bg="white"); holder.pack(padx=44, pady=30)
            photo = logo_photo(92)
            success_refs["photo"] = photo
            logo_lbl = tk.Label(holder, image=photo, bg="white") if photo else \
                tk.Label(holder, text="A", font=("Segoe UI", 44, "bold"),
                         bg=NAVY, fg="white", padx=26, pady=12)
            logo_lbl.pack()
            if _anim_on():  # logo pop feel: halka upar se smooth aaye
                for i, dy in enumerate((14, 9, 5, 2, 0)):
                    root.after(i * 45, lambda dy=dy: logo_lbl.pack_configure(pady=(dy, 0)))
            tk.Label(holder, text="✓", font=("Segoe UI", 20, "bold"),
                     bg="white", fg=GREEN).pack(pady=(6, 0))
            tk.Label(holder, text="Your video is ready.",
                     font=("Segoe UI", 20, "bold"), bg="white",
                     fg="#16233A").pack(pady=(2, 6))
            tk.Label(holder, wraplength=440, justify="center", bg="white",
                     fg=GREY, font=("Segoe UI", 10),
                     text=(f"Saved by AsadSave by {COMPANY} as a clean MP4 "
                           "with sound, ready for your phone, TV or LCD. "
                           "The small AsadSaveByAsadTech name sits quietly "
                           f"in the corner of the video.\n\n{Path(path).name}")).pack()
            btns = tk.Frame(holder, bg="white"); btns.pack(pady=(18, 0))
            tk.Button(btns, text="Open video", command=lambda: open_path(path),
                      bg=GREEN, fg="white", relief="flat", bd=0,
                      font=("Segoe UI", 11, "bold"), padx=18, pady=9,
                      cursor="hand2").pack(side="left", padx=4)
            tk.Button(btns, text="Open folder",
                      command=lambda: open_path(str(Path(path).parent)),
                      relief="flat", bd=0, bg="#E8EDF4", fg="#16233A",
                      font=("Segoe UI", 11, "bold"), padx=18, pady=9,
                      cursor="hand2").pack(side="left", padx=4)
            tk.Button(btns, text="Send to USB",
                      command=lambda: (win.destroy(), show_page("history")),
                      bg=NAVY, fg="white", relief="flat", bd=0,
                      font=("Segoe UI", 11, "bold"), padx=18, pady=9,
                      cursor="hand2").pack(side="left", padx=4)
            tk.Label(holder, text=f"{APP_NAME} by {COMPANY} · Technology for Everyone",
                     font=("Segoe UI", 8), bg="white", fg=GREY).pack(pady=(16, 0))
        except Exception:
            pass

    def worker(item):
        def hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                item.status = "Downloading"
                item.pct = (done * 100 / total) if total else 0
                item.speed = d.get("speed") or 0
                item.eta = d.get("eta")
                if total:
                    item.size_bytes = total
                if d.get("filename"):
                    item.destination = Path(d["filename"]).name
                root.after(0, lambda: update_row(item))
            elif d.get("status") == "finished":
                item.pct = 100
                root.after(0, lambda: status_var.set("Download complete. Making your MP4 LCD-ready and adding the Asad Tech mark…"))
        try:
            path = download(item.url, item.quality, folder_var.get(), hook,
                            playlist=playlist_var.get(), subtitles=subtitles_var.get(),
                            cancel_event=item.cancel_event,
                            use_browser_login=login_var.get(),
                            cookies_file=cookies_var.get() or None,
                            unlock_4k=plan_state.get("unlock_4k"),
                            unlock_8k=plan_state.get("unlock_8k"))
            item.file = path
            item.destination = Path(path).name
            item.status = "Completed"; item.pct = 100; item.speed = 0; item.eta = None
            try:
                item.size_bytes = Path(path).stat().st_size
            except Exception:
                pass
            add_history({"url": item.url, "quality": item.quality,
                         "file": path, "title": item.title or item.destination})
            notify_complete(APP_NAME, f"Download complete: {Path(path).name}")
            root.after(0, lambda: (status_var.set(f"Your video is ready: {path}"),
                                   show_toast("Download complete"),
                                   show_success(path)))
        except DownloadCancelled:
            item.status = "Paused" if item.pause_requested else "Cancelled"
            item.speed = 0; item.eta = None
            root.after(0, lambda: status_var.set(
                "Download pause ho gayi. Start All / ▶ se wahi se dobara chalegi "
                "(adhoori file se resume try hoga)."))
        except Exception as e:
            item.status = "Failed"; item.error = friendly_error(e)
            item.speed = 0; item.eta = None
            root.after(0, lambda: status_var.set(f"Error: {item.error}"))
        finally:
            with items_lock:
                active_ids.discard(item.id)
            root.after(0, lambda: (update_row(item), pump()))

    # ---------- toolbar actions ----------
    def start_item(item):
        if item.status in ("Paused", "Cancelled", "Failed", "Queued"):
            item.status = "Queued"; item.pct = item.pct if item.status == "Paused" else item.pct
            item.error = ""
            update_row(item)

    def start_all():
        if url_var.get().strip():
            plus_add_and_start()
        with items_lock:
            snapshot = list(items)
        for item in snapshot:
            if item.status in ("Paused", "Cancelled"):
                item.status = "Queued"; update_row(item)
        pump()
        status_var.set("Downloads started.")

    def pause_item(item):
        if item.status in ("Downloading", "Finding source"):
            item.pause_requested = True
            item.cancel_event.set()
        elif item.status == "Queued":
            item.status = "Paused"; update_row(item)

    def pause_all():
        with items_lock:
            snapshot = list(items)
        for item in snapshot:
            pause_item(item)
        status_var.set("Pausing downloads. Press Start All to resume.")

    def retry_selected():
        chosen = selected_items()
        if not chosen:
            status_var.set("Select a failed download first, then press Retry.")
            return
        for item in chosen:
            if item.status in ("Failed", "Cancelled", "Paused"):
                item.status = "Queued"; item.error = ""; item.pct = 0
                update_row(item)
        pump()

    def remove_items(to_remove):
        for item in to_remove:
            if item.status in ("Downloading", "Finding source"):
                item.pause_requested = False
                item.cancel_event.set()
            with items_lock:
                if item in items:
                    items.remove(item)
            if tree.exists(str(item.id)):
                tree.delete(str(item.id))
            thumb_refs.pop(item.id, None)
        refresh_overall()

    def remove_selected():
        chosen = selected_items()
        if not chosen:
            status_var.set("Select a download first, then press Remove.")
            return
        remove_items(chosen)
        status_var.set("Removed from the list. Your file was not deleted.")

    def remove_completed():
        with items_lock:
            done = [i for i in items if i.status == "Completed"]
        remove_items(done)
        status_var.set(f"Cleared {len(done)} completed download(s). Your files are safe in the folder.")

    # double-click: completed file kholo, warna start/pause
    def on_double_click(_event):
        chosen = selected_items()
        if not chosen:
            return
        item = chosen[0]
        if item.status == "Completed" and item.file:
            open_path(item.file)
        elif item.status in ("Downloading", "Finding source"):
            pause_item(item)
        else:
            start_item(item); pump()
    tree.bind("<Double-1>", on_double_click)

    menu = tk.Menu(root, tearoff=0)
    def menu_action(action):
        chosen = selected_items()
        if not chosen:
            return
        item = chosen[0]
        if action == "start":
            start_item(item); pump()
        elif action == "pause":
            pause_item(item)
        elif action == "retry":
            retry_selected()
        elif action == "open_file" and item.file:
            open_path(item.file)
        elif action == "open_folder":
            open_path(str(Path(item.file).parent) if item.file else folder_var.get())
        elif action == "copy":
            root.clipboard_clear(); root.clipboard_append(item.url)
        elif action == "remove":
            remove_selected()
    for label, action in (("▶ Start / Resume", "start"), ("⏸ Pause", "pause"),
                          ("↻ Retry", "retry"), ("Open File", "open_file"),
                          ("Open Folder", "open_folder"), ("Copy Link", "copy"),
                          ("🗑 Remove", "remove")):
        menu.add_command(label=label, command=lambda a=action: menu_action(a))
    def on_right_click(event):
        row = tree.identify_row(event.y)
        if row:
            tree.selection_set(row)
            menu.tk_popup(event.x_root, event.y_root)
    tree.bind("<Button-3>", on_right_click)

    # ---------- history page ----------
    hist = pages["history"]
    ttk.Label(hist, text="Your saved videos", style="Head.TLabel").pack(anchor="w", padx=14, pady=12)
    hist_box = tk.Listbox(hist, font=("Segoe UI", 10), relief="solid", bd=1,
                          selectmode="extended",
                          bg=BG, fg=FG,
                          highlightthickness=0, selectbackground=NAVY,
                          selectforeground="white")
    hist_box.pack(fill="both", expand=True, padx=14)
    hist_entries = {"list": []}

    def refresh_history():
        hist_entries["list"] = load_json("history.json", [])
        hist_box.delete(0, "end")
        if not hist_entries["list"]:
            hist_box.insert("end", "No downloads yet. Your saved videos will appear here.")
        entries = list(hist_entries["list"])
        def _add(i=0):
            # History rows ek ek karke aayein (stagger), zyada hon to foran
            chunk = 1 if (_anim_on() and len(entries) <= 30) else len(entries)
            for e in entries[i:i + chunk]:
                name = e.get("title") or Path(e.get("file", "")).name or e.get("url", "")
                hist_box.insert("end", f"{name}   •   {e.get('quality', '')}   •   {e.get('file', '')}")
            if i + chunk < len(entries):
                root.after(stagger_delay(1, step_ms=35), lambda: _add(i + chunk))
        _add()

    def history_open_file():
        sel = hist_box.curselection()
        if sel and hist_entries["list"]:
            open_path(hist_entries["list"][sel[0]].get("file", folder_var.get()))
    hrow = tk.Frame(hist, bg=BG); hrow.pack(fill="x", padx=14, pady=10)
    ttk.Button(hrow, text="Open File", command=history_open_file).pack(side="left")
    ttk.Button(hrow, text="Open Folder", command=lambda: open_path(folder_var.get())).pack(side="left", padx=6)
    def history_send_usb():
        sel = hist_box.curselection()
        if not sel:
            messagebox.showinfo(APP_NAME, "Select at least one video first, then send it to USB.")
            return
        files = [hist_entries["list"][i].get("file", "") for i in sel]
        dest = filedialog.askdirectory(title="Choose your USB drive or folder")
        if not dest:
            return
        try:
            copied, skipped = send_selected_to_usb(files, dest)
        except Exception as e:
            messagebox.showerror(APP_NAME, str(e)); return
        msg = f"{len(copied)} video(s) copied to USB. Your originals are still on this PC."
        if skipped:
            msg += "\n" + "\n".join(f"Skip: {Path(f).name} — {w}" for f, w in skipped)
        messagebox.showinfo(APP_NAME, msg)
    ttk.Button(hrow, text="Select All",
               command=lambda: hist_box.selection_set(0, "end")).pack(side="left", padx=6)
    ttk.Button(hrow, text="Send Selected to USB", command=history_send_usb).pack(side="left", padx=6)
    ttk.Button(hrow, text="Clear History",
               command=lambda: (save_json("history.json", []), refresh_history())).pack(side="left")

    # ---------- settings page ----------
    sett = pages["settings"]
    ttk.Label(sett, text="Settings", style="Head.TLabel").pack(anchor="w", padx=14, pady=12)
    ttk.Checkbutton(sett, variable=login_var, command=save_settings,
                    text="Bot check aye to mera saved login use karo (Chrome login / Firefox)").pack(anchor="w", padx=14)
    crow = tk.Frame(sett, bg=BG); crow.pack(fill="x", padx=14, pady=8)
    ttk.Label(crow, text="Login file (cookies.txt, optional):").pack(side="left")
    ttk.Entry(crow, textvariable=cookies_var).pack(side="left", fill="x", expand=True, padx=6)
    ttk.Button(crow, text="Choose", command=lambda: (
        cookies_var.set(filedialog.askopenfilename(
            filetypes=[("cookies.txt", "*.txt")]) or cookies_var.get()),
        save_settings())).pack(side="left")

    def firefox_help():
        messagebox.showinfo(APP_NAME,
            "YouTube bot check ka hal:\n\n"
            "Pehla hal (Chrome): neeche \"Chrome se YouTube Login\" dabayen, "
            "khulne wali window mein ek dafa login karen, phir \"Login Save "
            "Karo\" dabayen. Login sirf aap ke PC par save hoga.\n\n"
            "Doosra hal (Firefox): Firefox mein youtube.com par login karen, "
            "software Firefox ka login khud use karega.\n\n"
            "Purane Chrome profile ka login software parh nahi sakta "
            "(Windows encryption), is liye alag window mein ek dafa login "
            "zaroori hai. Phir bhi bot check aye to internet badal kar "
            "(mobile hotspot) ya thodi dair baad try karen. Har video ki "
            "guarantee nahi hai.")
    ttk.Button(sett, text="Login Help (Chrome / Firefox)", command=firefox_help).pack(anchor="w", padx=14, pady=6)

    # Chrome login (Firefox na ho to): alag profile window, login sirf PC par.
    chrome_status_var = tk.StringVar(value="Chrome login save nahi hai.")
    def refresh_chrome_status():
        if chrome_login is None:
            chrome_status_var.set("Chrome login module available nahi hai.")
            return
        st = chrome_login.login_status(app_data_dir())
        chrome_status_var.set(
            f"Chrome login save hai ({st['saved_at']}). Bot check aye to ye khud use hoga."
            if st["saved"] else "Chrome login save nahi hai.")
    def chrome_login_open():
        if chrome_login is None:
            messagebox.showerror(APP_NAME, "Chrome login module available nahi hai.")
            return
        try:
            info = chrome_login.launch_login_window(app_data_dir())
        except chrome_login.ChromeLoginError as e:
            messagebox.showerror(APP_NAME, str(e)); return
        messagebox.showinfo(APP_NAME,
            f"{info['browser_label']} ki window khul gayi hai.\n\n"
            "1. Us window mein apne account se YouTube login karen.\n"
            "2. Koi video chala kar confirm karen.\n"
            "3. Window KHULI rakh kar yahan \"Login Save Karo\" dabayen.\n\n"
            "Ye alag profile hai, ek dafa dobara login hoga.\n\n"
            + chrome_login.LOGIN_RISK_NOTE)
    def chrome_login_save():
        if chrome_login is None:
            return
        def work():
            try:
                _path, count = chrome_login.collect_and_save(app_data_dir())
                msg = f"Login save ho gaya ({count} cookies). Ab window band kar sakte hain."
            except chrome_login.ChromeLoginError as e:
                msg = str(e)
            root.after(0, lambda: (refresh_chrome_status(), messagebox.showinfo(APP_NAME, msg)))
        threading.Thread(target=work, daemon=True).start()
    def chrome_login_delete():
        if chrome_login is None:
            return
        if not messagebox.askyesno(APP_NAME, "Save kiya Chrome login aur profile delete kar den?"):
            return
        try:
            chrome_login.delete_login(app_data_dir())
        except chrome_login.ChromeLoginError as e:
            messagebox.showerror(APP_NAME, str(e)); return
        refresh_chrome_status()
        messagebox.showinfo(APP_NAME, "Chrome login hata diya gaya hai.")
    refresh_chrome_status()
    ttk.Label(sett, textvariable=chrome_status_var, wraplength=900).pack(anchor="w", padx=14, pady=(10, 2))
    lrow = tk.Frame(sett, bg=BG); lrow.pack(fill="x", padx=14, pady=4)
    ttk.Button(lrow, text="Chrome se YouTube Login", command=chrome_login_open).pack(side="left")
    ttk.Button(lrow, text="Login Save Karo", command=chrome_login_save).pack(side="left", padx=6)
    ttk.Button(lrow, text="Login hatao", command=chrome_login_delete).pack(side="left")
    # Meri ID / Plan (Cloudflare backend se online check hota hai)
    _uid = settings.get("user_id", "")
    if userid_plan is not None and not userid_plan.is_valid_user_id(_uid):
        _uid = userid_plan.generate_user_id()
        settings["user_id"] = _uid
    user_id_var = tk.StringVar(value=_uid or "ID available nahi")
    ttk.Label(sett, text="Meri ID / Plan", style="Head.TLabel").pack(anchor="w", padx=14, pady=(14, 2))
    ttk.Label(sett, textvariable=plan_label_var,
              font=("Segoe UI", 11, "bold"),
              wraplength=900).pack(anchor="w", padx=14)
    ttk.Label(sett, text="🔒 4K Plan Rs 299/month, "
              f"🔒 8K Plan Rs 499/month. Upgrade ke liye WhatsApp {WHATSAPP_NUMBER} "
              "par rabta karen aur apni ID bhejen — payment ke baad plan "
              "active hoga, phir Plan Check Karo dabayen, tala khul jayega. "
              "Expiry par plan khud Free ho jata hai.",
              wraplength=900).pack(anchor="w", padx=14)
    urow = tk.Frame(sett, bg=BG); urow.pack(fill="x", padx=14, pady=6)
    ttk.Entry(urow, textvariable=user_id_var, state="readonly", width=22).pack(side="left")
    def _copy_uid():
        root.clipboard_clear(); root.clipboard_append(user_id_var.get())
        messagebox.showinfo(APP_NAME, "User ID copy ho gayi hai.")
    ttk.Button(urow, text="ID Copy Karo", command=_copy_uid).pack(side="left", padx=6)
    ttk.Button(urow, text=f"WhatsApp {WHATSAPP_NUMBER} — Upgrade Karo",
               command=lambda: show_upgrade_popup("4K Ultra HD")).pack(side="left", padx=6)
    ttk.Button(urow, text="Plan Check Karo",
               command=lambda: refresh_plan_async(announce=True)).pack(side="left", padx=6)
    ttk.Checkbutton(sett, variable=dark_var, command=apply_theme,
                    text="🌙 Dark Mode (aankhon ke liye araam, setting yaad rehti hai)").pack(anchor="w", padx=14, pady=(10, 0))
    ttk.Checkbutton(sett, variable=auto_update_var, command=save_settings,
                    text="Auto Update: naya version aye to software khud download kar le "
                         "(purani file ko kuch nahi hota)").pack(anchor="w", padx=14, pady=(4, 0))
    ttk.Checkbutton(sett, variable=anim_var, command=save_settings,
                    text="✨ Smooth animations (Meta style): page, button, progress "
                         "aur notification smooth chalen (band karne se sab foran)").pack(anchor="w", padx=14, pady=(4, 0))
    ttk.Checkbutton(sett, variable=splash_var, command=save_settings,
                    text="Start animation: software khulte hi 2 second ASAD TECH / "
                         "AsadSave logo dikhao (click se skip ho jati hai)").pack(anchor="w", padx=14, pady=(4, 0))
    ttk.Button(sett, text="Check Update Now",
               command=lambda: threading.Thread(target=lambda: update_check(manual=True),
                                                daemon=True).start()).pack(anchor="w", padx=14, pady=8)
    ttk.Label(sett, text="Quality: 144p sirf 31 December 2026 tak hai, 1 January 2027 se "
                         "khud gayab ho jayegi (saved 144p khud 360p ho jayegi).\n"
                         "🔒 4K Ultra HD Rs 299/month aur 🔒 8K Rs 499/month — Paid Plan.",
              wraplength=900).pack(anchor="w", padx=14, pady=8)
    ttk.Label(sett, text=f"AsadSave Version v{VERSION}  |  by {COMPANY}",
              style="Small.TLabel").pack(anchor="w", padx=14, pady=8)

    # ---------- Wi-Fi speed test page ----------
    spd = pages["speed"]
    tk.Label(spd, text="WI-FI SPEED TEST", font=("Segoe UI", 9, "bold"),
             bg=BG, fg="#1877F2").pack(anchor="w", padx=18, pady=(18, 2))
    tk.Label(spd, text="Know your internet speed.", font=("Segoe UI", 24, "bold"),
             bg=BG, fg=DARK_FG if dark_mode["on"] else "#16233A").pack(anchor="w", padx=18)
    tk.Label(spd, text="Check your connection before a big download, so you know "
                       "exactly how long it will take.",
             font=("Segoe UI", 10), bg=BG, fg=GREY).pack(anchor="w", padx=18, pady=(4, 14))
    tk.Button(spd, text="Test my speed", command=lambda: run_speed_test(),
              bg="#1877F2", fg="white", relief="flat", bd=0,
              font=("Segoe UI", 12, "bold"), padx=26, pady=10,
              cursor="hand2").pack(anchor="w", padx=18)
    tk.Label(spd, textvariable=status_var, wraplength=860, bg=BG,
             fg=GREY).pack(anchor="w", padx=18, pady=14)

    # ---------- About Asad Tech page ----------
    abt = pages["about"]
    _abt_photo = logo_photo(92)
    if _abt_photo is not None:
        _l = tk.Label(abt, image=_abt_photo, bg=BG); _l.image = _abt_photo
        _l.pack(anchor="w", padx=18, pady=(22, 8))
    tk.Label(abt, text=f"{APP_NAME} by {COMPANY}", font=("Segoe UI", 24, "bold"),
             bg=BG, fg=DARK_FG if dark_mode["on"] else "#16233A").pack(anchor="w", padx=18)
    tk.Label(abt, wraplength=860, justify="left", bg=BG, fg=GREY,
             font=("Segoe UI", 11),
             text=(f"{COMPANY} is a Pakistan technology company building simple, "
                   "honest software for everyday people: AuraBill for shops, "
                   "AuraGallery for storage, Asad Tools for websites, AsadSave "
                   "for your videos, and Asad Tech Games. Technology for Everyone.\n\n"
                   "Simple, honest pricing: Free up to 1080p · 4K Rs 299/month · "
                   "8K Rs 499/month.\n\n"
                   "Our promise: only download videos you own or have permission "
                   "to save. Every file is a clean MP4 with sound, or we tell you "
                   "clearly why it could not be saved — never a silent, broken file.\n\n"
                   f"AsadSave v{VERSION} for Windows · © {COMPANY}. All rights reserved.")
             ).pack(anchor="w", padx=18, pady=10)

    show_page("download")
    # Software khulte hi User ID register + plan check (background).
    root.after(600, lambda: refresh_plan_async())

    def start_update_download(latest):
        """Popup ke pehle button se public release ki nayi exe download karo."""
        status_var.set(f"Downloading the new version {latest}…")
        def work():
            try:
                path = download_update(folder_var.get(), latest)
            except Exception:
                # Internet/download masla ho to error popup nahi; app chalti
                # rahegi aur status mein website ka raasta dikhega.
                root.after(0, lambda: status_var.set(
                    f"Update download nahi hua. Website se download karen: {UPDATE_PAGE}"))
                return
            def tell_auto():
                status_var.set(f"Naya update {latest} download ho gaya: {path}")
                if messagebox.askyesno(
                        APP_NAME,
                        f"AsadSave ka naya update {latest} download ho gaya hai:\n{path}\n\n"
                        "Nayi file abhi kholen? Purani AsadSave band karke nayi chalayen, "
                        "aap ki settings waisi hi rahengi."):
                    open_path(path)
            root.after(0, tell_auto)
        threading.Thread(target=work, daemon=True).start()

    def show_update_popup(latest):
        """New-version popup: 2 saaf options, doosra app ko chalti rakhta hai."""
        status_var.set(f"A new version of AsadSave by Asad Tech is available: {latest}.")
        win = tk.Toplevel(root)
        win.title("AsadSave Update")
        win.resizable(False, False)
        win.transient(root)
        tk.Label(win, text=f"A new version of AsadSave by Asad Tech is available: {latest}.",
                 font=("Segoe UI", 12, "bold"), wraplength=420,
                 justify="left").pack(anchor="w", padx=18, pady=(16, 6))
        tk.Label(win, text=f"You are using v{VERSION}.\n\n"
                           "Download the new version for the latest design and fixes. "
                           "If you ignore this, your current version keeps working.",
                 font=("Segoe UI", 10), wraplength=420,
                 justify="left").pack(anchor="w", padx=18, pady=(0, 14))
        btns = tk.Frame(win)
        btns.pack(fill="x", padx=18, pady=(0, 16))
        def update_now():
            win.destroy()
            if auto_update_var.get():
                start_update_download(latest)
            else:
                webbrowser.open(UPDATE_PAGE)
        def keep_this():
            win.destroy()
            status_var.set(f"Keeping v{VERSION}. You can update later from Settings.")
        tk.Button(btns, text="Update now", command=update_now,
                  bg=NAVY, fg="white", font=("Segoe UI", 10, "bold"),
                  padx=14, pady=7).pack(side="left")
        tk.Button(btns, text="Keep this version", command=keep_this,
                  font=("Segoe UI", 10), padx=14, pady=7).pack(side="right")
        win.protocol("WM_DELETE_WINDOW", keep_this)
        win.grab_set()
        win.focus_set()

    def update_check(manual=False):
        available, latest = check_for_update()
        if not available:
            if manual:
                if latest is None:
                    msg = "Update check nahi ho saka. Internet check karke dobara try karen."
                elif parse_version(latest) > parse_version(VERSION):
                    msg = (f"New version {latest} aa gaya hai, lekin Windows download "
                           "abhi tayyar nahi hai. Thodi dair baad dobara check karen.")
                else:
                    msg = f"Aap ka version v{VERSION} sab se naya hai."
                root.after(0, lambda msg=msg: messagebox.showinfo(APP_NAME, msg))
            return
        root.after(0, lambda: show_update_popup(latest))
    def schedule_update_check():
        root.after(1200, lambda: threading.Thread(target=update_check, daemon=True).start())
        # Startup fade-in animation
    try:
        if _anim_on():
            root.attributes("-alpha", 0.0)
            def _fade(step=0, steps=18):
                root.attributes("-alpha", ease_out_cubic(step / steps))
                if step < steps:
                    root.after(16, lambda: _fade(step + 1, steps))
            root.after(40, _fade)
    except Exception:
        pass
    # Sidebar logo pop: chhota -> halka bara -> asal size (Meta style)
    try:
        if _anim_on() and sidebar_logo_photo is not None:
            _logo_label = sidebar.winfo_children()[0]
            _sizes = [34, 48, 62, 76, 84, 80, 76]
            def _pop(i=0):
                if i >= len(_sizes):
                    _logo_label.configure(image=sidebar_logo_photo)
                    return
                photo = logo_photo(_sizes[i])
                if photo is not None:
                    _logo_label.configure(image=photo)
                    _logo_label._pop_photo = photo
                root.after(45, lambda: _pop(i + 1))
            root.after(120, _pop)
    except Exception:
        pass
    # Loading dots: Finding source / Downloading par status mein animation
    def _loading_dots(n=0):
        try:
            with items_lock:
                busy = any(i.status in ("Finding source", "Downloading") for i in items)
            if busy:
                base = status_var.get().rstrip(".")
                status_var.set(base + "." * (n % 4))
        except Exception:
            pass
        root.after(380 if _anim_on() else 900, lambda: _loading_dots(n + 1))
    root.after(900, _loading_dots)

    def run_splash():
        """2 second ki start animation: ASAD TECH -> AsadSave logo -> main.

        Click ya koi key dabane se foran skip. Kuch bhi ghalat ho to main
        screen phir bhi khulegi — splash kabhi software ko nahi rokega.
        """
        state = {"done": False, "elapsed": 0, "after_id": None}
        splash = tk.Toplevel(root)
        splash.overrideredirect(True)
        splash.configure(bg=NAVY)
        width, height = 680, 420
        x = max(0, (splash.winfo_screenwidth() - width) // 2)
        y = max(0, (splash.winfo_screenheight() - height) // 2)
        splash.geometry(f"{width}x{height}+{x}+{y}")
        try:
            splash.attributes("-topmost", True)
        except Exception:
            pass

        body = tk.Frame(splash, bg=NAVY)
        body.pack(fill="both", expand=True)

        # Hissa 1: ASAD TECH bara
        phase_company = tk.Frame(body, bg=NAVY)
        tk.Label(phase_company, text="ASAD TECH",
                 font=("Segoe UI", 46, "bold"), bg=NAVY, fg="white").pack(pady=(120, 6))
        tk.Frame(phase_company, bg=YELLOW, height=4, width=180).pack()
        tk.Label(phase_company, text="Technology for Everyone",
                 font=("Segoe UI", 14), bg=NAVY, fg="#BFD3EA").pack(pady=(12, 0))

        # Hissa 2: AsadSave logo + naam
        phase_app = tk.Frame(body, bg=NAVY)
        splash_logo_photo = logo_photo(128)
        if splash_logo_photo is not None:
            tk.Label(phase_app, image=splash_logo_photo, bg=NAVY).pack(pady=(52, 10))
            phase_app._logo_photo = splash_logo_photo
        tk.Label(phase_app, text=APP_NAME, font=("Segoe UI", 36, "bold"),
                 bg=NAVY, fg="white").pack()
        tk.Label(phase_app, text=f"by {COMPANY}  •  Video Downloader  •  v{VERSION}",
                 font=("Segoe UI", 12), bg=NAVY, fg="#BFD3EA").pack(pady=(6, 0))

        phase_company.pack(fill="both", expand=True)

        # Neeche progress line + skip hint
        bar_bg = tk.Frame(splash, bg=NAVY2, height=5)
        bar_bg.pack(side="bottom", fill="x")
        bar_bg.pack_propagate(False)
        bar = tk.Frame(bar_bg, bg=YELLOW, height=5, width=0)
        bar.place(x=0, y=0, height=5, width=0)
        tk.Label(splash, text="Skip karne ke liye click karen",
                 font=("Segoe UI", 9), bg=NAVY, fg="#7E97B0").pack(side="bottom", pady=(0, 10))

        def finish(_event=None):
            if state["done"]:
                return
            state["done"] = True
            if state["after_id"]:
                try:
                    root.after_cancel(state["after_id"])
                except Exception:
                    pass
            try:
                splash.destroy()
            except Exception:
                pass
            root.deiconify()
            root.lift()
            try:
                url_entry.focus_set()
            except Exception:
                pass
            schedule_update_check()

        def tick():
            if state["done"]:
                return
            state["elapsed"] += 50
            phase = splash_phase(state["elapsed"])
            if phase == "app" and phase_company.winfo_ismapped():
                phase_company.pack_forget()
                phase_app.pack(fill="both", expand=True)
                # Logo pop: 52 -> 128 halka overshoot ke saath
                try:
                    _lbl = phase_app.winfo_children()[0]
                    def _spop(i=0, sizes=(52, 78, 104, 128, 140, 134, 128)):
                        if i >= len(sizes):
                            return
                        photo = logo_photo(sizes[i])
                        if photo is not None:
                            _lbl.configure(image=photo)
                            _lbl._pop_photo = photo
                        root.after(45, lambda: _spop(i + 1))
                    if _anim_on():
                        _spop()
                except Exception:
                    pass
            bar.place_configure(width=int(width * splash_progress(state["elapsed"]) / 100))
            if phase == "done":
                finish()
                return
            state["after_id"] = root.after(50, tick)

        def bind_skip(widget):
            widget.bind("<Button-1>", finish)
            for child in widget.winfo_children():
                bind_skip(child)
        bind_skip(splash)
        splash.bind("<KeyPress>", finish)
        splash.focus_force()
        state["after_id"] = root.after(50, tick)
        # Hifazati bandobast: tick ruk bhi jaye to main screen khul jayegi
        root.after(SPLASH_TOTAL_MS + 1000, finish)

    if show_splash:
        try:
            run_splash()
        except Exception:
            root.deiconify()
            schedule_update_check()
    else:
        schedule_update_check()
    root.protocol("WM_DELETE_WINDOW", lambda: (save_settings(), root.destroy()))
    root.mainloop()



def main(argv=None):
    parser = argparse.ArgumentParser(prog="AsadSave", description=f"{APP_NAME} by {COMPANY}")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--check", metavar="URL")
    parser.add_argument("--info", metavar="URL")
    parser.add_argument("--download", metavar="URL")
    parser.add_argument("--quality", default="720p HD", choices=list(QUALITIES))
    parser.add_argument("--out", default=str(default_download_dir()))
    parser.add_argument("--pro", action="store_true", help="Pro plan (owner test)")
    parser.add_argument("--no-browser-login", action="store_true",
                        help="Bot check par browser login use na karo")
    parser.add_argument("--no-splash", action="store_true",
                        help="2 second wali start animation na dikhao")
    args = parser.parse_args(argv)

    if args.version:
        print(f"{APP_NAME} {VERSION} (engine yt-dlp {engine_version()})")
        return 0
    if args.check:
        print(validate_url(args.check))
        return 0
    if args.info:
        try:
            info = fetch_info(args.info, use_browser_login=not args.no_browser_login)
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return 0
        except Exception as e:
            print(f"Error: {friendly_error(e)}", file=sys.stderr)
            return 1
    if args.download:
        def hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                if total:
                    print(f"\rDownloading... {done*100/total:.0f}%", end="", flush=True)
            elif d.get("status") == "finished":
                print("\nConvert ho raha hai...")
        try:
            path = download(args.download, args.quality, args.out, hook, is_pro=args.pro, use_browser_login=not args.no_browser_login)
            print(f"Done! File: {path}")
            return 0
        except Exception as e:
            print(f"Error: {friendly_error(e)}", file=sys.stderr)
            return 1
    run_gui(show_splash=False if args.no_splash else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
