import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from asadsave import (build_ydl_opts, detect_platform, validate_url,
                      friendly_error, format_duration, DownloadCancelled,
                      run_downloads, unique_urls, parse_links,
                      parse_version, check_for_update, update_available_message, VERSION, MAX_PARALLEL_DOWNLOADS, platform_label,
                      CONCURRENT_FRAGMENTS, is_bot_check_error, is_cookie_load_error, _extract_with_fallback,
                      available_quality_labels, normalize_saved_quality, resolve_quality,
                      format_size, format_speed, format_eta, DownloadItem, download_update,
                      logo_png_bytes, splash_phase, splash_progress, splash_enabled,
                      SPLASH_TOTAL_MS, SPLASH_COMPANY_MS, PAID_PLANS, LOCK_LABELS,
                      WHATSAPP_NUMBER, upgrade_whatsapp_message, upgrade_whatsapp_url,
                      is_locked_quality, quality_after_select, FREE_FALLBACK_QUALITY,
                      quality_unlocked)

def test_platforms():
    assert detect_platform("https://www.youtube.com/watch?v=abc") == "youtube"
    assert detect_platform("https://youtu.be/abc") == "youtube"
    assert detect_platform("https://www.tiktok.com/@user/video/123") == "tiktok"
    assert detect_platform("https://vm.tiktok.com/abc/") == "tiktok"
    assert detect_platform("https://www.instagram.com/reel/abc/") == "instagram"
    # Doosri websites: generic try (guarantee nahi, sirf koshish)
    assert detect_platform("https://example.com/video") == "website"
    assert detect_platform("https://vimeo.com/123") == "website"
    assert detect_platform("https://cdn.example.org/movie.mp4") == "website"
    assert detect_platform("https://notyoutube.com/watch") == "website"
    assert detect_platform("https://youtube.com.evil.com/watch") == "website"
    assert detect_platform("example.com/video") is None
    assert detect_platform("") is None
    assert platform_label("website") == "Website (generic try)"
    assert platform_label("youtube") == "YouTube"

def test_validate():
    assert validate_url("")[0] is False
    assert validate_url("youtube.com/watch?v=x")[0] is False
    assert validate_url("https://vimeo.com/123") == (True, "website")
    assert validate_url("https://example.com/watch?v=1") == (True, "website")
    assert validate_url("https://youtu.be/abc") == (True, "youtube")
    assert validate_url("https://user:pass@example.com/v")[0] is False
    assert validate_url("https://localhost/video")[0] is False
    assert validate_url("ftp://example.com/video")[0] is False

def test_quality_and_pro_lock():
    opts = build_ydl_opts("720p HD", "/tmp/dl")
    assert "720" in opts["format"] and opts["noplaylist"] is True
    mp3 = build_ydl_opts("MP3 Audio", "/tmp/dl")
    assert mp3["postprocessors"][0]["preferredcodec"] == "mp3"
    try:
        build_ydl_opts("4K Ultra HD", "/tmp/dl", is_pro=False)
        raise AssertionError("Pro lock fail")
    except PermissionError:
        pass
    assert "2160" in build_ydl_opts("4K Ultra HD", "/tmp/dl", is_pro=True)["format"]
    try:
        build_ydl_opts("8K", "/tmp/dl", is_pro=False)
        raise AssertionError("8K lock fail")
    except PermissionError:
        pass
    assert "4320" in build_ydl_opts("8K", "/tmp/dl", is_pro=True)["format"]
    # FINAL prices: 4K Rs299/month, 8K Rs499/month, dono lock
    assert PAID_PLANS["4K Ultra HD"]["price_rs_month"] == 299
    assert PAID_PLANS["8K"]["price_rs_month"] == 499
    assert LOCK_LABELS["4K Ultra HD"] == "🔒 4K Ultra HD — 4K Plan Rs 299/month"
    assert LOCK_LABELS["8K"] == "🔒 8K — 8K Plan Rs 499/month"
    assert resolve_quality(LOCK_LABELS["4K Ultra HD"]) == "4K Ultra HD"
    for q, h in (("240p", "240"), ("480p", "480")):
        assert h in build_ydl_opts(q, "/tmp/dl")["format"]

def test_helpers():
    assert format_duration(65) == "1:05"
    assert format_duration(3661) == "1:01:01"
    assert "private" in friendly_error(Exception("This video is private"))
    assert "Not every website is supported" in friendly_error(Exception("ERROR: Unsupported URL: https://example.com/"))
    assert "DRM" in friendly_error(Exception("This video is DRM protected"))
    assert "stopped this download" in friendly_error(Exception("HTTP Error 403: Forbidden"))
    assert "cancel" in friendly_error(DownloadCancelled())
    assert "age-restricted" not in friendly_error(Exception("Unable to download API page"))

def test_icon():
    # Logo icon exact approved design se banta hai, sab Windows sizes ke saath.
    import tempfile
    from make_icon import build_icon, ICON_SIZES
    with tempfile.TemporaryDirectory() as d:
        ico = build_icon(Path(d) / "asadsave.ico")
        assert ico.exists() and ico.stat().st_size > 1000
        from PIL import Image
        assert sorted(Image.open(ico).info["sizes"]) == sorted(ICON_SIZES)

def test_fast_parallel_queue():
    opts = build_ydl_opts("720p HD", "/tmp/dl")
    assert opts["concurrent_fragment_downloads"] == CONCURRENT_FRAGMENTS == 4
    assert MAX_PARALLEL_DOWNLOADS == 10
    assert unique_urls([" a ", "a", "b", ""]) == ["a", "b"]
    assert parse_links("https://youtu.be/1, https://youtu.be/2\nhttps://youtu.be/3") == ["https://youtu.be/1", "https://youtu.be/2", "https://youtu.be/3"]
    import threading, time
    active = {"now": 0, "peak": 0}; lock = threading.Lock()
    def fake(url, quality, out_dir, hook, cancel_event=None):
        with lock:
            active["now"] += 1; active["peak"] = max(active["peak"], active["now"])
        time.sleep(0.05)
        with lock:
            active["now"] -= 1
        return f"/tmp/{url}.mp4"
    urls = [f"https://youtu.be/{i}" for i in range(50)] + ["https://youtu.be/0"]
    done, errors = run_downloads(urls, "720p HD", "/tmp/dl", downloader=fake)
    assert len(done) == 50 and errors == [], (len(done), errors)
    assert active["peak"] == 10, active  # 50 queue stable, parallel limit ke andar

def test_version_and_update():
    assert VERSION == "1.1.24.0"
    assert parse_version("v1.1.15.0") == (1, 1, 15, 0)
    assert parse_version("v1.2") > parse_version("v1.1.15.0")
    assert check_for_update("1.1.16.0", opener=lambda u: {"tag_name": "v1.1.17.0"}) == (True, "v1.1.17.0")
    assert check_for_update("1.1.16.0", opener=lambda u: {"tag_name": "v1.1.16.0"})[0] is False
    assert check_for_update("1.1.16.0", opener=lambda u: {"tag_name": "v1.1.15.0"})[0] is False
    def boom(u): raise OSError("no internet")
    assert check_for_update("1.1.16.0", opener=boom) == (False, None)
    # APK-only release par Windows update ka ghalat message nahi aana chahiye
    assert check_for_update("1.1.17.0", opener=lambda u: {
        "tag_name": "v1.1.19.0",
        "assets": [{"name": "AsadSave-Android-v0.2.2.apk"}]}) == (False, "v1.1.19.0")
    assert check_for_update("1.1.17.0", opener=lambda u: {
        "tag_name": "v1.1.19.0",
        "assets": [{"name": "AsadSave.exe"}]}) == (True, "v1.1.19.0")
    msg = update_available_message("1.1.17.0", "v1.1.19.0")
    assert "A new version of AsadSave by Asad Tech is available: v1.1.19.0" in msg
    assert "your current version keeps working" in msg
    src = (Path(__file__).resolve().parents[1] / "asadsave.py").read_text(encoding="utf-8")
    assert 'text="Update now"' in src
    assert 'text="Keep this version"' in src



def test_bot_check_fallback():
    assert is_bot_check_error(Exception("Sign in to confirm you're not a bot"))
    assert not is_bot_check_error(Exception("This video is private"))
    # Chrome/Edge ka asal error: lafz "cookie" nahi hota, phir bhi pehchano
    assert is_cookie_load_error(Exception("Failed to decrypt with DPAPI"))
    assert is_cookie_load_error(Exception("Could not copy Chrome cookie database"))
    msg = friendly_error(Exception("Sign in to confirm you're not a bot"))
    assert "Firefox" in msg and "Chrome se YouTube Login" in msg
    opts = build_ydl_opts("720p HD", "/tmp/dl", cookies_browser="firefox")
    assert opts["cookiesfrombrowser"] == ("firefox",)
    import asadsave as A
    assert A.BROWSER_LOGIN_ORDER[0] == "firefox"
    calls = []
    class FakeYDL:
        def __init__(self, opts): self.opts = opts
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def extract_info(self, url, download=False):
            client = (self.opts.get("extractor_args") or {}).get("youtube", {}).get("player_client", [None])[0]
            calls.append((client, self.opts.get("cookiesfrombrowser")))
            if self.opts.get("cookiesfrombrowser") == ("firefox",):
                return {"id": "x", "title": "ok"}
            raise Exception("Sign in to confirm you're not a bot")
    class FakeMod: YoutubeDL = FakeYDL
    orig = A._yt_dlp
    A._yt_dlp = lambda: FakeMod
    try:
        r = _extract_with_fallback("https://youtu.be/x", {"quiet": True}, True)
        assert r["title"] == "ok"
        # tartib: default -> mweb -> tv -> firefox login
        assert calls == [(None, None), ("mweb", None), ("tv", None),
                         (None, ("firefox",))], calls
        calls.clear()
        try:
            _extract_with_fallback("https://youtu.be/x", {"quiet": True}, False)
            raise AssertionError("login off par bot error aana chahiye tha")
        except Exception as e:
            assert is_bot_check_error(e) and len(calls) == 3, calls
        # DPAPI fail par rukna nahi, agla browser try ho
        class DpapiYDL(FakeYDL):
            def extract_info(self, url, download=False):
                b = self.opts.get("cookiesfrombrowser")
                calls.append(b)
                if b == ("brave",):
                    return {"id": "x", "title": "ok2"}
                if b:
                    raise Exception("Failed to decrypt with DPAPI")
                raise Exception("Sign in to confirm you're not a bot")
        class FakeMod2: YoutubeDL = DpapiYDL
        A._yt_dlp = lambda: FakeMod2
        calls.clear()
        r = _extract_with_fallback("https://youtu.be/x", {"quiet": True}, True)
        assert r["title"] == "ok2" and calls[-1] == ("brave",), calls
    finally:
        A._yt_dlp = orig


def test_144p_auto_leave_and_table():
    from datetime import date
    # 144p 31 Dec 2026 tak hai, 1 Jan 2027 se khud gayab
    labels_2026 = available_quality_labels(date(2026, 12, 31))
    assert labels_2026[0] == "144p"
    assert "240p" in labels_2026 and "480p" in labels_2026
    assert any(x.startswith("🔒 4K") for x in labels_2026)
    assert any(x.startswith("🔒 8K") for x in labels_2026)
    labels_2027 = available_quality_labels(date(2027, 1, 1))
    assert "144p" not in labels_2027 and labels_2027[0] == "240p"
    # saved 144p expire honay par khud 360p, error nahi
    assert normalize_saved_quality("144p", date(2026, 12, 31)) == "144p"
    assert normalize_saved_quality("144p", date(2027, 1, 1)) == "360p"
    assert resolve_quality("144p", date(2027, 6, 1)) == "360p"
    assert "360" in build_ydl_opts("144p", "/tmp/dl", today=date(2027, 1, 1))["format"]
    assert "144" in build_ydl_opts("144p", "/tmp/dl", today=date(2026, 12, 31))["format"]
    # purani/ghalat saved settings bhi error nahi deti
    # saved locked quality use nahi hogi, software Free 1080p par khulega
    assert normalize_saved_quality("4K Ultra HD") == FREE_FALLBACK_QUALITY == "1080p Full HD"
    assert normalize_saved_quality(LOCK_LABELS["8K"]) == "1080p Full HD"
    assert normalize_saved_quality("kuch-bhi") == "720p HD"
    assert resolve_quality("🔒 8K — Paid Plan Coming Soon") == "8K"
    # table helpers
    assert format_size(0) == "—" and format_size(1536) == "2 KB"
    assert format_size(104_291_000).endswith("MB")
    assert format_speed(2 * 1024 * 1024) == "2.0 MB/s"
    assert format_eta(65) == "ETA 1:05" and format_eta(None) == ""
    item = DownloadItem(1, "https://youtu.be/x", "720p HD")
    assert item.status_text() == "Queued"
    item.status = "Downloading"; item.pct = 62; item.speed = 3 * 1024 * 1024; item.eta = 40
    assert "62%" in item.status_text() and "MB/s" in item.status_text() and "ETA" in item.status_text()
    item.status = "Paused"
    assert item.status_text() == "Paused 62%"
    item.status = "Failed"; item.error = "bot check"
    assert item.status_text().startswith("Failed:")
    item.status = "Completed"
    assert item.status_text() == "Completed 100%"

def test_auto_update_download():
    import tempfile
    fake_exe = b"MZ" + b"x" * 1_100_000
    with tempfile.TemporaryDirectory() as d:
        path = download_update(d, "v9.9.9.0", opener=lambda u: fake_exe)
        assert Path(path).name == "AsadSave-v9.9.9.0.exe"
        assert Path(path).stat().st_size == len(fake_exe)
        try:
            download_update(d, "v9.9.10.0", opener=lambda u: b"not an exe")
            raise AssertionError("ghalat update file reject honi chahiye thi")
        except RuntimeError:
            pass
        assert not list(Path(d).glob("*.part"))

def test_logo_and_splash():
    # Embedded logo: asal PNG, 256x256, corners transparent, beech opaque
    data = logo_png_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    from io import BytesIO
    from PIL import Image
    img = Image.open(BytesIO(data)).convert("RGBA")
    assert img.size == (256, 256)
    assert img.getpixel((0, 0))[3] == 0          # corner transparent
    assert img.getpixel((128, 30))[3] == 255     # navy hissa opaque
    # .ico bhi isi naye logo se banta hai (test_icon sizes check karta hai)
    # Splash: kul 2 second, pehle ASAD TECH phir AsadSave, phir done
    assert SPLASH_TOTAL_MS == 2000 and 0 < SPLASH_COMPANY_MS < SPLASH_TOTAL_MS
    assert splash_phase(0) == "company"
    assert splash_phase(SPLASH_COMPANY_MS - 1) == "company"
    assert splash_phase(SPLASH_COMPANY_MS) == "app"
    assert splash_phase(SPLASH_TOTAL_MS - 1) == "app"
    assert splash_phase(SPLASH_TOTAL_MS) == "done"
    assert splash_phase(99999) == "done" and splash_phase("ghalat") == "company"
    assert splash_progress(0) == 0 and splash_progress(1000) == 50
    assert splash_progress(2000) == 100 and splash_progress(99999) == 100
    assert splash_progress(-5) == 0
    # Setting: default ON, band ki ho to OFF, ghalat settings par bhi ON
    assert splash_enabled({}) is True
    assert splash_enabled({"show_splash": True}) is True
    assert splash_enabled({"show_splash": False}) is False
    assert splash_enabled(None) is True



def test_upgrade_whatsapp():
    # Upgrade tap par WhatsApp number aaye, rabta karke 4K active karwayen
    assert WHATSAPP_NUMBER == "03039929254"
    msg = upgrade_whatsapp_message("4K Ultra HD", "AS-7K2P-9QX4")
    assert "4K Plan" in msg and "Rs 299/month" in msg and "AS-7K2P-9QX4" in msg
    msg8 = upgrade_whatsapp_message("8K", "AS-7K2P-9QX4")
    assert "8K Plan" in msg8 and "Rs 499/month" in msg8
    url = upgrade_whatsapp_url("4K Ultra HD", "AS-7K2P-9QX4")
    assert url.startswith("https://wa.me/923039929254?text="), url
    assert "AS-7K2P-9QX4" in url and "4K" in url
    # lock error mein bhi number saaf aaye
    try:
        build_ydl_opts("4K Ultra HD", "/tmp/dl", is_pro=False)
        raise AssertionError("lock fail")
    except PermissionError as e:
        assert "03039929254" in str(e)

def test_locked_select_never_used():
    # 🔒 4K/8K select ho to use NAHI hogi: selection pichli Free quality par
    # wapas, aur locked quality caller ko milti hai taake Upgrade popup aaye.
    use, locked = quality_after_select(LOCK_LABELS["4K Ultra HD"], "720p HD")
    assert use == "720p HD" and locked == "4K Ultra HD"
    use, locked = quality_after_select(LOCK_LABELS["8K"], "1080p Full HD")
    assert use == "1080p Full HD" and locked == "8K"
    # naam se bhi locked pehchano, purana Coming Soon label bhi
    assert quality_after_select("4K Ultra HD", "360p") == ("360p", "4K Ultra HD")
    assert quality_after_select("🔒 8K — Paid Plan Coming Soon", "360p") == ("360p", "8K")
    # pichli quality bhi locked ho (purani setting) to Free 1080p fallback
    assert quality_after_select(LOCK_LABELS["4K Ultra HD"], LOCK_LABELS["8K"]) == \
        ("1080p Full HD", "4K Ultra HD")
    # Free select ho to wahi use hogi, popup nahi (locked None)
    assert quality_after_select("1080p Full HD", "720p HD") == ("1080p Full HD", None)
    assert quality_after_select("MP3 Audio", "720p HD") == ("MP3 Audio", None)
    assert is_locked_quality(LOCK_LABELS["4K Ultra HD"]) is True
    assert is_locked_quality("1080p Full HD") is False
    # locked quality se download opts bhi nahi bante (doosri hifazat)
    for label in (LOCK_LABELS["4K Ultra HD"], LOCK_LABELS["8K"]):
        try:
            build_ydl_opts(label, "/tmp/dl", is_pro=False)
            raise AssertionError("locked download nahi hona chahiye tha")
        except PermissionError as e:
            assert "03039929254" in str(e)


def test_plan_unlock_wiring():
    # 4K plan: 4K khuli, 8K band. 8K plan: dono khuli.
    assert quality_unlocked("4K Ultra HD", unlock_4k=True) is True
    assert quality_unlocked("8K", unlock_4k=True) is False
    assert quality_unlocked("8K", unlock_8k=True) is True
    assert quality_unlocked("4K Ultra HD", unlock_8k=True) is True
    # Dropdown labels: active quality baghair tala, baaki tala+price
    labels = available_quality_labels(unlock_4k=True)
    assert "4K Ultra HD" in labels and LOCK_LABELS["8K"] in labels
    labels8 = available_quality_labels(unlock_4k=True, unlock_8k=True)
    assert "8K" in labels8 and not any(l.startswith("🔒") for l in labels8)
    # Select: unlocked quality use hogi, popup nahi
    assert quality_after_select("4K Ultra HD", "720p HD", unlock_4k=True) == \
        ("4K Ultra HD", None)
    assert quality_after_select(LOCK_LABELS["8K"], "720p HD", unlock_4k=True) == \
        ("720p HD", "8K")
    # Saved quality: plan active ho to wahi, warna Free fallback
    assert normalize_saved_quality("4K Ultra HD", unlock_4k=True) == "4K Ultra HD"
    assert normalize_saved_quality("8K", unlock_4k=True) == FREE_FALLBACK_QUALITY
    assert is_locked_quality("8K", unlock_4k=True) is True
    assert is_locked_quality("4K Ultra HD", unlock_4k=True) is False
    # Download opts: 4K plan se 4K bane, 8K na bane
    assert "2160" in build_ydl_opts("4K Ultra HD", "/tmp/dl", unlock_4k=True)["format"]
    try:
        build_ydl_opts("8K", "/tmp/dl", unlock_4k=True)
        raise AssertionError("4K plan se 8K nahi banna chahiye tha")
    except PermissionError:
        pass
    assert "4320" in build_ydl_opts("8K", "/tmp/dl", unlock_8k=True)["format"]

def test_lcd_safe_format():
    # LCD/TV par awaz ke liye H.264 (avc1/h264) + AAC (mp4a/aac) MP4 pehle,
    # phir H.264 + koi bhi audio (audio baad mein AAC convert hota hai),
    # VP9/Opus wala generic best sirf aakhri fallback aur wo bhi final
    # ensure_lcd_safe_mp4() conversion se guzar kar hi user ko milta hai.
    for q, h in (("720p HD", "720"), ("1080p Full HD", "1080")):
        fmt = build_ydl_opts(q, "/tmp/dl")["format"]
        tiers = fmt.split("/")
        assert tiers[0] == (f"bv[vcodec~='^(avc1|h264)'][height<={h}]"
                            "+ba[acodec~='^(mp4a|aac)']"), tiers[0]
        assert tiers[1].startswith("b[ext=mp4][vcodec~='^(avc1|h264)']")
        assert "acodec~='^(mp4a|aac)'" in tiers[1]
        assert tiers[2] == f"bv[vcodec~='^(avc1|h264)'][height<={h}]+ba"
        assert tiers[3] == f"b[ext=mp4][vcodec~='^(avc1|h264)'][height<={h}]"
        assert tiers[4] == f"bv*[height<={h}]+ba"
        assert build_ydl_opts(q, "/tmp/dl")["merge_output_format"] == "mp4"
    fmt4k = build_ydl_opts("4K Ultra HD", "/tmp/dl", unlock_4k=True)["format"]
    assert fmt4k.split("/")[0].startswith("bv[vcodec~='^(avc1|h264)'][height<=2160]")

def test_lcd_safe_conversion():
    # Asal file bana kar verify: VP9+Opus WebM aur H.264+Opus MP4 dono
    # final H.264+AAC MP4 banein, silent asal file baaki na rahe.
    import shutil, subprocess, tempfile
    from asadsave import ensure_lcd_safe_mp4, probe_codecs
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("SKIP lcd conversion (ffmpeg nahi)")
        return
    with tempfile.TemporaryDirectory() as td:
        webm = Path(td) / "clip [x].webm"
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "testsrc=duration=1:size=320x240:rate=10",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                        "-c:v", "libvpx-vp9", "-b:v", "200k", "-c:a", "libopus",
                        str(webm)], check=True)
        assert probe_codecs(webm, ffmpeg) == ("vp9", "opus")
        out = ensure_lcd_safe_mp4(webm, ffmpeg)
        assert out.endswith(".mp4") and Path(out).exists()
        assert probe_codecs(out, ffmpeg) == ("h264", "aac"), probe_codecs(out, ffmpeg)
        assert not webm.exists()
        # Pehle se safe file dobara convert nahi hoti, waisi hi milti hai
        assert ensure_lcd_safe_mp4(out, ffmpeg) == out
        # Gon ka rule: convert/check fail ho to silent file deliver nahi
        # hogi — file delete ho jayegi aur saaf error aayega.
        bad = Path(td) / "bad.webm"
        bad.write_bytes(b"ye asal video nahi hai")
        try:
            ensure_lcd_safe_mp4(bad, ffmpeg)
            raise AssertionError("corrupt file par error aana chahiye tha")
        except RuntimeError as e:
            assert "LCD awaz ke saath download nahi ho saki" in str(e)
        assert not bad.exists()
        assert not (Path(td) / "bad.lcd-safe-tmp.mp4").exists()

def test_no_watermark_on_video():
    src = Path(__file__).resolve().parent.parent.joinpath("asadsave.py").read_text(encoding="utf-8")
    assert "add_watermark_name(ensure_lcd_safe_mp4" not in src
    assert "Download ho gayi" in src

def test_no_black_console_window():
    # Kaali ffmpeg window bug: console tools hide hon, Chrome GUI na ho.
    from asadsave import _is_console_tool, _hidden_kwargs, CREATE_NO_WINDOW
    assert CREATE_NO_WINDOW == 0x08000000
    assert _is_console_tool(([r"C:\Users\x\AppData\Local\Temp\_MEI1\ffmpeg.exe","-y"],))
    assert _is_console_tool((["deno.exe","run"],))
    assert _is_console_tool((["powershell","-Command","x"],))
    assert not _is_console_tool(([r"C:\Program Files\Google\Chrome\Application\chrome.exe"],))
    assert not _is_console_tool((["msedge.exe"],))
    import os
    if os.name != "nt":
        assert _hidden_kwargs() == {}

if __name__ == "__main__":
    test_platforms(); test_validate(); test_quality_and_pro_lock(); test_helpers()
    test_icon(); test_fast_parallel_queue(); test_version_and_update(); test_bot_check_fallback(); test_144p_auto_leave_and_table(); test_auto_update_download(); test_logo_and_splash(); test_upgrade_whatsapp(); test_locked_select_never_used(); test_plan_unlock_wiring(); test_lcd_safe_format(); test_lcd_safe_conversion(); test_no_watermark_on_video(); test_no_black_console_window()
    print("ALL TESTS PASS (17/17)")

