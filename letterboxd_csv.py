import csv
import json
from pathlib import Path

csv_files = list(Path(".").glob("*.csv"))
username = csv_files[0].name.split("-")[1]
print(csv_files[0], username)


def csv_to_json(csv_file_path, json_file_path):
    # Read CSV and convert rows to a list of dictionaries
    with open(csv_file_path, mode='r', encoding='utf-8') as csv_file:
        csv_reader = csv.DictReader(csv_file)
        csv_data = list(csv_reader)

    data = {"username": username, "film_count": len(csv_data), "films": csv_data}

    # Write the list of dictionaries to a JSON file
    with open(json_file_path, mode='w', encoding='utf-8') as json_file:
        json.dump(data, json_file, indent=4)

# Example Usage
csv_to_json('watchlist-tabtab-2026-10-29-18-45-utc.csv', 'watchlist.json')