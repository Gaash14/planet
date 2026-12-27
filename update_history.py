import json
import math
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests


def is_valid_ratio(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and 0 <= value <= 1
    )


def main():
    token = os.environ["GIST_TOKEN"]
    gist_id = os.environ["GIST_ID"]
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    with open("schedule.json", encoding="utf-8") as file:
        schedule = json.load(file)

    current_screenings = schedule.get("screenings")
    if not isinstance(current_screenings, list) or not current_screenings:
        raise RuntimeError("schedule.json has no screenings; refusing to update history")

    now_israel = datetime.now(ZoneInfo("Asia/Jerusalem"))
    history_date = (
        now_israel.date()
        if now_israel.hour >= 3
        else now_israel.date() - timedelta(days=1)
    ).isoformat()

    response = requests.get(
        f"https://api.github.com/gists/{gist_id}",
        headers=headers,
        timeout=30,
    )
    response.raise_for_status()
    gist = response.json()

    history_file = gist.get("files", {}).get("history.json")
    if history_file and history_file.get("content"):
        history = json.loads(history_file["content"])
    else:
        history = {"screenings": []}

    if history.get("date") != history_date:
        history = {"screenings": []}

    by_code = {}
    for item in history.get("screenings", []):
        if not isinstance(item, dict):
            continue

        raw_code = item.get("presentationCode")
        ratio = item.get("availabilityRatio")
        if raw_code is None or not is_valid_ratio(ratio):
            continue

        code = str(raw_code).strip()
        if code:
            by_code[code] = {
                "presentationCode": code,
                "availabilityRatio": ratio,
            }

    for current in current_screenings:
        if not isinstance(current, dict):
            continue

        raw_code = current.get("presentationCode")
        if raw_code is None:
            continue

        code = str(raw_code).strip()
        if not code:
            continue

        ratio = current.get("availabilityRatio")
        if is_valid_ratio(ratio):
            by_code[code] = {
                "presentationCode": code,
                "availabilityRatio": ratio,
            }

    updated_at = datetime.now(timezone.utc).isoformat()
    output = {
        "date": history_date,
        "updatedAt": updated_at,
        "screenings": sorted(
            by_code.values(),
            key=lambda item: item["presentationCode"],
        ),
    }

    with open("history.json", "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
