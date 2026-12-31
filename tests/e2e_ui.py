"""Manual UI smoke test against a fresh local instance (fake core + gateway already running).

Start the core with tests/e2e_core_fake.py.
Usage: python tests/e2e_ui.py <data-dir> <screenshot-dir>   (uses the installed Chrome)
"""
import base64
import secrets
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).parents[1] / "apps" / "worker"))

from fake_google import CLIENT_ID, CLIENT_SECRET  # noqa: E402

data, shots = Path(sys.argv[1]), Path(sys.argv[2])
password = secrets.token_urlsafe(16)  # throwaway test password, never stored


RECORD = """async () => {
  const canvas = Object.assign(document.createElement('canvas'), {width: 320, height: 240});
  const ctx = canvas.getContext('2d');
  const recorder = new MediaRecorder(canvas.captureStream(25), {mimeType: 'video/mp4'});
  const parts = [];
  recorder.ondataavailable = e => parts.push(e.data);
  const stopped = new Promise(done => recorder.onstop = done);
  recorder.start();
  for (let i = 0; i < 90; i++) {
    ctx.fillStyle = `hsl(${i * 4}, 70%, 50%)`;
    ctx.fillRect(0, 0, 320, 240);
    ctx.fillStyle = '#fff';
    ctx.fillRect(i * 3, 100, 40, 40);
    await new Promise(r => setTimeout(r, 40));
  }
  recorder.stop();
  await stopped;
  const bytes = new Uint8Array(await new Blob(parts).arrayBuffer());
  let text = '';
  for (const b of bytes) text += String.fromCharCode(b);
  return btoa(text);
}"""


def wait(page, condition) -> None:  # wait_for_function would need 'unsafe-eval', the CSP forbids it
    for _ in range(300):
        if condition():
            return
        page.wait_for_timeout(100)
    raise TimeoutError


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(ignore_https_errors=True, color_scheme="light",
                            viewport={"width": 1200, "height": 850})
    problems: list[str] = []
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on("console", lambda m: m.type == "error" and problems.append(m.text))
    clip = data / "import" / "Testexport" / "Videos" / "clip.mp4"
    if not clip.exists():  # record a short synthetic clip with the browser itself
        clip.parent.mkdir(parents=True, exist_ok=True)
        recorder = browser.new_page()
        clip.write_bytes(base64.b64decode(recorder.evaluate(RECORD)))
        recorder.close()
    track = clip.with_suffix(".vtt")
    if not track.exists():
        track.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:03.900\nTestvideo\n", encoding="utf-8")
    ranges: list[int] = []
    page.on("response", lambda r: "clip.mp4" in r.url and ranges.append(r.status))
    page.goto("https://localhost:8443/")
    page.get_by_label("Einrichtungscode").fill((data / "secrets" / "setup-code.txt").read_text())
    page.get_by_label("Benutzername").fill("admin")
    page.get_by_label("Passwort").fill(password)
    page.get_by_role("button", name="Einrichten").click()
    key = page.locator("code.key").inner_text()
    page.get_by_label("letzten 8 Zeichen").fill(key[-9:])
    page.get_by_role("button", name="Schlüssel ist gesichert").click()
    page.get_by_role("button", name="Quelle hinzufügen").click()
    page.get_by_label("Name", exact=True).wait_for()
    page.screenshot(path=shots / "quellen.png", full_page=True)
    page.get_by_label("Name", exact=True).fill("Testkonto")
    page.get_by_role("button", name="Hinzufügen", exact=True).click()
    expect(page.get_by_text("vollständig", exact=True).first).to_be_visible(timeout=30000)
    page.get_by_role("button", name="Jetzt prüfen").click()
    expect(page.locator(".badge.COMPLETE")).to_have_count(2, timeout=30000)
    page.get_by_text("Archiv-Volume").wait_for()
    page.screenshot(path=shots / "dashboard.png", full_page=True)
    page.get_by_role("button", name="Anzeige pausieren").click()
    page.get_by_role("button", name="Einmal aktualisieren").click()
    page.get_by_role("button", name="Anzeige fortsetzen").click()
    page.get_by_role("button", name="Menü einklappen").click()
    page.get_by_role("button", name="Mitteilungen").click()
    page.get_by_role("heading", name="Mitteilungen").wait_for()
    page.screenshot(path=shots / "meldungen.png", full_page=True)
    page.get_by_role("button", name="Menü erweitern").click()
    page.get_by_role("button", name="Übersicht").click()
    page.get_by_role("button", name="Daten ansehen").click()
    page.get_by_role("button", name="Fotos", exact=True).wait_for()
    page.screenshot(path=shots / "archiv.png", full_page=True)
    page.get_by_role("button", name="Wiederherstellen").click()
    modal = page.get_by_role("dialog")
    modal.get_by_role("button", name="Weiter").click()
    modal.get_by_role("button", name="Fotos", exact=True).click()
    modal.get_by_role("button", name="abend.heic").click()
    page.screenshot(path=shots / "restore.png")
    modal.get_by_role("button", name="Weiter").click()
    with page.expect_download() as restored:
        modal.get_by_role("link", name="Datei herunterladen").click()
    source = data / "import/Testexport/Fotos/abend.heic"
    assert Path(restored.value.path()).read_bytes() == source.read_bytes()
    page.keyboard.press("Escape")
    expect(page.get_by_role("button", name="Wiederherstellen")).to_be_focused()
    page.get_by_role("button", name="Galerie").click()
    expect(page.locator(".tile img")).to_have_count(3)
    expect(page.locator(".tile")).to_have_count(4)
    loaded = "els => els.every(i => i.naturalWidth > 0)"
    wait(page, lambda: page.locator(".tile img").evaluate_all(loaded))
    page.screenshot(path=shots / "gallery.png", full_page=True)
    page.get_by_title("Fotos/abend.heic").focus()
    page.keyboard.press("Enter")
    shown = "els => els.length === 1 && els[0].naturalWidth > 0"
    wait(page, lambda: page.locator(".viewer img").evaluate_all(shown))
    page.screenshot(path=shots / "viewer.png")
    with page.expect_download() as download:
        page.get_by_role("link", name="Herunterladen (unverschlüsselt)").click()
    original = (data / "import" / "Testexport" / "Fotos" / "abend.heic").read_bytes()
    assert Path(download.value.path()).read_bytes() == original
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.get_by_title("Fotos/abend.heic")).to_be_focused()
    page.get_by_title("Videos/clip.mp4").click()
    video = page.locator(".viewer video")
    wait(page, lambda: video.evaluate("v => v.currentTime > 0.3"))  # it really plays
    video.evaluate("v => { v.pause(); v.currentTime = 2.0; }")
    wait(page, lambda: video.evaluate("v => !v.seeking && v.currentTime > 1.9"))
    wait(page, lambda: video.evaluate("v => v.textTracks[0]?.activeCues?.length === 1"))
    page.screenshot(path=shots / "video.png")
    assert 206 in ranges, ranges  # served with HTTP Range
    # Google Drive: connect screen against the simulated Google (tests/e2e_core_fake.py)
    page.get_by_role("button", name="Schließen").click()
    page.get_by_role("button", name="Mobile Backup").click()
    page.get_by_role("button", name="Quelle hinzufügen").click()
    apple = page.locator("section.card").filter(has_text="iCloud Fotos verbinden")
    apple.get_by_label("Erweiterter Datenschutz").check()
    expect(apple.get_by_text("innerhalb von zwei Minuten")).to_be_visible()
    page.screenshot(path=shots / "icloud.png", full_page=True)
    google = page.locator("section.card").filter(has_text="Google Drive verbinden")
    google.get_by_label("Name der Sicherung").fill("Mein Drive")
    page.get_by_label("Client-ID").fill(CLIENT_ID)
    page.get_by_label("Client-Secret").fill(CLIENT_SECRET)
    page.get_by_role("button", name="Weiter", exact=True).click()
    link = page.get_by_role("link", name="Bei Google anmelden").get_attribute("href")
    state = parse_qs(urlsplit(link).query)["state"][0]
    page.get_by_label("Kopierte Adresse").fill(f"http://127.0.0.1:53682/?code=fake&state={state}")
    page.get_by_role("button", name="Verbindung abschließen").click()
    card = page.locator("section.card").filter(has_text="Quelle: Google Drive")
    expect(card.get_by_text("vollständig", exact=True)).to_be_visible(timeout=30000)
    expect(page.get_by_label("Name der Sicherung")).to_have_count(0)
    page.screenshot(path=shots / "drive.png", full_page=True)
    page.get_by_role("button", name="Dunkles Design").click()
    page.screenshot(path=shots / "dark.png", full_page=True)
    page.get_by_role("button", name="Helles Design").click()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=shots / "mobil.png", full_page=True)
    page.set_viewport_size({"width": 320, "height": 720})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.keyboard.press("Control+Home")
    page.locator(".skip").focus()
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_be_focused()
    page.set_viewport_size({"width": 1200, "height": 850})
    card.get_by_role("button", name="Daten ansehen").click()
    expect(page.get_by_role("button", name="Bericht.docx")).to_be_visible()
    browser.close()
    # Expected exactly once: the session check before anyone is logged in.
    expected = "Failed to load resource: the server responded with a status of 401 (Unauthorized)"
    if expected in problems:
        problems.remove(expected)
    assert not problems, problems
    print("UI-Test bestanden")
