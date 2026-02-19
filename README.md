# ExerciseDB Image Fetcher

This script downloads ExerciseDB GIF images and creates a JSON mapping file with exercise number to image file.

## 1) Register and get API key

1. Open the ExerciseDB RapidAPI page: `https://rapidapi.com/justin-WFnsXH_t6/api/exercisedb`
2. Sign in to RapidAPI and subscribe to the API plan you want.
3. Copy your RapidAPI key.

## 2) Add your API key

Option A (recommended): use a `.env` file.

1. Copy `.env.example` to `.env`
2. Set your key in `.env`

```bash
cp .env.example .env
```

Then edit `.env` and set:
```bash
RAPIDAPI_KEY="your_key_here"
IMAGE_RESOLUTION=180
EXERCISE_PAGE_SIZE=10
```

Option B: export it in your shell session.

```bash
export RAPIDAPI_KEY="your_key_here"
```

## 3) Run the downloader

```bash
python3 fetch_exercisedb_images.py
```

## Output

- `exercise_images/` contains files named like `0001_0001.gif`
- `exercise_image_mapping.json` contains:
  - `exercise_number`
  - `exercise_id`
  - exercise metadata (`name`, `bodyPart`, `target`)
  - `image_file`
- `exercise_fetch_state.json` stores pagination progress (`next_offset`) so each run continues where the previous run stopped.

## Notes

- If you get `401` or `403`, verify the key and subscription status.
- Basic plan supports `IMAGE_RESOLUTION=180`.
- Re-running the script appends new images and mapping entries instead of overwriting previous downloads.
