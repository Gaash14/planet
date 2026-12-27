from datetime import datetime, timedelta
import json
import requests


def fetch_and_sort_schedule():
    # 1. Dynamically get today's date in YYYY-MM-DD format
    today_str = datetime.now().strftime("%Y-%m-%d")

    # 2. Build URL dynamically for Rishon LeZion (Cinema ID: 1072)
    url = f"https://www.planetcinema.co.il/il/data-api-service/v1/quickbook/10100/film-events/in-cinema/1072/at-date/{today_str}?attr=&lang=he_IL"

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        ),
        "Accept": "application/json",
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
    except Exception as e:
        print(f"Error fetching data: {e}")
        return

    # 3. Create a lookup map for films (ID -> Metadata)
    films = data.get("body", {}).get("films", [])
    films_dict = {film["id"]: film for film in films}

    events = data.get("body", {}).get("events", [])
    parsed_screenings = []

    # 4. Process each screening event
    for event in events:
        film_id = event.get("filmId")
        film = films_dict.get(film_id, {})

        title = film.get("name", "Unknown Movie")
        length_minutes = film.get("length", 0)

        # Parse ISO start time (e.g., '2026-11-05T20:50:00')
        start_str = event.get("eventDateTime")
        if not start_str:
            continue

        start_time = datetime.fromisoformat(start_str)
        end_time = start_time + timedelta(minutes=length_minutes)

        room = event.get("auditoriumTinyName", "Unknown Room")

        # Extract availability ratio (e.g., 0.2581 means 25.8% seats available)
        availability_ratio = event.get("availabilityRatio", None)

        # Extract presentationCode (unique session ID)
        presentation_code = event.get("presentationCode", None)

        parsed_screenings.append({
            "presentationCode": presentation_code,
            "room": room,
            "start": start_time.strftime("%H:%M"),
            "end": end_time.strftime("%H:%M"),
            "title": title,
            "availabilityRatio": availability_ratio,
        })

    # 5. Sort by Room Number (extracting numeric ID) then by Start Time
    parsed_screenings.sort(
        key=lambda x: (
            int("".join(filter(str.isdigit, x["room"])))
            if any(c.isdigit() for c in x["room"])
            else 999,
            x["start"],
        )
    )

    # 6. Display formatted schedule in logs (added Presentation Code column)
    print(f"--- Cinema Schedule for Rishon LeZion ({today_str}) ---")
    print(
        f"{'Code':<10} | {'Room':<8} | {'Start':<6} | {'End':<6} |"
        f" {'Avail %':<8} | {'Movie Title'}"
    )
    print("-" * 75)
    for s in parsed_screenings:
        avail_str = (
            f"{s['availabilityRatio'] * 100:.1f}%"
            if s["availabilityRatio"] is not None
            else "N/A"
        )
        code_str = str(s["presentationCode"]) if s["presentationCode"] else "N/A"
        print(
            f"{code_str:<10} | {s['room']:<8} | {s['start']:<6} |"
            f" {s['end']:<6} | {avail_str:<8} | {s['title']}"
        )

    # 7. Save to schedule.json
    output_data = {"date": today_str, "screenings": parsed_screenings}

    with open("first-schedule.json", "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=4)
    print("\nfirst-schedule.json created/updated successfully with availability data!")


if __name__ == "__main__":
    fetch_and_sort_schedule()
