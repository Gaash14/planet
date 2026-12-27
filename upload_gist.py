import json
import os
import requests


def update_gist(
    gist_id: str,
    token: str,
    filename: str = "week.json",
) -> None:
    with open(filename, "r", encoding="utf-8") as f:
        content = f.read()

    url = f"https://api.github.com/gists/{gist_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {
        "files": {
            filename: {
                "content": content,
            }
        }
    }

    response = requests.patch(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    print(f"Successfully updated Gist {gist_id} with {filename} ({len(content)} chars).")


if __name__ == "__main__":
    gist_id = os.environ["GIST_ID"]
    token = os.environ["GIST_TOKEN"]
    update_gist(gist_id=gist_id, token=token, filename="week.json")
