"""Explicit local-only Firebase configuration for isolated QA processes."""
import os
import socket
import urllib.request

PROJECT = "demo-nutrition-qa"
AUTH = "127.0.0.1:9099"
STORE = "127.0.0.1:8080"
ENV = {"NUTRITION_QA": "1", "GCLOUD_PROJECT": PROJECT,
       "FIREBASE_AUTH_EMULATOR_HOST": AUTH, "FIRESTORE_EMULATOR_HOST": STORE}


def enabled():
    if not any(k in os.environ for k in ENV if k != "GCLOUD_PROJECT") and os.getenv("GCLOUD_PROJECT") != PROJECT:
        return False
    if (any(os.getenv(k) != v for k, v in ENV.items())
            or os.getenv("GOOGLE_CLOUD_PROJECT", PROJECT) != PROJECT
            or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")):
        raise RuntimeError("Local QA configuration incomplete or unsafe. Use run_qa.py.")
    return True


def require_local():
    if not enabled():
        raise RuntimeError("QA environment required")
    for host in (AUTH, STORE):
        with socket.create_connection(("127.0.0.1", int(host.split(":")[1])), timeout=2):
            pass


def database():
    require_local()
    from google.auth.credentials import AnonymousCredentials
    from google.cloud.firestore import Client
    return Client(project=PROJECT, credentials=AnonymousCredentials())


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def local_open(request, timeout):
    if not enabled() or request.host != AUTH or request.type != "http":
        raise RuntimeError("Only local Auth emulator allowed")
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=timeout)


def clock(zone):
    """Only business dates are virtual. Session expiry and write guards use real time."""
    import datetime as dt
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(zone)
    if enabled() and "NUTRITION_QA_NOW" in os.environ:
        stamp = dt.datetime.fromisoformat(os.environ["NUTRITION_QA_NOW"])
        if stamp.tzinfo is None:
            raise ValueError("NUTRITION_QA_NOW requires an explicit UTC offset")
        return stamp.astimezone(tz)
    return dt.datetime.now(tz)
