# SmartPromo – Promotion and Pricing Engine

**A Deterministic Best-Price Promotion Engine with Rule Versioning, Redemption Control, and Refund Allocation**

## 1. Project Overview

SmartPromo is a promotion and pricing engine designed to calculate the lowest valid cart price when multiple promotional offers are available.

In real-world commerce systems, promotions may overlap, compete for the same cart items, or have different eligibility conditions. Applying discounts independently can result in incorrect pricing, duplicated benefits, or inconsistent checkout totals.

SmartPromo addresses this challenge through a deterministic promotion evaluation and optimization pipeline. It generates eligible promotion candidates, enforces item-level usage restrictions and promotion exclusivity, and selects the valid combination that produces the lowest final cart total.

The system also supports versioned promotion rules, historical quote replay, concurrent redemption protection, and exact discount allocation for partial refunds.

## 2. Problem Statement

The objective is to build a pricing engine that:

- Supports multiple promotion types.
- Selects the best valid combination of promotions.
- Prevents the same cart unit from being consumed by incompatible promotions.
- Enforces promotion priorities and exclusivity groups.
- Produces deterministic pricing results.
- Records why promotions were applied or rejected.
- Supports atomic promotion-rule publishing.
- Preserves historical pricing decisions.
- Handles concurrent redemption attempts safely.
- Allocates discounts accurately across order lines for refunds.

## 3. Key Features

### Promotion Types

| Promotion | Description |
|---|---|
| Percentage Discount | Applies a percentage reduction to eligible items. |
| Fixed Discount | Applies a fixed monetary discount. |
| Buy X Get Y | Provides eligible free units based on purchase quantity. |
| Bundle Pricing | Applies a configured price to a qualifying product bundle. |
| Order Threshold | Applies a discount when the order reaches a specified spend threshold. |
| Nth Visit | Applies an offer based on a customer's monthly visit count. |
| Once per 30 Days | Restricts repeated redemption by the same customer. |

### Best-Price Optimization

- Generates eligible promotion candidates.
- Evaluates overlapping promotion combinations.
- Enforces cart-unit exclusivity.
- Considers promotion priorities and exclusivity groups.
- Selects the lowest valid final cart price.
- Uses deterministic tie-breaking for repeatable results.

### Rule Versioning and Historical Replay

- Maintains versioned promotion rule sets.
- Publishes new rule sets atomically.
- Associates quotes with their original rule-set version.
- Stores rule and cart snapshots for historical reference.
- Supports replay of previously generated quotes.

### Redemption Protection

- Uses PostgreSQL transaction-level advisory locks for concurrent redemption protection.
- Checks the customer's previous redemption history.
- Prevents multiple successful redemptions of the same restricted promotion within the 30-day window.

### Refund Allocation

- Allocates order discounts across individual quote lines.
- Uses deterministic remainder handling to preserve exact totals.
- Supports partial refund calculations.
- Ensures allocated discounts reconcile with the original discount amount.

### Promotion Traceability

Each pricing evaluation records promotion decisions, including:

- Applied promotions.
- Rejected promotions.
- Rejection reasons.
- Promotion savings.
- Relevant evaluation details.

## 4. Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI |
| Data Validation | Pydantic |
| ORM | SQLAlchemy |
| Database | PostgreSQL |
| Database Driver | psycopg2-binary |
| Testing | Pytest |
| Frontend | Next.js / TypeScript |
| Database Hosting | Neon PostgreSQL |

## 5. System Architecture

The application follows a modular architecture.

```text
                     Client / Frontend
                           |
                           v
                     FastAPI Application
                           |
              +------------+------------+
              |            |            |
              v            v            v
          Quote API     Rules API    Refund API
              |            |            |
              v            v            v
         Quote Service  Rule Version  Refund Service
              |
              v
       Promotion Evaluator
              |
              v
       Candidate Generation
              |
              v
        Pricing Optimizer
              |
              v
        Discount Allocator
              |
              v
        Promotion Tracing
              |
              v
        PostgreSQL Database
```

### Main Backend Modules

| Module | Responsibility |
|---|---|
| `app/main.py` | FastAPI application and API endpoints. |
| `app/algorithms/pricing_engine.py` | Promotion optimization and candidate selection. |
| `app/services/promotion_evaluator.py` | Promotion eligibility and candidate generation. |
| `app/services/eligibility.py` | Visit-based and redemption eligibility checks. |
| `app/services/quote_service.py` | Quote creation, pricing execution, persistence, and replay. |
| `app/services/discount_allocator.py` | Exact discount distribution across quote lines. |
| `app/services/refund_service.py` | Partial refund calculations. |
| `app/models/models.py` | Database models and relationships. |
| `app/core/database.py` | Database connection and session management. |

## 6. Pricing and Optimization Workflow

The pricing process follows these steps:

1. Receive the customer ID and shopping cart.
2. Retrieve the active promotion rule set.
3. Prepare cart items and identify individual units.
4. Calculate the original cart subtotal.
5. Evaluate applicable promotion rules.
6. Generate valid promotion candidates.
7. Apply item-level usage restrictions and exclusivity constraints.
8. Run the optimization algorithm to identify the best valid promotion combination.
9. Calculate the final discount and total.
10. Allocate discounts across quote lines.
11. Store the quote, rule snapshot, and promotion decision traces.
12. Apply restricted redemption checks before committing the transaction.

The optimization objective is:

**Minimize Final Cart Total**

Subject to:

- Promotion eligibility requirements.
- Cart-unit usage restrictions.
- Promotion exclusivity constraints.
- Customer redemption restrictions.
- Configured promotion conditions.

All monetary values are represented in integer minor units to avoid floating-point rounding errors.

## 7. API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/quotes` | Creates a pricing quote. |
| GET | `/quotes/{quote_id}` | Retrieves quote details and promotion traces. |
| GET | `/quotes/{quote_id}/replay` | Replays a historical quote. |
| POST | `/quotes/{quote_id}/refund/{line_id}` | Calculates a partial refund preview. |
| POST | `/rules/publish` | Publishes a new promotion rule-set version. |

### API Documentation

After starting the backend, access the interactive Swagger documentation:

`http://127.0.0.1:8000/docs`

## 8. Database Design

The application uses PostgreSQL with SQLAlchemy models.

| Entity | Purpose |
|---|---|
| Product | Stores product information and pricing. |
| RuleSetVersion | Maintains promotion rule-set versions. |
| PromotionRule | Stores promotion configurations and priorities. |
| Quote | Stores generated quotes and historical snapshots. |
| QuoteLine | Stores individual cart-line pricing and discounts. |
| PromotionTrace | Records applied and rejected promotion decisions. |
| Redemption | Tracks customer promotion redemptions. |
| CustomerVisit | Maintains customer visit history. |

The database maintains relationships between quotes, rule versions, promotion rules, quote lines, traces, and redemption records.

## 9. Installation and Setup

### Prerequisites

- Python 3.11 or compatible version.
- PostgreSQL database or Neon PostgreSQL account.
- Node.js and npm if running the frontend.
- Git (optional).

### Step 1: Clone or Extract the Project

Open a terminal in the project directory.

### Step 2: Create a Python Virtual Environment

```powershell
cd backend

python -m venv venv

.\venv\Scripts\Activate.ps1
```

### Step 3: Install Backend Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Database Connection

Create a local environment file using the database connection variable expected by the application.

Configure the PostgreSQL connection string using your own database credentials.

**Important:** Never commit database credentials or upload environment files containing secrets.

### Step 5: Initialize Database Tables

```powershell
python create_tables.py
```

### Step 6: Start the Backend

```powershell
uvicorn app.main:app --reload
```

The backend should be available at:

`http://127.0.0.1:8000`

Swagger API documentation:

`http://127.0.0.1:8000/docs`

## 10. Testing and Validation

The project includes a Pytest-based test suite covering pricing correctness, promotion eligibility, deterministic execution, redemption concurrency, quote replay, and refund allocation.

### Run the Complete Test Suite

From the backend directory:

```powershell
python -m pytest -q
```

**Latest confirmed development test result: 73 tests passed.**

This result is from the successful full-suite run after the pricing optimizer update. Run the command again before packaging to reproduce it.

### Test Coverage Areas

| Test File | Validation |
|---|---|
| `test_golden_carts.py` | Golden cart and adversarial pricing scenarios. |
| `test_determinism.py` | Deterministic pricing behavior. |
| `test_deterministic_runs.py` | Repeated deterministic execution. |
| `test_pricing_engine.py` | Pricing optimization correctness. |
| `test_promotion_evaluator.py` | Promotion candidate generation. |
| `test_eligibility.py` | Customer eligibility conditions. |
| `test_discount_allocator.py` | Exact discount allocation. |
| `test_quote_service.py` | Quote creation and pricing service. |
| `test_redemption_concurrency.py` | Concurrent redemption protection. |
| `test_refund_service.py` | Partial refund calculations. |
| `test_replay_200_quotes.py` | Historical quote replay validation. |
| `test_rule_publish_during_load.py` | Rule publishing under load. |
| `test_performance.py` | Pricing performance checks. |

The development test suite has also been used to validate 1,000 deterministic pricing runs and historical quote replay scenarios.

## 11. Performance Considerations

Performance is important for a pricing engine operating during checkout.

The implementation uses:

- Candidate generation to separate promotion evaluation from optimization.
- Integer-based monetary calculations.
- Deterministic optimization strategies.
- Database indexing for relevant query paths.
- Transaction-level advisory locks for restricted redemptions.

### Performance Test Scope

The automated performance test exercises the pricing optimizer with 500 generated promotion candidates and a 30-unit cart. It performs warm-up iterations followed by measured runs and checks deterministic savings and the P95 execution-time target.

**Latest development status:** The performance test passed after the optimizer update. The earlier recorded P95 value of 88.019 ms belonged to the pre-update implementation and is no longer representative. The earlier 23.356 ms optimizer benchmark was also measured against a previous implementation, so it is intentionally not presented as the current result.

The performance test is an optimizer-level benchmark. It does not establish end-to-end API latency or prove the full production workload target of 200 requests per second. Database, network, deployment, and concurrent API overhead require a separate load test.

Record the exact P95 printed by the final successful performance run when preparing the submission.

## 12. Design Decisions and Trade-offs

### Deterministic Pricing

Repeatable pricing results are important for checkout consistency, debugging, and historical verification.

The engine uses deterministic optimization and tie-breaking rather than relying on arbitrary promotion ordering.

### Integer Monetary Representation

All prices and discounts are stored in integer minor units. This avoids floating-point precision issues during discount calculations.

### Historical Snapshots

Quotes retain cart and promotion-rule snapshots so historical pricing decisions can be evaluated against the original inputs and rule configuration.

### Atomic Rule Publishing

Promotion rule publishing uses a database transaction and PostgreSQL advisory locking to coordinate publication.

### Concurrent Redemption Protection

Transaction-level advisory locks serialize competing redemption attempts for the same customer and promotion.

### Exact Refund Allocation

Discounts are distributed across quote lines with deterministic remainder handling so the sum of allocations matches the original discount.

## 13. Assumptions and Limitations

- PostgreSQL is required for the advisory-lock-based redemption implementation.
- The current refund endpoint calculates a refund preview; it does not initiate an external payment refund.
- Historical replay depends on the stored cart and rule snapshots.
- Performance measurements must be interpreted according to their benchmark scope.
- End-to-end performance under the target production workload requires separate load testing.
- The application is a promotion and pricing engine prototype and does not itself provide payment processing.

## 14. Project Structure

```text
SmartPromo/
│
├── backend/
│   ├── app/
│   │   ├── algorithms/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   │
│   ├── tests/
│   ├── requirements.txt
│   ├── create_tables.py
│   └── quote_integration_check.py
│
├── database/
├── docs/
├── frontend/
├── harness/
├── package.json
├── package-lock.json
├── .gitignore
└── README.md
```

## 15. Submission Summary

SmartPromo demonstrates a modular approach to promotion evaluation and best-price optimization.

The implementation focuses on pricing correctness, deterministic outcomes, promotion exclusivity, rule versioning, historical replay, concurrent redemption protection, and exact refund allocation.

The project includes a modular FastAPI backend, PostgreSQL persistence, automated tests, and supporting frontend project files.

**Prepared for: Aptos P3 Take-Home Assignment**

**Project: SmartPromo – Promotion and Pricing Engine**