# DARK-TISP

DARK-TISP is an open-source Threat Intelligence Sharing Platform. Organizations
use it to collect, check, link and share signs of attacks, such as harmful IP
addresses, domains, links and file hashes.

## What it does

- Cleans and scores threat data automatically, and finds links between threats
- Controls access with four roles: admin, analyst, contributor and viewer
- Requires MFA (a 6-digit phone code) for every account
- Encrypts sensitive fields with AES-256
- Exports STIX 2.1, Splunk, Suricata and SOAR files, and has a TAXII 2.1 feed
- Records activity and locks an account after five wrong passwords or codes

## What is in this folder

| File or folder | Purpose |
|---|---|
| `install.py` | The installer. Double-click it to install the tool |
| `Installation-Guide.pdf` | Installation guide with pictures |
| `dark_tisp` | The tool |
| `dark-tisp.py` | Starts, stops and manages the tool. Double-click it to start the tool |
| `requirements.txt` | The Python packages the tool needs |
| `.env.example` | Template for the settings file |
| `README.md` | This guide |

The project report, `DARK-TISP-Report.pdf`, is in the zip file next to this folder.

## What you need

- Windows 10 or 11
- Python 3.10 or later, from https://www.python.org/downloads/ (select "Add Python to PATH")
- An internet connection for the installation and for the dashboard charts
- A phone with an authenticator app. Aegis (https://getaegis.app) is free and
  open source for Android. Any other app that supports TOTP codes also works.

## Install

1. Extract the whole zip file. Do not run the installer from inside the zip.
2. Open the `DARK-TISP` folder and double-click `install.py`.
3. When it finishes, the sign-in page opens in your browser.

`Installation-Guide.pdf` shows every step with pictures, and also how to install
by hand and how to solve problems.

Keep the file `.env` private and keep a copy of it: encrypted data cannot be read
without its keys. You can run `install.py` again; it keeps your settings and data.

## Run

Double-click `dark-tisp.py` to start the tool. For the other commands, open PowerShell
in the `DARK-TISP` folder:

```powershell
python dark-tisp.py start     # start the tool in the background
python dark-tisp.py open      # open it in the browser
python dark-tisp.py status    # show if it is running, and who has MFA
python dark-tisp.py logs      # show recent messages
python dark-tisp.py stop      # stop the tool
```

The address is http://localhost:8080/ui. If port 8080 is in use, the tool chooses another
one and shows the address. Only this computer can connect to the tool.

## Default accounts

| User name | Password | Role |
|---|---|---|
| `admin` | `Admin!Passw0rd!` | Administrator |
| `analyst` | `Analyst!Passw0rd!` | Analyst |
| `contributor` | `Contrib!Passw0rd!` | Contributor |
| `viewer` | `Viewer!Passw0rd!` | Viewer |

These accounts are for testing only, and everyone who has this file knows the
passwords. Before real use, create new accounts and disable these on the API
page: http://localhost:8080/docs.

## First sign-in: set up MFA with Aegis

1. Sign in with a user name and password. A QR code appears.
2. In Aegis, tap **+** and choose **Scan QR code**. Save the entry.
3. Type the 6-digit code on the page and click **Turn on MFA**.
4. Repeat for each account. After that, every sign-in asks for the current code.

Lost phone: run `python dark-tisp.py reset-mfa admin`, with the user name at the end.
A new QR code appears at the next sign-in.

## Known limits

- The TAXII feed can be read without signing in, and some TAXII programs reject
  its download format.
- Every signed-in user can see the data of all organizations.
- The tool uses HTTP. Set up HTTPS before other computers connect to it.
- There is no change-password function yet.
- Connectors for MISP, OpenCTI, TheHive and Elastic are in the code, but they
  need extra packages and have not been tested with those tools.

## License

Apache License 2.0: https://www.apache.org/licenses/LICENSE-2.0
