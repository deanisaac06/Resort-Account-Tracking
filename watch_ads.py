"""Watches the ski area ad tracker (deanisaac06/Ski-Area-Ad-Tracking) from here, and emails you if it has stopped.

The ad tracker checks its own health every run, but if its runs stop altogether nothing over there can say so.
This tracker runs on its own schedule, so it looks at the ad tracker's runs every run: if none has finished
successfully for STUCK_DAYS, you get an email, a reminder every STUCK_DAYS while it lasts, and one when it's
running again. (The ad tracker watches this one the same way, in its health.py.)

State: data/watch.json
Run:  python watch_ads.py
"""
import json
import os
from datetime import datetime, timedelta, timezone

import requests

import outputs

REPO, WORKFLOW = "deanisaac06/Ski-Area-Ad-Tracking", "weekly.yml"
STUCK_DAYS = 3
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "watch.json")


def last_success():
    h = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    r = requests.get(f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW}/runs",
                     params={"status": "success", "per_page": 1}, headers=h, timeout=30)
    r.raise_for_status()
    runs = r.json().get("workflow_runs") or []
    return datetime.fromisoformat(runs[0]["updated_at"].replace("Z", "+00:00")) if runs else None


def main():
    now = datetime.now(timezone.utc)
    try:
        last = last_success()
    except Exception as e:
        print("Ad tracker status not read:", str(e)[:150])
        return
    try:
        with open(STATE, encoding="utf-8") as f:
            st = json.load(f)
    except (FileNotFoundError, ValueError):
        st = {}
    stuck = last is None or now - last > timedelta(days=STUCK_DAYS)
    link = f"https://github.com/{REPO}/actions"
    if stuck:
        mailed = st.get("mailed")
        if not mailed or now - datetime.fromisoformat(mailed) >= timedelta(days=STUCK_DAYS):
            when = f"{last:%b %-d %H:%M} UTC" if last else "ever"
            body = (f"The ski area ad tracker hasn't finished a run since {when}, so no Meta or Google ads are being "
                    f"collected. Meta ads that start and stop while it's down are lost.\n\nRuns and logs: {link}\n\n"
                    "Try Actions > Ad library (weekly) > Run workflow. If that run fails, its log says why.\n\n"
                    "(Sent by the Instagram tracker, which watches the ad tracker. You'll get a reminder every "
                    f"{STUCK_DAYS} days while it lasts, and one email when it's running again.)")
            if outputs.send_email("Ad tracker has stopped running", body):
                st["mailed"] = now.isoformat(timespec="minutes")
        print(f"Ad tracker: no successful run since {last} - stuck")
    else:
        if st.get("mailed"):
            outputs.send_email("Ad tracker is running again",
                               f"The ski area ad tracker finished a run at {last:%b %-d %H:%M} UTC.\n\n{link}")
        st = {}
        print(f"Ad tracker: last successful run {last:%Y-%m-%d %H:%M} UTC - fine")
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)


if __name__ == "__main__":
    main()
