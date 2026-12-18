"""Test configuration — isolate the database and secrets before import."""
import base64
import os
import tempfile

# Must be set before dark_tisp.config is imported anywhere.
_tmp = tempfile.mkdtemp(prefix="darktisp-test-")
os.environ.setdefault("DARKTISP_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("DARKTISP_ENV", "development")
os.environ.setdefault("DARKTISP_JWT_SECRET", "test-secret-do-not-use")
os.environ.setdefault("DARKTISP_DATA_ENCRYPTION_KEY",
                      base64.b64encode(os.urandom(32)).decode("ascii"))
os.environ.setdefault("DARKTISP_REQUIRE_MFA", "false")
