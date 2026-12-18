"""DARK-TISP installer. Double-click this file, or run: python install.py

Installs into this folder only. Safe to run again: settings and data are kept.
Use "python install.py --no-start" to install without starting the tool.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
SETTINGS = ROOT / ".env"
NEEDED = ("dark_tisp/cli.py", "requirements.txt", ".env.example", "dark-tisp.py")


class Stop(Exception):
    """A problem the user can solve; the text says how."""


def step(text):
    print("\n" + text, flush=True)


def run(*command):
    return subprocess.call([str(c) for c in command], cwd=str(ROOT)) == 0


def create_settings():
    """Create .env from the template, with new secret keys. An existing .env is kept."""
    source = SETTINGS if SETTINGS.exists() else ROOT / ".env.example"
    lines = source.read_text(encoding="utf-8").splitlines()
    if not any("=CHANGE_ME" in line for line in lines):
        print("The settings file already exists and was kept.")
        return
    output = subprocess.run([str(PYTHON), "-m", "dark_tisp.cli", "keygen"], cwd=str(ROOT),
                            stdout=subprocess.PIPE, universal_newlines=True).stdout
    keys = dict(line.split("=", 1) for line in output.splitlines() if line.startswith("DARKTISP_") and "=" in line)
    if len(keys) != 2:
        raise Stop("The secret keys could not be created.")
    for number, line in enumerate(lines):
        name, _, value = line.partition("=")
        if value.startswith("CHANGE_ME") and name in keys:
            lines[number] = name + "=" + keys[name]
    SETTINGS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Done. Keep the file .env private, and keep a copy of it.")


def install():
    print("DARK-TISP installation\nFolder: %s" % ROOT)
    for name in NEEDED:
        if not (ROOT / name).exists():
            raise Stop("The file %s is missing. Extract the whole zip file first (right-click it and choose\n"
                       "Extract All). Then run install.py from the extracted folder." % name)
    if (ROOT / "darktisp.db").exists() and not SETTINGS.exists():
        raise Stop("This folder has data (darktisp.db) but no settings file (.env). Put the old .env file back,\n"
                   "because the data cannot be read without its keys.")

    step("Step 1 of 5: checking Python")
    print("Python %d.%d.%d" % sys.version_info[:3])
    if sys.version_info < (3, 10):
        raise Stop("Python 3.10 or later is needed. Install it from https://www.python.org/downloads/")

    step("Step 2 of 5: creating the Python environment")
    if not (PYTHON.exists() and run(PYTHON, "-c", "import pip")):
        if not run(sys.executable, "-m", "venv", "--clear", ROOT / ".venv"):
            raise Stop("The Python environment could not be created. See the message above.")
    print("Done.")

    step("Step 3 of 5: installing the packages (this can take a few minutes)")
    if not run(PYTHON, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", "requirements.txt"):
        raise Stop("The packages could not be installed. Check the internet connection and run install.py again.")
    print("Done.")

    step("Step 4 of 5: creating the settings file with new secret keys")
    create_settings()

    step("Step 5 of 5: adding the default accounts and example data")
    if not run(PYTHON, "-m", "dark_tisp.cli", "seed"):
        raise Stop("The accounts could not be created. See the message above.")
    print("\nDARK-TISP is installed.")


def start():
    step("Starting DARK-TISP")
    if not run(sys.executable, "dark-tisp.py", "start"):
        raise Stop("DARK-TISP is installed but did not start. See the messages above.")
    run(sys.executable, "dark-tisp.py", "open")
    print("\nThe sign-in page opens in your browser. Sign in as admin.\n"
          "The password and the MFA steps are in Installation-Guide.pdf.")


if __name__ == "__main__":
    code = 0
    try:
        install()
        if "--no-start" not in sys.argv:
            start()
    except Stop as problem:
        print("\nInstallation stopped.\n%s" % problem)
        code = 1
    try:
        input("\nPress Enter to close this window. ")
    except EOFError:
        pass
    sys.exit(code)
