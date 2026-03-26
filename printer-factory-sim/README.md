# 3D Printer Production Simulator

A day-stepped discrete event simulation where users act as production planners managing a 3D printer manufacturing facility.

## Quick Start

### Running with Docker

```bash
docker-compose up --build
```

API available at http://localhost:8000
Swagger docs at http://localhost:8000/docs

### Local Development

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

## Project Structure

```
printer-factory-sim/
├── src/                    # Application source code
│   ├── __init__.py
│   └── main.py            # FastAPI application entry point
├── tests/                  # Test suite
├── docs/                   # Documentation
│   └── PRD.md             # Product Requirements Document
├── data/                   # SQLite database (runtime)
├── requirements.txt        # Python dependencies
├── docker-compose.yml      # Docker orchestration
├── Dockerfile             # Container definition
└── README.md              # This file
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/info/health` | Health check |
| GET | `/simulation/state` | Get current state |
| POST | `/simulation/advance` | Advance one day |
| POST | `/simulation/reset` | Reset to Day 1 |

Full documentation: http://localhost:8000/docs

## Development

See [CLAUDE.md](./CLAUDE.md) for coding conventions and workflow guidelines.
