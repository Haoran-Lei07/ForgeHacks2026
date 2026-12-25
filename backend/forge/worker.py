import argparse
import time

from .db import SOURCE, db, health, migrate
from .jobs import dispatch, reconcile
from .monitoring import model_mode
from .source import fetch, parse, sync


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            "init",
            "reset-demo",
            "sync",
            "jobs",
            "run",
            "preview-hibp",
            "status",
            "check-openai",
            "review-demo",
        ],
    )
    parser.add_argument(
        "--source", choices=["demo_fixture", "hibp"], default="demo_fixture"
    )
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.action == "review-demo":
        from .monitoring import review_pending
        from .terra import configured_key, predict

        if (
            SOURCE != "demo_fixture"
            or args.source != "demo_fixture"
            or not args.confirm
        ):
            parser.error(
                "Demo only. Add --confirm for at most one paid fictional review."
            )
        key = configured_key()
        if not key:
            raise SystemExit("OpenAI key not configured.")
        if not sync():
            raise SystemExit("Demo sync failed.")
        stats = review_pending(lambda p: predict(p, key=key), limit=1)
        print("Demo monitoring review", stats)
        if stats["fallbacks"]:
            raise SystemExit("Review could not be validated. The case remains pending.")
        return
    if args.action == "check-openai":
        from .terra import check_key, configured_key

        try:
            key = configured_key()
        except (OSError, UnicodeError):
            raise SystemExit("Cannot access Windows Credential Manager.") from None
        if not key:
            raise SystemExit("OpenAI key not configured.")
        if not args.confirm:
            print("Key configured. Add --confirm to make one paid sample request.")
            return
        status = check_key(key)
        print("OpenAI sample:", status)
        if status != "verified":
            raise SystemExit(1)
        return
    if args.action == "preview-hibp":
        print(
            "Have I Been Pwned https://haveibeenpwned.com/",
            len(parse(fetch(), False)),
            "parsed, no storage",
        )
        return
    if args.action in ("init", "reset-demo"):
        if args.action == "reset-demo" and not args.confirm:
            parser.error("reset-demo requires --confirm")
        migrate(reset=args.confirm and args.action == "reset-demo")
        return
    if args.source != SOURCE:
        parser.error("Use separate demo and production environments")
    due = maintenance = 0
    while True:
        ok = True
        syncing = args.action in ("sync", "run") and time.monotonic() >= due
        if syncing:
            ok = sync()
            due = time.monotonic() + 3600
            if ok:
                maintenance = time.monotonic() + 60
        if args.action in ("run", "jobs", "sync"):
            if (
                args.action == "jobs"
                or not ok
                or (args.action == "run" and time.monotonic() >= maintenance)
            ):
                reconcile()
                maintenance = time.monotonic() + 60
            dispatch()
        if args.action != "run" or syncing:
            with db() as c:
                print(SOURCE, model_mode(), health(c), flush=True)
        if args.action != "run":
            if not ok:
                raise SystemExit(1)
            return
        time.sleep(5)


if __name__ == "__main__":
    main()
