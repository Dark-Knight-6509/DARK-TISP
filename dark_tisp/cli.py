"""DARK-TISP command-line interface.

Usage:
    dark-tisp run [--host H] [--port P] [--reload]
    dark-tisp seed
    dark-tisp keygen
    dark-tisp status
    dark-tisp reset-mfa USERNAME
    dark-tisp version
"""
from __future__ import annotations

import argparse
import sys


def _cmd_run(args: argparse.Namespace) -> int:
    import uvicorn

    from .config import settings
    uvicorn.run(
        "dark_tisp.main:app",
        host=args.host or settings.host,
        port=args.port or settings.port,
        reload=args.reload,
    )
    return 0


def _cmd_seed(_args: argparse.Namespace) -> int:
    from .seed import run
    run()
    return 0


def _cmd_keygen(_args: argparse.Namespace) -> int:
    # Don't import .security.crypto here: it validates the configured key on
    # import, which fails while .env still holds the template placeholder.
    import base64
    import secrets
    print("# Add these to your .env file:")
    print(f"DARKTISP_JWT_SECRET={secrets.token_urlsafe(48)}")
    print(f"DARKTISP_DATA_ENCRYPTION_KEY={base64.b64encode(secrets.token_bytes(32)).decode('ascii')}")
    return 0


def _cmd_status(_args: argparse.Namespace) -> int:
    from .config import settings
    from .integrations import connector_status
    print(f"DARK-TISP org:       {settings.org_name} ({settings.org_id})")
    print(f"Environment:         {settings.env}")
    print(f"Database:            {settings.database_url}")
    print(f"MFA required:        {settings.require_mfa}")
    _print_mfa_accounts()
    print("Connectors:")
    for name, st in connector_status().items():
        flag = "ready" if st["installed"] and st["configured"] else (
            "installed" if st["installed"] else "not installed")
        print(f"  - {name:<10} {flag}")
    return 0


def _print_mfa_accounts() -> None:
    from sqlalchemy.exc import SQLAlchemyError

    from .database import SessionLocal
    from .models import User
    try:
        with SessionLocal() as db:
            users = db.query(User).filter(User.is_active).order_by(User.id).all()
    except SQLAlchemyError:
        return      # database not created yet
    waiting = [u.username for u in users if not u.mfa_enabled]
    print(f"MFA set up:          {len(users) - len(waiting)} of {len(users)} active accounts"
          + (f" (waiting: {', '.join(waiting)})" if waiting else ""))


def _cmd_reset_mfa(args: argparse.Namespace) -> int:
    """Recovery when an authenticator is lost, including the administrator's."""
    from .database import SessionLocal
    from .models import User
    from .security import audit, mfa
    with SessionLocal() as db:
        user = db.query(User).filter(User.username == args.username).first()
        if not user:
            print(f"No such user: {args.username}")
            return 1
        mfa.reset(user)
        db.commit()
        audit.log(db, username="local-cli", action="mfa_reset",
                  resource=args.username, severity="warn")
    print(f"MFA reset for {args.username}. A new QR code is shown at the next sign-in.")
    return 0


def _cmd_version(_args: argparse.Namespace) -> int:
    from . import __version__
    print(f"DARK-TISP {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dark-tisp",
                                description="DARK-TISP threat-intel sharing platform")
    sub = p.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="start the API + dashboard server")
    run.add_argument("--host", default=None)
    run.add_argument("--port", type=int, default=None)
    run.add_argument("--reload", action="store_true")
    run.set_defaults(func=_cmd_run)

    sub.add_parser("seed", help="create demo users and data").set_defaults(func=_cmd_seed)
    sub.add_parser("keygen", help="generate secrets for .env").set_defaults(func=_cmd_keygen)
    sub.add_parser("status", help="show config & connector status").set_defaults(func=_cmd_status)
    reset = sub.add_parser("reset-mfa", help="forget a user's authenticator (lost phone)")
    reset.add_argument("username")
    reset.set_defaults(func=_cmd_reset_mfa)
    sub.add_parser("version", help="print version").set_defaults(func=_cmd_version)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
