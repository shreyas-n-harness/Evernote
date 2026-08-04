# Evernote

A Python/FastAPI notes service. It preserves the existing routes, response fields, SQLite storage, and environment variables of the Node implementation.

## Prerequisites

- Python 3.9 or newer
- Docker (optional)

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app
```

The API is available at `http://localhost:8080`; interactive API documentation is available at `/docs`.

`PORT` controls the serving port when using the command below, and `DB_PATH` controls the SQLite file. The defaults match the Node app: port `8080` and `./data/notes.db`.

```bash
PORT=3000 DB_PATH=./mydata/notes.db python -m app
```

## Run tests

```bash
python -m pytest
```

## Run with Docker

```bash
docker build -t evernote .
docker run -p 8080:8080 -v "$(pwd)/data:/app/data" evernote
```

## API

- `GET /` — welcome message
- `POST /api/notes` — create a note
- `GET /api/notes?title=...` — list notes, optionally filtered by title
- `GET /api/notes/published` — list published notes
- `GET /api/notes/:id` — retrieve one note
- `PUT /api/notes/:id` — update a note
- `DELETE /api/notes/:id` — delete one note
- `DELETE /api/notes` — delete all notes
