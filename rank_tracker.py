import csv
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests


API_URL = "https://api.geekflare.com/search"
API_KEY = os.getenv("GEEKFLARE_API_KEY")

CONFIG_FILE = "config.json"
CSV_FILE = "rank_history.csv"

CSV_FIELDS = [
    "checked_at",
    "keyword",
    "domain",
    "location",
    "device",
    "position",
    "previous_position",
    "position_change",
    "status",
    "result_url",
    "result_title"
]


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def fetch_google_rankings(keyword, location, device, limit):
    headers = {
        "x-api-key": API_KEY,
        "Content-Type": "application/json"
    }

    payload = {
        "query": keyword,
        "serp": True,
        "location": location,
        "device": device,
        "limit": limit
    }

    response = requests.post(
        API_URL,
        headers=headers,
        json=payload,
        timeout=30
    )

    response.raise_for_status()
    data = response.json()

    if data.get("apiStatus") != "success":
        raise ValueError(
            f"API request failed. API code: {data.get('apiCode')}"
        )

    return data.get("data", {}).get("organic", [])


def find_domain_position(organic_results, target_domain):
    target_domain = target_domain.lower().strip()

    for item in organic_results:
        url = item.get("link", "")

        hostname = urlparse(url).hostname or ""
        hostname = hostname.lower().removeprefix("www.")

        if (
            hostname == target_domain
            or hostname.endswith("." + target_domain)
        ):
            return {
                "position": item.get("rank"),
                "title": item.get("title", ""),
                "url": url
            }

    return None


def get_previous_position(keyword, domain, location, device):
    if not os.path.exists(CSV_FILE):
        return None

    previous_record = None

    with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            if (
                row["keyword"] == keyword
                and row["domain"] == domain
                and row["location"] == location
                and row["device"] == device
            ):
                previous_record = row

    if previous_record and previous_record["position"]:
        return int(previous_record["position"])

    return None


def save_ranking(record):
    file_exists = os.path.exists(CSV_FILE)

    with open(CSV_FILE, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)

        if not file_exists or os.path.getsize(CSV_FILE) == 0:
            writer.writeheader()

        writer.writerow(record)


def main():
    if not API_KEY:
        raise ValueError(
            "GEEKFLARE_API_KEY environment variable is missing."
        )

    config = load_config()

    domain = config["domain"]
    location = config["location"]
    device = config["device"]
    limit = config["limit"]

    print("Google Keyword Rank Tracker")
    print(f"Target domain: {domain}")
    print(f"Location: {location}")
    print(f"Device: {device}")
    print("-" * 50)

    for keyword in config["keywords"]:
        print(f"\nChecking keyword: {keyword}")

        try:
            organic_results = fetch_google_rankings(
                keyword,
                location,
                device,
                limit
            )

            ranking = find_domain_position(
                organic_results,
                domain
            )

            previous_position = get_previous_position(
                keyword,
                domain,
                location,
                device
            )

            current_position = (
                ranking["position"] if ranking else None
            )

            position_change = None

            if (
                current_position is not None
                and previous_position is not None
            ):
                position_change = previous_position - current_position

            if ranking:
                status = "found_in_returned_results"
            else:
                status = "not_found_in_returned_results"

            record = {
                "checked_at": datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                ),
                "keyword": keyword,
                "domain": domain,
                "location": location,
                "device": device,
                "position": current_position or "",
                "previous_position": previous_position or "",
                "position_change": (
                    position_change
                    if position_change is not None
                    else ""
                ),
                "status": status,
                "result_url": ranking["url"] if ranking else "",
                "result_title": ranking["title"] if ranking else ""
            }

            save_ranking(record)

            if ranking:
                print(f"Position: {current_position}")
                print(f"URL: {ranking['url']}")

                if position_change is not None:
                    if position_change > 0:
                        print(
                            f"Improved by {position_change} positions"
                        )
                    elif position_change < 0:
                        print(
                            f"Dropped by {abs(position_change)} positions"
                        )
                    else:
                        print("Position unchanged")
                else:
                    print("No previous ranking available for comparison.")

            else:
                print(
                    "Canva was not found in the returned organic results."
                )
                print(
                    "This does not confirm that Canva has no Google ranking."
                )

        except (requests.RequestException, ValueError, KeyError) as error:
            print(f"Error checking keyword: {error}")

        time.sleep(1.1)

    print("\nRanking check completed.")
    print(f"Results saved to {CSV_FILE}")


if __name__ == "__main__":
    main()
