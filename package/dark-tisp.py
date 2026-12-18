"""Start, stop and manage DARK-TISP on this computer.

    python dark-tisp.py start [port]   start the tool in the background
    python dark-tisp.py open           open it in the browser
    python dark-tisp.py status         show if it is running, and who has MFA
    python dark-tisp.py logs           show recent messages
    python dark-tisp.py stop           stop the tool
    python dark-tisp.py reset-mfa admin

Double-click this file to start the tool and open it. Run install.py first.
"""
import ctypes
import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
LOG = ROOT / "run" / "server.log"
STATE = ROOT / "run" / "server.json"
PORTS = (8080, 8090, 8091, 8092, 8093)  # the first free one is used, unless a port is given


def program_of(pid):
    """Path of the program that a process runs, or None."""
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)  # 0x1000: may read the name only
    if not handle:
        return None
    handle = ctypes.c_void_p(handle)
    size = ctypes.c_ulong(32768)
    name = ctypes.create_unicode_buffer(size.value)
    found = kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
    kernel.CloseHandle(handle)
    return name.value if found else None


def running():
    """The saved server, only if that process is still ours (Windows reuses process numbers)."""
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
        program = program_of(state["pid"])
        return state if program and os.path.samefile(program, PYTHON) else None
    except (OSError, ValueError, KeyError):
        return None


def healthy(port):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.request("GET", "/healthz")
        return json.loads(connection.getresponse().read()).get("service") == "dark-tisp"
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def port_free(port):
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            return False
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def start(port=None):
    server = running()
    if server:
        print("Already running: http://localhost:%d/ui" % server["port"])
        return 0
    free = [p for p in ([port] if port else PORTS) if port_free(p)]
    if not free:
        print("Port %s is in use by another program. Choose another: python dark-tisp.py start 8200"
              % (port or ", ".join(map(str, PORTS))))
        return 1
    port = free[0]
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [str(PYTHON), "-m", "dark_tisp.cli", "run", "--host", "127.0.0.1", "--port", str(port)],
            cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
    STATE.write_text(json.dumps({"pid": process.pid, "port": port}), encoding="utf-8")
    for _ in range(40):
        if healthy(port):
            print("DARK-TISP is running: http://localhost:%d/ui" % port)
            return 0
        if process.poll() is not None:
            break
        time.sleep(0.75)
    print("DARK-TISP did not start. Last messages:")
    logs(15)
    return 1


def stop():
    server = running()
    if not server:
        print("DARK-TISP is not running.")
        return 0
    os.kill(server["pid"], signal.SIGTERM)
    STATE.unlink()
    print("DARK-TISP stopped.")
    return 0


def open_page():
    server = running()
    if not server:
        print("Not running. Start it first: python dark-tisp.py start")
        return 1
    webbrowser.open("http://localhost:%d/ui" % server["port"])
    return 0


def logs(count=40):
    if not LOG.exists():
        print("No messages yet.")
        return 0
    for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-count:]:
        print(line)
    return 0


def tool(arguments):
    """Commands of the tool itself: seed, keygen, status, reset-mfa, version."""
    return subprocess.call([str(PYTHON), "-m", "dark_tisp.cli"] + arguments, cwd=str(ROOT))


def main(arguments):
    command = arguments[0] if arguments else "start"
    if command in ("help", "-h", "--help"):
        print(__doc__)
        return 0
    if not PYTHON.exists():
        print("DARK-TISP is not installed in this folder yet. Run install.py first.")
        return 1
    if command == "start":
        return start(int(arguments[1]) if len(arguments) > 1 else None)
    if command == "stop":
        return stop()
    if command == "open":
        return open_page()
    if command == "logs":
        return logs()
    if command == "status":
        server = running()
        if server and healthy(server["port"]):
            print("Server:              running at http://localhost:%d/ui" % server["port"], flush=True)
        else:
            print("Server:              %s" % ("not responding, see: python dark-tisp.py logs" if server else "stopped"), flush=True)
    return tool(arguments)


if __name__ == "__main__":
    result = main(sys.argv[1:])
    if len(sys.argv) == 1:  # double-clicked
        if result == 0:
            open_page()
        try:
            input("\nPress Enter to close this window. ")
        except EOFError:
            pass
    sys.exit(result)
