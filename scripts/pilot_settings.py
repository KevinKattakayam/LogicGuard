"""Explicit experimental configuration; no changes to upstream source."""
import os
from pathlib import Path

from tests.settings import *  # noqa: F403

# The base handler changes status but does not itself release stock.
# A deliberately nonterminal status pipeline supports a separately labelled
# composed history, not a claim about any production shop's policy.
OSCAR_INITIAL_ORDER_STATUS = "Paid"
OSCAR_ORDER_STATUS_PIPELINE = {"Paid": ("Cancelled",), "Cancelled": ("Paid",)}
OSCAR_ORDER_STATUS_CASCADE = {}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

scratch = Path(os.environ["PILOT_SCRATCH"]).resolve()
db = Path(os.environ["DATABASE_NAME"]).resolve()
if scratch not in db.parents:
    raise RuntimeError("Database must be disposable and inside the pilot scratch directory")
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": str(db)}}
HAYSTACK_CONNECTIONS = {
    "default": {
        "ENGINE": "haystack.backends.whoosh_backend.WhooshEngine",
        "PATH": str(db.parent / (db.stem + "-whoosh")),
    }
}
MEDIA_ROOT = str(db.parent / (db.stem + "-media"))
