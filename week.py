from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json
import math
import time

import requests


ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")


def parse_event_datetime(value: str) -> datetime:
    # The API may return ISO timestamps with Z, an offset, or no timezone.
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ISRAEL_TZ)
    return parsed.astimezone(ISRAEL_TZ)


def fetch_and_sort_schedule(days: int = 7, start_offset: int = 1):
    if days < 1:
        raise ValueError("days must be at least 1")

    today = datetime.now(ISRAEL_TZ).date()
    start_date = today + timedelta(days=start_offset)
    end_date = start_date + timedelta(days=days - 1)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        ),
        "Accept": "application/json",
    }

    parsed_screenings = []
    failed_dates = []
    spillovers = []

    for offset in range(days):
        schedule_date = start_date + timedelta(days=offset)
        date_str = schedule_date.isoformat()

        url = (
            "https://www.planetcinema.co.il/il/data-api-service/v1/quickbook/"
            f"10100/film-events/in-cinema/1072/at-date/{date_str}?attr=&lang=he_IL"
        )

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            failed_dates.append(f"{date_str}: {exc}")
            continue

        body = data.get("body", {})
        films = body.get("films", [])
        films_by_id = {film["id"]: film for film in films if "id" in film}

        for event in body.get("events", []):
            start_value = event.get("eventDateTime")
            if not start_value:
                continue

            start_dt = parse_event_datetime(start_value)
            film = films_by_id.get(event.get("filmId"), {})
            title = film.get("name", "Unknown Movie")
            room = event.get("auditoriumTinyName", "Unknown Room")
            length_minutes = int(film.get("length") or 0)
            end_dt = start_dt + timedelta(minutes=length_minutes)

            # Keep the queried schedule date. The event timestamp can fall
            # after midnight and otherwise extend beyond start_date/end_date.
            if start_dt.date() != schedule_date:
                spillovers.append(
                    f"{date_str} query returned event timestamp {start_dt.isoformat()}"
                )

            raw_availability = event.get("availabilityRatio")
            try:
                availability = float(raw_availability)
            except (TypeError, ValueError):
                raise ValueError(
                    f"Invalid availabilityRatio for {date_str}, "
                    f"{room} at {start_dt:%H:%M}: {raw_availability!r}"
                )

            if not math.isfinite(availability) or not 0 <= availability <= 1:
                raise ValueError(
                    f"availabilityRatio out of range for {date_str}, "
                    f"{room} at {start_dt:%H:%M}: {availability}"
                )

            parsed_screenings.append({
                "presentationCode": event.get("presentationCode"),
                "date": date_str,
                "room": room,
                "start": start_dt.strftime("%H:%M"),
                "end": end_dt.strftime("%H:%M"),
                "title": title,
                "availabilityRatio": availability,
                "_start_dt": start_dt,
            })

        if offset < days - 1:
            time.sleep(0.25)

    if failed_dates:
        details = "\n".join(failed_dates)
        raise RuntimeError(
            "Schedule was not written because one or more dates failed:\n" + details
        )

    parsed_screenings.sort(
        key=lambda screening: (
            screening["_start_dt"],
            int("".join(filter(str.isdigit, screening["room"])))
            if any(char.isdigit() for char in screening["room"])
            else 999,
        )
    )

    for screening in parsed_screenings:
        del screening["_start_dt"]

    output_data = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "days": days,
        "screenings": parsed_screenings,
    }

    with open("week.json", "w", encoding="utf-8") as file:
        json.dump(output_data, file, ensure_ascii=False, separators=(",", ":"))

    print(
        f"Created week.json: {start_date} to {end_date}, "
        f"{len(parsed_screenings)} screenings."
    )
    if spillovers:
        print(
            f"{len(spillovers)} event timestamps fell on a different local date "
            "than their queried schedule date; they were kept under the queried date."
        )
        for item in spillovers[:10]:
            print(f"  {item}")


if __name__ == "__main__":
    fetch_and_sort_schedule(days=7, start_offset=1)
