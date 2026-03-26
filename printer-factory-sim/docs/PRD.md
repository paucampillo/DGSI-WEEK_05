# Product Requirements Document: 3D Printer Production Simulator

**Version:** 1.0
**Date:** 2026-03-26
**Status:** Draft for Review

---

## 1. Executive Summary

The 3D Printer Production Simulator is an interactive factory management tool where users serve as production planners, making daily decisions about manufacturing schedules and material procurement. The system models realistic constraints including bill-of-materials dependencies, supplier lead times, warehouse capacity limits, and finite production capacity. Each simulated day generates customer demand, and players must balance inventory levels against purchasing costs while maximizing throughput.

This document defines the complete system design, from data structures through user interface patterns. All architectural choices prioritize maintainability, testability, and cross-platform portability.

---

## 2. System Analysis & Design Approach

### 2.1 Core Simulation Philosophy

The simulation operates on a **day-stepped discrete event model**. This approach was chosen over continuous-time simulation because:
- Matches how production planners actually think (daily shifts, weekly deliveries)
- Simplifies UI interaction (user acts between days)
- Makes debugging and reproducibility straightforward
- Reduces computational overhead for educational scenarios

Each day follows a deterministic sequence that ensures consistent results when replaying scenarios:

```
┌─────────────────────────────────────────────────────────────────┐
│                     SIMULATION DAY CYCLE                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌──────────┐    ┌──────────┐    ┌──────────┐                 │
│   │   ①      │───▶│   ②      │───▶│   ③      │                 │
│   │ Complete │    │ Deliver  │    │ Demand   │                 │
│   │ Orders   │    │ Goods    │    │ Spawn    │                 │
│   └──────────┘    └──────────┘    └──────────┘                 │
│                                                                    │
│         ▲                                        │                │
│         │                    ┌──────────┐       ▼                │
│         └───────────────────│   ⑤      │◀───┌──────────┐        │
│                             │  Save    │    │   ④      │        │
│                             │ State    │    │ Produce  │        │
│                             └──────────┘    └──────────┘        │
│                                                                  │
│              [Event Log Appended After Each Step]                │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Why This Architecture?

The layered architecture (UI → API → Services → Data) emerges naturally from three requirements:
1. **API-first access**: Every UI action must be available programatically
2. **Testable business rules**: Simulation logic should not depend on framework code
3. **Swap-able storage**: JSON import/export requirement suggests data layer abstraction

This also enables us to build the web UI concurrently with API development, since they share the same service layer contracts.

---

## 3. Technology Stack

Our technology choices reflect current best practices for Python-based web applications with real-time interactivity.

| Component | Selection | Rationale |
|-----------|-----------|-----------|
| Backend Language | Python 3.11+ | Type hints, async/await, extensive ecosystem |
| Web Framework | FastAPI | Async-native, automatic OpenAPI, excellent validation |
| API Schema | Pydantic v2 | Same models used in backend and type hints |
| Database | SQLite 3.x (WAL mode) | Zero-config, ACID, file portability |
| ORM | SQLModel | Unifies Pydantic + SQLAlchemy patterns |
| Frontend | HTMX + Alpine.js | Server-driven HTML, minimal JavaScript |
| Styling | Tailwind CSS | Rapid prototyping, responsive utilities |
| Charts | Plotly.js | Interactive, works via CDN |
| Testing | pytest + httpx | Sync with FastAPI's test client patterns |
| Packaging | Docker Compose | Single-command deployment, dev/prod parity |

### 3.1 Key Decisions Explained

#### Frontend: HTMX over React/Vue vs Streamlit

We evaluated three approaches:

| Approach | Pros | Cons | Verdict |
|----------|------|------|---------|
| React/Vue SPA | Rich interactivity | Build complexity, routing, state sync | Rejected |
| Streamlit | Fastest to prototype | Monolithic, limited customization, session quirks | Rejected |
| HTMX + Templates | Standard HTML, incremental enhancement | Less flashy, server round-trips | **Selected** |

HTMX wins because:
- No separate frontend repo/build pipeline
- Forms, tables, and charts work as HTML elements
- Easy progressive enhancement later
- Easier code review for team members without frontend specialization

#### Database: SQLite over PostgreSQL/MongoDB

For this use case, SQLite meets all requirements:
- **ACID compliance**: Critical for order/inventory consistency
- **WAL mode**: Enables ~20 concurrent readers (our multi-user target)
- **File-based**: Directly supports the JSON import/export workflow
- **SQLModel compatibility**: Can swap to PostgreSQL later if needed

#### Simulation: SimPy vs Custom Loop

SimPy provides time-travel debugging, resource containers, and interrupt handling—overkill for our simple day-step model. We'll implement a custom synchronous loop instead, documenting why:

> "While SimPy excels at continuous-event simulations (machine breakdowns, queueing networks), our day-granularity model benefits from explicit, readable step functions. A custom implementation reduces dependency count and makes the simulation flow visible in code reviews."

---

## 4. Data Model

### 4.1 Domain Entities

The simulator tracks eight core entities. Relationships follow manufacturing domain conventions:

```
                        ┌─────────────┐
                        │  Product    │
                        │  (raw/finish)│
                        └──────┬──────┘
                               │
           ┌───────────────────┼───────────────────┐
           │                   │                   │
           ▼                   ▼                   ▼
    ┌───────────┐      ┌─────────────┐     ┌───────────┐
    │ Inventory │      │     BOM     │     │ Supplier  │
    │ (stock)   │      │ (recipe)    │     │(vendor info)│
    └───────────┘      └──────┬──────┘     └──────┬────┘
                              │                   │
           ┌──────────────────┘                   │
           │                                      │
           ▼                                      ▼
    ┌─────────────────┐                   ┌───────────────┐
    │ ManufacturingOD │                   │  PurchaseOrder│
    │ (customer ord)  │                   │ (replenishment)│
    └────────┬────────┘                   └───────┬───────┘
             │                                    │
             └──────────────┬─────────────────────┘
                            │
                            ▼
                     ┌──────────────┐
                     │    Event     │
                     │ (audit trail)│
                     └──────────────┘
```

### 4.2 Entity Definitions

**Product**
Represents either a raw material component or finished printer model. Distinguishing type allows queries like "show all suppliers for raw materials" or "calculate BOM cost for finished goods."

**BOM (Bill of Materials)**
Defines what components go into each product. Stored as separate rows (one per component) to support variable quantities and future extensibility (e.g., alternative components).

**Supplier**
A vendor offering a specific material at defined pricing and delivery terms. One supplier → one product simplifies purchasing UI (select supplier = select product).

**Inventory**
Current stock levels per product. The `reserved` field tracks materials allocated to released orders but not yet consumed—critical for accurate availability calculations.

**ManufacturingOrder**
Customer demand for finished printers. Status progression: `pending` (just spawned) → `released` (planner approved) → `in_progress` (production started) → `completed`. Cancellation allowed at any point.

**PurchaseOrder**
Replenishment request to a supplier. Status progression: `pending` → `partial` (some items delivered) → `delivered`. Can be cancelled before delivery.

**SimulationState**
Singleton row tracking current day number, production capacity, and pause state. Acts as the single source of truth for simulation progress.

**Event**
Append-only log capturing every state change. Used for undo functionality, historical charts, and scenario replay.

### 4.3 Database Schema

```sql
-- Products: Both raw materials and finished goods
CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    type TEXT CHECK(type IN ('raw', 'finished')) NOT NULL,
    assembly_time_hours REAL DEFAULT 0,
    description TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Bill of Materials: Recipe linking finished goods to components
CREATE TABLE bom (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_product_id INTEGER NOT NULL REFERENCES products(id),
    material_id INTEGER NOT NULL REFERENCES products(id),
    quantity REAL NOT NULL CHECK(quantity > 0),
    UNIQUE(finished_product_id, material_id)
);

-- Suppliers: Vendors offering specific materials
CREATE TABLE suppliers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id),
    unit_cost DECIMAL(10,2) NOT NULL,
    lead_time_days INTEGER NOT NULL CHECK(lead_time_days >= 0),
    min_order_qty INTEGER DEFAULT 1,
    active BOOLEAN DEFAULT 1
);

-- Inventory: Current stock per product
CREATE TABLE inventory (
    product_id INTEGER PRIMARY KEY REFERENCES products(id),
    quantity REAL NOT NULL DEFAULT 0,
    reserved REAL NOT NULL DEFAULT 0,
    last_updated TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Manufacturing Orders: Customer demand
CREATE TABLE manufacturing_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_date INTEGER NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    status TEXT CHECK(status IN ('pending', 'released', 'in_progress', 'completed', 'cancelled'))
        DEFAULT 'pending',
    released_date INTEGER,
    completed_date INTEGER,
    priority INTEGER DEFAULT 0
);

-- Purchase Orders: Replenishment requests
CREATE TABLE purchase_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    issue_date INTEGER NOT NULL,
    expected_delivery INTEGER NOT NULL,
    actual_delivery INTEGER,
    status TEXT CHECK(status IN ('pending', 'partial', 'delivered', 'cancelled'))
        DEFAULT 'pending',
    total_cost DECIMAL(10,2),
    notes TEXT
);

-- Event Log: Audit trail (append-only)
CREATE TABLE events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    sim_date INTEGER NOT NULL,
    category TEXT,
    entity_type TEXT,
    entity_id INTEGER,
    details JSON,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Simulation State: Single-row singleton
CREATE TABLE sim_state (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    current_day INTEGER NOT NULL DEFAULT 1,
    capacity_per_day INTEGER NOT NULL DEFAULT 10,
    is_paused BOOLEAN DEFAULT 0,
    last_saved TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Performance indexes
CREATE INDEX idx_mo_status ON manufacturing_orders(status);
CREATE INDEX idx_po_status ON purchase_orders(status);
CREATE INDEX idx_events_date ON events(sim_date);
```

---

## 5. API Design

The REST API exposes all system functionality. Each endpoint corresponds to a UI action or data query. Swagger documentation auto-generates from FastAPI route signatures.

### 5.1 API Structure

- Base URL: `/api/v1`
- Response format: JSON
- Auth: None (single-user/local deployment)
- Rate limiting: 100 requests/minute per IP (configurable)

### 5.2 Endpoint Catalog

#### Simulation Control

| Method | Path | Purpose | Triggers UI Action |
|--------|------|---------|-------------------|
| GET | `/simulation/state` | Fetch dashboard summary | Main page load |
| POST | `/simulation/advance` | Run next day cycle | "Advance Day" button |
| POST | `/simulation/reset` | Return to Day 1 | "Reset" confirmation |
| GET | `/simulation/config/demand` | Read demand settings | Settings panel |
| PUT | `/simulation/config/demand` | Update spawn rates | Settings save |

#### Master Data (Products, BOM, Suppliers)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/products` | List all products |
| POST | `/products` | Create product |
| DELETE | `/products/{id}` | Soft-delete product |
| GET | `/products/{id}/bom` | Get BOM for product |
| POST | `/products/{id}/bom` | Add BOM component |
| DELETE | `/bom/{id}` | Remove BOM component |
| GET | `/suppliers` | List active suppliers |
| POST | `/suppliers` | Register supplier |
| PUT | `/suppliers/{id}` | Update pricing/terms |

#### Operational Data (Inventory, Orders)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/inventory` | Stock levels with availability |
| POST | `/inventory/adjust` | Manual stock correction |
| GET | `/manufacturing-orders` | Filtered order list |
| POST | `/manufacturing-orders` | Create manual order |
| POST | `/manufacturing-orders/{id}/release` | Approve for production |
| POST | `/manufacturing-orders/{id}/cancel` | Cancel order |
| GET | `/purchase-orders` | PO status dashboard |
| POST | `/purchase-orders` | Issue purchase order |
| POST | `/purchase-orders/{id}/cancel` | Stop pending delivery |

#### Analytics & Persistence

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/events` | Historical event log |
| GET | `/events/stats` | Aggregated metrics |
| GET | `/export/full` | Download complete state |
| POST | `/import/full` | Restore from backup |

### 5.3 Request/Response Examples

Creating a purchase order:

```http
POST /api/v1/purchase-orders
Content-Type: application/json

{
  "supplier_id": 2,
  "quantity": 100,
  "notes": "Restock for Q2 surge"
}
```

```json
{
  "id": 17,
  "supplier_name": "Acme Components",
  "product_name": "kit_piezas",
  "quantity": 100,
  "issue_date": 15,
  "expected_delivery": 18,
  "actual_delivery": null,
  "status": "pending",
  "total_cost": 9000.00
}
```

---

## 6. User Interface

### 6.1 Design Principles

- **Information density**: Show maximum context in minimal space (production planners monitor many numbers simultaneously)
- **Action visibility**: Primary actions (release orders, place orders) always visible
- **Progressive disclosure**: Details expand on demand (BOM breakdowns, event history)
- **Status colors**: Universal indicators (green=OK, yellow=low, red=critical)

### 6.2 Layout Specification

```
┌────────────────────────────────────────────────────────────────────┐
│  🏭 3D Printer Production Simulator                                 │
├────────────────────────────────────────────────────────────────────┤
│  Day: ████ 15 ████  [⏸ Pause]  [▶ Advance Day]  [↺ Reset]          │
├──────────────────────┬─────────────────────────────────────────────┤
│ Pending Orders       │  Inventory                                  │
│ ┌──────────────────┐ │  ┌────────────────────────────────────────┐ │
│ │ ☐ #3 P3D-Classic │ │  │ Material         Stock Reserved Status │ │
│ │   Qty: 8         │ │  │ ├ kit_piezas    22    8      OK       │ │
│ │   [Release]      │ │  │ ├ pcb           15    0      LOW      │ │
│ │ ──────────────── │ │  │ └ extrusor       8    0      OK       │ │
│ │ ☐ #4 P3D-Pro     │ │  └────────────────────────────────────────┘ │
│ │   Qty: 5         │ │                                             │
│ │   [Release]      │ │  Shortages: pcb needs 5 more for release   │
│ └──────────────────┘ │                                             │
├──────────────────────┼─────────────────────────────────────────────┤
│ Purchasing           │  Production                                 │
│ ┌──────────────────┐ │  ┌────────────────────────────────────────┐ │
│ │ Supplier: [▼]    │ │  │ Capacity ████████░░ 8/10 slots used   │ │
│ │ Quantity: [__]   │ │  │                                        │ │
│ │ Unit: €90        │ │  │ In Progress:                           │ │
│ │ Lead Time: 3d    │ │  │ ├ MO-3: P3D-Classic x8 (Day 15-16)    │ │
│ │ Est: €9,000      │ │  │                                        │ │
│ │ [Issue Order]    │ │  │ Upcoming Deliveries:                   │ │
│ └──────────────────┘ │  │ ├ PO-12: 50 kits arriving Day 18       │ │
│                      │ │  └────────────────────────────────────────┘ │
├──────────────────────┴─────────────────────────────────────────────┤
│ 📊 Charts                                                          │
│ ┌──────────────────────────────┐  ┌──────────────────────────────┐ │
│ │ Inventory Over Time          │  │ Completions by Model         │ │
│ │ [Plotly Interactive Chart]   │  │ [Plotly Bar Chart]           │ │
│ └──────────────────────────────┘  └──────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────┤
│ 📜 Recent Events (Last 20)                                         │
│ D15 | PURCHASE_ARRIVED | 50 kits from Acme Components             │
│ D15 | PRODUCTION_STARTED | MO-3: P3D-Classic x8                   │
│ D14 | ORDER_CREATED | 5x P3D-Pro generated                       │
└────────────────────────────────────────────────────────────────────┘
```

### 6.3 Component Behavior

**Pending Orders Panel**
- Click row expands BOM checklist
- "Release" button greyed out if shortages exist
- Bulk "Release All Available" option when multiple orders ready

**Inventory Panel**
- Color-coded status: Green (≥7 days supply), Yellow (2-7 days), Red (<2 days)
- Click shows reservation breakdown (which orders hold stock)

**Purchasing Panel**
- Supplier dropdown filters to suppliers of selected material
- Real-time cost calculation as quantity changes
- Warn if minimum order quantity exceeded

**Production Panel**
- Visual capacity bar shows slots filled vs available
- Click in-progress order shows remaining assembly hours

---

## 7. Business Logic

### 7.1 Demand Generation Algorithm

New orders spawn each day using configurable Poisson distribution:

```python
def generate_daily_demand(day: int, config: DemandConfig) -> List[ManufacturingOrder]:
    """
    Generate random manufacturing orders based on configured distribution.
    Uses Poisson for order count, normal for quantities (bounded positive).
    """
    if not config.enabled:
        return []

    num_orders = max(0, np.random.poisson(config.mean_orders_per_day))
    orders = []

    finished_products = get_finished_products()
    for _ in range(num_orders):
        product = random.choice(finished_products)
        qty = max(1, int(np.random.normal(5, 2)))  # Mean 5, std dev 2

        orders.append(ManufacturingOrder(
            created_date=day,
            product_id=product.id,
            quantity=qty,
            status='pending'
        ))

    return orders
```

**Design decision**: Configurable parameters allow instructors to tune difficulty. High variance creates unpredictable rushes; low variance enables steady planning practice.

### 7.2 Production Queue Processing

Orders start production when three conditions met: released, materials available, capacity free.

```python
def process_production_queue(current_day: int, capacity: int) -> List[ManufacturingOrder]:
    """
    Fill available capacity with released orders that have materials.
    FIFO ordering with priority override.
    Returns list of orders moved to in_progress.
    """
    available_capacity = capacity
    started = []

    # Get released orders sorted by priority then creation date
    released = db.query(ManufacturingOrder)\
        .filter(status='released')\
        .order_by(desc('priority'), 'created_date')\
        .all()

    for order in released:
        if available_capacity <= 0:
            break

        bom = get_bom(order.product_id)
        available = get_available_inventory(bom)

        if available >= order.quantity:
            allocate_materials(order)
            order.status = 'in_progress'
            order.start_date = current_day
            started.append(order)
            available_capacity -= 1

    return started
```

**Design decision**: Immediate material allocation (not just reservation) prevents other orders from starving. If an order gets stuck mid-production due to another order consuming materials, that's a strategic lesson for the player.

### 7.3 Shortage Handling

Released orders cannot "fail"—they queue until materials arrive. This design avoids frustrating players with lost orders; instead, they see clear feedback about what's blocking progress.

Alternative considered: Auto-cancel orders after N days blocked. Rejected because it adds complexity without meaningful gameplay improvement.

---

## 8. Event System

### 8.1 Event Categories

Every state transition emits an event for auditing and visualization:

| Category | Events |
|----------|--------|
| **simulation** | DAY_STARTED, DAY_COMPLETED, RESET |
| **demand** | ORDER_CREATED, ORDER_CANCELLED |
| **production** | PRODUCTION_STARTED, PRODUCTION_COMPLETED, MATERIALS_CONSUMED |
| **inventory** | MATERIAL_RESERVED, MATERIAL_RELEASED, STOCK_ADJUSTED |
| **purchasing** | PURCHASE_ORDERED, PURCHASE_DELIVERED, PURCHASE_CANCELLED |

### 8.2 Event Structure

```json
{
  "id": 142,
  "event_type": "PRODUCTION_COMPLETED",
  "sim_date": 15,
  "category": "production",
  "entity_type": "manufacturing_order",
  "entity_id": 7,
  "details": {
    "order_id": 7,
    "product": "P3D-Classic",
    "quantity": 8,
    "materials_consumed": {
      "kit_piezas": 8,
      "pcb": 8,
      "extrusor": 8
    },
    "duration_days": 2
  }
}
```

Events are immutable once written. Correction flows (e.g., inventory adjustment) create new compensating events rather than modifying history.

---

## 9. Non-Functional Requirements

### 9.1 Performance Targets

| Metric | Target | Measurement |
|--------|--------|-------------|
| API response time | < 100ms p95 | Load testing with 100 concurrent requests |
| Page load | < 2s | First Contentful Paint on DSL connection |
| Simulated years | 1000+ days | No degradation in query speed |
| Concurrent users | 20 | SQLite WAL mode lock contention tests |

### 9.2 Compatibility Matrix

| Platform | Browser Support | Notes |
|----------|-----------------|-------|
| Windows 10/11 | Chrome, Edge, Firefox | Full support |
| macOS 12+ | Safari, Chrome, Firefox | Full support |
| Ubuntu 22.04+ | All modern browsers | Full support |
| Docker | Linux, Windows, Mac | `docker-compose up` |

### 9.3 Error Handling Strategy

All errors follow RFC 7807 Problem Details format:

```json
{
  "type": "https://api.example.com/errors/insufficient-stock",
  "title": "Insufficient stock for order release",
  "status": 422,
  "detail": "Order #7 requires 8 pcs of 'pcb' but only 3 available",
  "instance": "/manufacturing-orders/7/release"
}
```

---

## 10. Development Roadmap

### 10.1 Phase 1: Kickoff Session (2 Hours)

**Goal**: Working skeleton everyone can extend

| Task | Owner | Output |
|------|-------|--------|
| GitHub repo + collaborators | Team lead | Repo link, invite sent |
| CLAUDE.md + PRD.md | Tech lead | Docs reviewed and approved |
| Project structure | Backend dev | `src/`, `tests/`, `.gitignore` |
| Dependencies | Backend dev | `requirements.txt` committed |
| Docker skeleton | DevOps | `docker-compose.yml` runs empty FastAPI |
| GitHub Issues | Scrum master | Milestones as issues, assigned |

**Exit criteria**: `docker-compose up` shows Swagger docs at localhost:8000/docs

### 10.2 Phase 2: Foundation (Week 1)

**Milestone M1 - Infrastructure**
- [ ] Database schema migration scripts
- [ ] SQLModel models for Products, Suppliers
- [ ] Basic CRUD endpoints (test via Swagger)
- [ ] CI pipeline runs tests on push
- [ ] Seed data script (sample products, BOM, suppliers)

**Acceptance**: Can create/read/update/delete products via API

### 10.3 Phase 3: Core Simulation (Week 2)

**Milestone M2 - Engine**
- [ ] SimulationState singleton pattern
- [ ] Daily cycle function (5 steps implemented)
- [ ] Event logger service
- [ ] Demand generation with configurable params
- [ ] `POST /simulation/advance` endpoint

**Acceptance**: Advancing days spawns orders, logs events, updates state

### 10.4 Phase 4: Order Lifecycle (Week 3)

**Milestone M3 - Manufacturing Orders**
- [ ] BOM calculation service
- [ ] Inventory availability checker
- [ ] Order release flow with shortage detection
- [ ] Production queue processor
- [ ] Material consumption on completion

**Acceptance**: Can release orders, see them produce, materials deduct correctly

### 10.5 Phase 5: Purchasing (Week 3)

**Milestone M4 - Supply Chain**
- [ ] Purchase order creation UI
- [ ] Lead time calculation (issue_date + lead_time_days)
- [ ] Delivery processing (inventory + quantity)
- [ ] Cost tracking and reporting

**Acceptance**: Can order materials, they arrive on schedule, inventory updates

### 10.6 Phase 6: Dashboard (Week 3-4)

**Milestone M5 - Frontend**
- [ ] HTMX templates for each panel
- [ ] Form submissions via HTMX swaps
- [ ] Alert/toast notifications for errors
- [ ] Responsive breakpoints (tablet/mobile)

**Acceptance**: Complete UI usable without direct API calls

### 10.7 Phase 7: Analytics (Week 4)

**Milestone M6 - Visualization**
- [ ] Plotly integration (two charts minimum)
- [ ] Date range filters
- [ ] KPI calculations (fill rate, inventory turns)

**Acceptance**: Charts update dynamically as days advance

### 10.8 Phase 8: Persistence (Week 4)

**Milestone M7 - Import/Export**
- [ ] Full state export as JSON
- [ ] Import validation and conflict resolution
- [ ] Round-trip testing (export → import preserves state)

**Acceptance**: Can save scenario, reload later exactly as left

### 10.9 Phase 9: Polish (Week 5)

**Milestone M8 - Quality**
- [ ] Integration tests for all endpoints (>80% coverage)
- [ ] E2E tests with Playwright (critical user journeys)
- [ ] Security audit (OWASP Top 10 checklist)
- [ ] Accessibility scan (WCAG 2.1 AA targets)
- [ ] Documentation completeness

**Acceptance**: All green lights on CI, Lighthouse score >90

### 10.10 Phase 10: Launch Prep (Week 5)

**Milestone M9 - Release**
- [ ] Code review sign-off
- [ ] Demo scenario preparation
- [ ] Deployment to staging environment
- [ ] UAT with sample users
- [ ] Bug fixes prioritized

**Acceptance**: Demo-ready, stakeholders approve

---

## 11. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| SimPy learning curve delays Week 2 | Medium | Medium | Prototype custom loop first; document why SimPy rejected |
| SQLite locking under concurrent writes | Low | Medium | Monitor during testing; have PostgreSQL migration script ready |
| UI feels cluttered with four panels | Medium | Low | Mobile-first design forces simplicity; collapsible panels optional |
| Scope creep on analytics features | High | Low | Strict MVP definition; parking lot for Nice-to-Haves |
| Team member unavailable during Week 3 | Medium | Medium | Cross-training sessions Week 1-2; pair programming |

---

## 12. Appendix

### 12.1 Glossary

| Term | Definition |
|------|------------|
| BOM | Bill of Materials—the component list for assembling a product |
| MO | Manufacturing Order—customer demand for finished goods |
| PO | Purchase Order—replenishment request to supplier |
| WAL | Write-Ahead Logging—SQLite durability mode enabling concurrency |
| OEE | Overall Equipment Effectiveness—production efficiency metric |
| SLA | Service Level Agreement—in this context, fill rate target |

### 12.2 Sample Initial Configuration

See `docs/sample-seed.json` for starter data matching spec example:
- Two printer models (P3D-Classic, P3D-Pro)
- Five raw materials with BOM relationships
- Three suppliers with varying lead times and pricing
- Starting inventory positioned for ~10 days production

### 12.3 References

- FastAPI documentation: https://fastapi.tiangolo.com/
- HTMX reference: https://htmx.org/
- SQLModel tutorial: https://sqlmodel.tiangolo.com/
- SQLite WAL mode guide: https://www.sqlite.org/wal.html

---

## Document Approval

| Name | Role | Date | Approval |
|------|------|------|----------|
| TBD | Product Owner | | |
| TBD | Technical Lead | | |
| TBD | Stakeholder Rep | | |

*Changes after approval require version bump and re-signoff.*
