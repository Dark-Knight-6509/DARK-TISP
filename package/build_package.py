"""Build DARK-TISP.zip: the tool, requirements, README, installer, installation guide and report.

    .venv\\Scripts\\python.exe package\\build_package.py [output.zip] [--folder-only]

--folder-only leaves the report out, so the zip holds only the DARK-TISP folder.

Screenshots come from report/evidence (made by report/simulate.py).
Run report/build_report.py first if the report has changed.
"""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FOLDER_ONLY = "--folder-only" in sys.argv
paths = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = Path(paths[0]) if paths else HERE / "DARK-TISP.zip"
# File types that email services refuse, even inside a zip (support.google.com/mail/answer/6590).
REFUSED = {".bat", ".cmd", ".com", ".dll", ".exe", ".hta", ".jar", ".js", ".lnk", ".mjs", ".msi", ".ps1", ".scr", ".vbs", ".wsf"}
DECK = ROOT / "report" / "DARK-TISP-Report.pptx"
REPORT = DECK.with_suffix(".pdf")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

(HERE / "img").mkdir(exist_ok=True)
for src, dst, box in (("01-login", "login", (450, 200, 1650, 1080)), ("14-mfa-setup", "mfa", (765, 37, 1335, 1253)),
                      ("07-overview", "dashboard", (0, 0, 2085, 1290))):
    Image.open(ROOT / "report" / "evidence" / f"{src}.png").convert("RGB").crop(box).save(HERE / "img" / f"{dst}.png", optimize=True)

pdf = HERE / "Installation-Guide.pdf"
pdf.unlink(missing_ok=True)
with tempfile.TemporaryDirectory(dir=ROOT / "run", ignore_cleanup_errors=True) as profile:
    subprocess.run([EDGE, "--headless=new", f"--user-data-dir={profile}", "--no-first-run", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", (HERE / "guide.html").as_uri()], check=True, timeout=120,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# The report goes in as a PDF, exported by PowerPoint (32 = PDF).
REPORT.unlink(missing_ok=True)
subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                "$a = New-Object -ComObject PowerPoint.Application;"
                f"$p = $a.Presentations.Open('{DECK}', -1, 0, 0); $p.SaveAs('{REPORT}', 32); $p.Close()"], check=True, timeout=300)

files = {HERE / n: n for n in ("install.py", "dark-tisp.py", "Installation-Guide.pdf", "README.md")}
files |= {ROOT / n: n for n in ("requirements.txt", ".env.example")}
files |= {f: f.relative_to(ROOT).as_posix() for f in (ROOT / "dark_tisp").rglob("*") if f.is_file() and "__pycache__" not in f.parts}
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for f, name in sorted(files.items(), key=lambda x: x[1]):
        z.write(f, "DARK-TISP/" + name)
    if not FOLDER_ONLY:
        z.write(REPORT, REPORT.name)  # next to the folder, not in it

# Never ship this computer's keys, database or paths.
with zipfile.ZipFile(OUT) as z:
    names, blob = z.namelist(), b"".join(z.read(n) for n in z.namelist())
with zipfile.ZipFile(DECK) as z:  # the report PDF is compressed, so check the slides it was made from
    blob += b"".join(z.read(n) for n in z.namelist())
keys = [ln.split("=", 1)[1].strip().encode() for ln in (ROOT / ".env").read_text(encoding="utf-8").splitlines()
        if ln.startswith(("DARKTISP_JWT_SECRET=", "DARKTISP_DATA_ENCRYPTION_KEY="))]
bad = [w for w, hit in (("a file type that email services refuse", any(Path(n).suffix.lower() in REFUSED for n in names)), ("private key", any(k in blob for k in keys)), (".env or database", any(n.endswith(("/.env", ".db")) for n in names)),
                        ("personal path", b"\\Users\\" in blob or b"D:\\CLAUDE" in blob)) if hit]
if bad:
    OUT.unlink()
    raise SystemExit(f"Package refused, it contains: {', '.join(bad)}")
print(f"{OUT}: {len(names)} files, {OUT.stat().st_size // 1024} KB, {len(keys)} private keys checked and absent")
