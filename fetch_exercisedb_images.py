#!/usr/bin/env python3
"""
Download ExerciseDB exercise images and map them by exercise number.

Usage:
  # Option A: set environment variable
  export RAPIDAPI_KEY="your_key_here"
  python fetch_exercisedb_images.py

  # Option B: create a .env file
  # RAPIDAPI_KEY=your_key_here
  # IMAGE_RESOLUTION=180
  python fetch_exercisedb_images.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://exercisedb.p.rapidapi.com"
DEFAULT_PAGE_SIZE = 10
DEFAULT_RESOLUTION = 180
MAPPING_PATH = Path("exercise_image_mapping.json")
STATE_PATH = Path("exercise_fetch_state.json")


def load_dotenv(env_path: Path = Path(".env")) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def _get_json(path: str, params: dict[str, Any]) -> Any:
    query = urlencode(params)
    url = f"{BASE_URL}{path}?{query}"
    req = Request(url, method="GET")
    with urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_exercise_page(api_key: str, offset: int, page_size: int) -> list[dict[str, Any]]:
    params = {
        "rapidapi-key": api_key,
        "offset": offset,
        "limit": page_size,
    }
    page = _get_json("/exercises", params)
    if not isinstance(page, list):
        raise RuntimeError(f"Unexpected exercises response: {page}")
    return page


def fetch_image_bytes(api_key: str, exercise_id: str, resolution: int) -> bytes:
    params = {
        "rapidapi-key": api_key,
        "exerciseId": exercise_id,
        "resolution": resolution,
    }
    query = urlencode(params)
    url = f"{BASE_URL}/image?{query}"
    req = Request(url, method="GET")
    with urlopen(req, timeout=60) as resp:
        return resp.read()


def load_mapping(mapping_path: Path) -> list[dict[str, Any]]:
    if not mapping_path.exists():
        return []
    try:
        data = json.loads(mapping_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print(f"Warning: {mapping_path} is not valid JSON. Starting a new mapping list.")
        return []
    if isinstance(data, list):
        return data
    print(f"Warning: {mapping_path} does not contain a JSON array. Starting a new mapping list.")
    return []


def save_mapping(mapping_path: Path, mapping: list[dict[str, Any]]) -> None:
    mapping_path.write_text(json.dumps(mapping, indent=2), encoding="utf-8")


def load_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {"next_offset": 0, "page_size": DEFAULT_PAGE_SIZE}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"next_offset": 0, "page_size": DEFAULT_PAGE_SIZE}
    if not isinstance(data, dict):
        return {"next_offset": 0, "page_size": DEFAULT_PAGE_SIZE}
    next_offset = int(data.get("next_offset", 0))
    page_size = int(data.get("page_size", DEFAULT_PAGE_SIZE))
    return {"next_offset": max(next_offset, 0), "page_size": max(page_size, 1)}


def save_state(state_path: Path, state: dict[str, Any]) -> None:
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def main() -> int:
    load_dotenv()
    api_key = os.getenv("RAPIDAPI_KEY")
    if not api_key:
        print("Error: RAPIDAPI_KEY is not set.")
        print("Set it with either:")
        print("  export RAPIDAPI_KEY='your_key_here'")
        print("or create .env with:")
        print("  RAPIDAPI_KEY=your_key_here")
        return 1

    page_size = int(os.getenv("EXERCISE_PAGE_SIZE", str(DEFAULT_PAGE_SIZE)))
    resolution = int(os.getenv("IMAGE_RESOLUTION", str(DEFAULT_RESOLUTION)))

    output_dir = Path("exercise_images")
    output_dir.mkdir(parents=True, exist_ok=True)
    mapping = load_mapping(MAPPING_PATH)
    seen_ids = {str(item.get("exercise_id", "")).strip() for item in mapping}
    seen_ids.discard("")

    state = load_state(STATE_PATH)
    if not STATE_PATH.exists() and seen_ids:
        state["next_offset"] = (len(seen_ids) // page_size) * page_size
        state["page_size"] = page_size
        save_state(STATE_PATH, state)
    if state["page_size"] != page_size:
        # Keep page tracking consistent with current config.
        state["next_offset"] = 0
        state["page_size"] = page_size
        save_state(STATE_PATH, state)

    print(f"Starting from offset={state['next_offset']}, page_size={page_size}, resolution={resolution}")
    print(f"Already downloaded: {len(seen_ids)} images")

    downloaded_this_run = 0
    reached_end = False

    while True:
        offset = state["next_offset"]
        try:
            page = fetch_exercise_page(api_key, offset, page_size)
        except HTTPError as e:
            print(f"HTTP error while fetching exercise page: {e.code} {e.reason}")
            if e.code in (401, 403):
                print("Check your API key and ensure you are subscribed to ExerciseDB on RapidAPI.")
            if e.code == 429:
                print("Rate limit reached. Re-run later to continue.")
            break
        except URLError as e:
            print(f"Network error while fetching exercise page: {e}")
            break
        except Exception as e:  # noqa: BLE001
            print(f"Unexpected error while fetching exercise page: {e}")
            break

        if not page:
            reached_end = True
            print("No more exercises returned by API. Reached end of dataset.")
            break

        print(f"Fetched page at offset={offset} with {len(page)} exercises")
        completed_page = True

        for exercise in page:
            exercise_id = str(exercise.get("id", "")).strip()
            if not exercise_id or exercise_id in seen_ids:
                continue

            exercise_number = len(mapping) + 1
            filename = f"{exercise_number:04d}_{exercise_id}.gif"
            file_path = output_dir / filename

            try:
                image_bytes = fetch_image_bytes(api_key, exercise_id, resolution)
                file_path.write_bytes(image_bytes)
            except HTTPError as e:
                print(f"Failed image {exercise_id}: HTTP {e.code} {e.reason}")
                if e.code == 429:
                    print("Rate/quota limit reached while fetching images. Re-run later to continue.")
                    completed_page = False
                    break
                if e.code == 403:
                    print(
                        "Access denied for requested image resolution. "
                        "Set IMAGE_RESOLUTION=180 in .env for Basic plan."
                    )
                    completed_page = False
                    break
                continue
            except URLError as e:
                print(f"Failed image {exercise_id}: network error {e}")
                completed_page = False
                break
            except Exception as e:  # noqa: BLE001
                print(f"Failed image {exercise_id}: {e}")
                completed_page = False
                break

            mapping.append(
                {
                    "exercise_number": exercise_number,
                    "exercise_id": exercise_id,
                    "name": exercise.get("name"),
                    "bodyPart": exercise.get("bodyPart"),
                    "target": exercise.get("target"),
                    "image_file": str(file_path),
                }
            )
            seen_ids.add(exercise_id)
            downloaded_this_run += 1
            save_mapping(MAPPING_PATH, mapping)
            print(f"Saved {filename} ({downloaded_this_run} new this run)")
            time.sleep(0.1)

        if not completed_page:
            save_state(STATE_PATH, state)
            break

        state["next_offset"] = offset + page_size
        save_state(STATE_PATH, state)

    if reached_end:
        state["next_offset"] = 0
        save_state(STATE_PATH, state)

    print(f"Saved mapping file: {MAPPING_PATH}")
    print(f"Saved state file: {STATE_PATH}")
    print(f"Downloaded new images this run: {downloaded_this_run}")
    print(f"Total unique images downloaded: {len(mapping)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
