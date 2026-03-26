# Project: 3D Printer Production Simulator

## What This Is
An interactive factory simulation where users act as production planners, managing inventory, purchasing, and production scheduling for a 3D printer manufacturing facility. The system uses day-stepped discrete event simulation—each day triggers demand, deliveries arrive, and players decide what to produce and buy. Realistic constraints include BOM dependencies, supplier lead times, warehouse capacity, and finite daily production capacity.

## Tech Stack
- **Python 3.11+**: Type hints, async/await, extensive ecosystem
- **FastAPI + Pydantic**: Async-native REST API with automatic OpenAPI/Swagger docs
- **HTMX + Alpine.js + Tailwind CSS**: Server-driven UI with minimal JavaScript
- **SQLite (WAL mode)**: Zero-config ACID database, file portability
- **Custom simulation loop**: Day-granularity model (SimPy rejected—see PRD rationale)
- **Plotly.js**: Interactive charts via CDN
- **Docker Compose**: Single-command deployment, dev/prod parity
- **pytest + httpx**: Sync with FastAPI test patterns

## Architecture Decisions

### Layered Design
UI → API → Services → Data separation enables:
- API-first access (every UI action programmatic)
- Testable business logic (no framework coupling)
- Swap-able storage (JSON import/export requirement)

### Why HTMX over Streamlit?
| Approach | Pros | Cons | Verdict |
|----------|------|------|---------|
| React/Vue SPA | Rich interactivity | Build complexity, routing, state sync | Rejected |
| Streamlit | Fastest prototype | Monolithic, limited customization, session quirks | Rejected |
| HTMX + Templates | Standard HTML, incremental enhancement | Less flashy, server round-trips | Selected |

### Why SQLite over PostgreSQL?
- ACID compliance critical for order/inventory consistency
- WAL mode enables ~20 concurrent readers (our target)
- File-based directly supports JSON import/export workflow
- SQLModel abstraction allows migration later if needed

### Custom Simulation Loop vs SimPy
> "While SimPy excels at continuous-event simulations (machine breakdowns, queueing networks), our day-granularity model benefits from explicit, readable step functions. A custom implementation reduces dependency count and makes the simulation flow visible in code reviews."

**Daily cycle sequence:**
1. Complete orders (in_progress → completed, consume materials)
2. Deliver goods (process POs due today, add to inventory)
3. Spawn demand (Poisson-distributed orders)
4. Start production (fill capacity from released queue)
5. Save state (persist all changes, append events)

## Data Model

| Entity | Purpose | Key Relationships |
|--------|---------|-------------------|
| Product | Raw material or finished printer | Has BOM entries, tracked in Inventory |
| BOM | Component recipe for finished goods | Links Product → Product (many-to-many through bom table) |
| Supplier | Vendor offering specific material | Supplies one product type with defined cost/lead time |
| Inventory | Current stock per product | Tracks quantity/reserved; calculated availability = quantity - reserved |
| ManufacturingOrder | Customer demand | Status: pending → released → in_progress → completed |
| PurchaseOrder | Replenishment request | Status: pending → partial → delivered; ordered from Supplier |
| Event | Append-only audit trail | Logged after every state change |
| SimulationState | Single-row singleton | Tracks current_day, capacity_per_day, is_paused |

## Coding Conventions

- **Type hints everywhere**: `def func(x: int) -> str:` no exceptions
- **Pydantic models**: All API request/response schemas define contracts
- **Separation of concerns**: Routes in `src/api/`, business logic in `src/services/`
- **Docstrings**: Public functions and classes get docstrings
- **Configuration**: Environment variables or `.env` file only
- **Database sessions**: SQLModel context managers (`with Session() as db:`)
- **Async handlers**: All FastAPI routes use `async def`
- **Error format**: RFC 7807 Problem Details
- **Commit messages**: `<type>(<scope>): <description>` (e.g., `feat(api): add purchase order endpoints`)

## Project Structure

```
printer-factory-sim/
├── src/
│   ├── api/           # FastAPI route handlers
│   │   ├── simulation.py
│   │   ├── products.py
│   │   ├── orders.py
│   │   └── ...
│   ├── services/      # Business logic
│   │   ├── simulation_engine.py
│   │   ├── inventory_service.py
│   │   └── ...
│   ├── models/        # SQLModel database models
│   └── main.py        # FastAPI app entry point
├── tests/
│   ├── unit/
│   └── integration/
├── docs/
│   ├── PRD.md         # Product Requirements Document
│   └── api-spec.yaml  # OpenAPI spec (auto-generated too)
├── migrations/        # SQL migration scripts
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── CLAUDE.md          # This file
└── README.md
```

## Development Workflow

1. Create feature branch: `git checkout -b feat/order-management`
2. Make changes with tests
3. Run local dev server: `docker-compose up --build`
4. Test API at http://localhost:8000/docs
5. Submit PR when all checks green

## Current State

**Phase 1: Kickoff Session** — IN PROGRESS

Completed:
- [x] PRD drafted (docs/PRD.md)
- [x] CLAUDE.md created
- [ ] GitHub repository initialized with .gitignore
- [ ] Project structure created (src/, tests/, docs/)
- [ ] Dependencies configured (requirements.txt)
- [ ] Docker setup (Dockerfile, docker-compose.yml)
- [ ] FastAPI skeleton running (health check endpoint)
- [ ] GitHub Issues created for milestones

Next (today's session):
1. Initialize Git repo structure
2. Add requirements.txt with pinned versions
3. Create Dockerfile + docker-compose.yml
4. Wire up basic FastAPI app with /health endpoint
5. Verify `docker-compose up` shows Swagger docs
