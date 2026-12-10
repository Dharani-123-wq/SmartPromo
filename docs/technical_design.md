# SMARTPROMO
## Technical Design Document

**Project:** Promotion and Pricing Engine with Best-Price Optimization  
**Assignment:** Aptos P3 Take-Home  
**Technology Stack:** Python · FastAPI · PostgreSQL · SQLAlchemy  
**Submitted by:** Dharani R  
**Date:** December 2026

---

## 1. Design Objective

SmartPromo is a promotion and pricing engine designed to identify the lowest valid price for a customer's shopping cart when multiple promotional offers are available.

Applying promotions independently can result in conflicting discounts, invalid combinations, or unnecessarily high checkout prices. SmartPromo addresses this by treating promotion selection as a constrained optimization problem.

The system evaluates eligible promotions, identifies conflicts, and selects the best valid combination while maintaining deterministic pricing, historical traceability, and safe concurrent redemption.

## 2. System Architecture and Pricing Flow

The architecture separates API handling, promotion evaluation, optimization, discount allocation, and database persistence. This modular design makes the pricing logic easier to maintain and test.

### Figure 1. SmartPromo Pricing Engine Architecture

```mermaid
flowchart TD
    A(["🛒 Customer Cart"]) --> B["🌐 FastAPI Quote Endpoint"]
    B --> C["📦 Cart Preparation<br/>Unique Unit Identification"]
    C --> D[("🗄️ Load Active Rule Set<br/>Customer Visit History")]
    D --> E["⚙️ Promotion Evaluator"]
    E --> F["📋 Eligible Promotion Candidates"]
    F --> G["🧠 Pricing Optimizer"]

    G --> H{"Best Valid<br/>Combination?"}

    H -->|"Yes"| I["💰 Calculate Maximum Savings"]
    H -->|"No"| J["Standard Pricing"]

    I --> K["📊 Discount Allocation"]
    J --> K

    K --> L["📝 Promotion Decision Traces"]
    L --> M[("💾 Persist Quote<br/>Rule & Cart Snapshots")]
    M --> N(["✅ Final Quote Response"])

    classDef input fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A,stroke-width:2px
    classDef api fill:#CCFBF1,stroke:#0F766E,color:#134E4A,stroke-width:2px
    classDef process fill:#FEF3C7,stroke:#D97706,color:#78350F,stroke-width:2px
    classDef engine fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95,stroke-width:2px
    classDef decision fill:#FCE7F3,stroke:#DB2777,color:#831843,stroke-width:2px
    classDef storage fill:#CFFAFE,stroke:#0891B2,color:#164E63,stroke-width:2px
    classDef output fill:#DCFCE7,stroke:#16A34A,color:#14532D,stroke-width:2px

    class A input
    class B api
    class C,I,J,K,L process
    class D,M storage
    class E,F,G engine
    class H decision
    class N output

    linkStyle default stroke:#64748B,stroke-width:2px
```

### Pricing Workflow

1. The customer submits a cart through the FastAPI quote endpoint.
2. Cart preparation assigns unique identifiers to individual units.
3. The engine loads the active promotion rules and customer visit information.
4. The promotion evaluator generates eligible candidates.
5. The pricing optimizer selects the best valid combination.
6. Discounts are allocated across quote lines.
7. Promotion decisions and quote snapshots are persisted.
8. The API returns the final pricing result.

The evaluator supports percentage discounts, fixed discounts, Buy X Get Y, bundle pricing, order-level thresholds, and visit-based promotions.

The optimizer uses weighted matching for single-unit candidates and branch-and-bound for combinations involving multiple units. Promotion priorities and exclusivity constraints are considered during selection.

## 3. Rule Versioning and Concurrency Control

A pricing decision must remain reproducible even when promotion rules change later. SmartPromo associates each quote with its original rule-set version and preserves the relevant cart and rule snapshots.

### Figure 2. Rule Publication and Concurrent Redemption Architecture

```mermaid
flowchart TB

    subgraph P["🟣 RULE PUBLICATION WORKFLOW"]
        direction LR

        P1["📋 New Rule Set"]
        P2["🔐 Acquire Publication Lock"]
        P3["🗄️ Create Version<br/>Insert Promotion Rules"]
        P4["✅ Commit Transaction"]
        P5["🚀 New Version Active"]

        P1 --> P2 --> P3 --> P4 --> P5
    end

    subgraph R["🔵 RESTRICTED PROMOTION REDEMPTION"]
        direction LR

        R1["🎟️ Select Restricted Offer"]
        R2["🔐 Customer–Rule Advisory Lock"]
        R3["🔎 Check 30-Day Redemption History"]
        R4{"Already<br/>Redeemed?"}
        R5["❌ Reject Promotion<br/>Recalculate Quote"]
        R6["💾 Insert Redemption"]
        R7["✅ Commit Transaction"]

        R1 --> R2 --> R3 --> R4
        R4 -->|"Yes"| R5
        R4 -->|"No"| R6 --> R7
    end

    subgraph H["🟢 HISTORICAL QUOTE REPLAY"]
        direction LR

        H1["📄 Stored Quote"]
        H2["📦 Original Cart Snapshot"]
        H3["📚 Original Rule Snapshot"]
        H4["🔄 Recalculate Original Pricing"]
        H5["✅ Reproduced Result"]

        H1 --> H2
        H1 --> H3
        H2 --> H4
        H3 --> H4
        H4 --> H5
    end

    classDef start fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A,stroke-width:2px
    classDef lock fill:#FEF3C7,stroke:#D97706,color:#78350F,stroke-width:2px
    classDef database fill:#CFFAFE,stroke:#0891B2,color:#164E63,stroke-width:2px
    classDef success fill:#DCFCE7,stroke:#16A34A,color:#14532D,stroke-width:2px
    classDef decision fill:#FCE7F3,stroke:#DB2777,color:#831843,stroke-width:2px
    classDef reject fill:#FEE2E2,stroke:#DC2626,color:#7F1D1D,stroke-width:2px
    classDef replay fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95,stroke-width:2px

    class P1,R1 start
    class P2,R2 lock
    class P3,P4,R3,R6,H1,H2,H3 database
    class P5,R7,H5 success
    class R4 decision
    class R5 reject
    class H4 replay

    linkStyle default stroke:#64748B,stroke-width:2px
```

### Rule Publication

Rule publishing uses a PostgreSQL transaction-level advisory lock. The previous active version is deactivated, and the new version and its promotion rules are inserted within a database transaction.

The transaction ensures that the new rule set is published atomically rather than exposing a partially updated configuration.

### Restricted Redemption

For once-per-30-days promotions, the engine acquires a transaction-level advisory lock based on the customer and promotion identifiers.

It checks the redemption history before inserting a new redemption. Concurrent requests for the same customer and promotion are serialized, preventing multiple successful redemptions within the restricted period.

### Historical Quote Replay

Each quote preserves its original rule-set version, cart snapshot, and rule snapshot. Replay uses the stored information instead of the currently active rules.

This allows previous pricing decisions to be reproduced and investigated after subsequent rule updates.

## 4. Discount Allocation and Refund Handling

Order-level discounts are distributed across individual quote lines so that partial refunds can use the original discount allocation.

SmartPromo uses integer minor units for monetary calculations to avoid floating-point precision errors.

The allocation mechanism:

- Distributes discounts proportionally across quote lines.
- Handles rounding remainders deterministically.
- Stores the allocated discount for each line.
- Calculates partial refunds using the original line allocation and returned quantity.

**Allocation invariant:**

The sum of all line-level discount allocations must equal the original quote discount.

The current refund endpoint calculates a refund preview; it does not execute an external payment refund.

## 5. Design Decisions and Trade-offs

| Design Decision | Reason | Trade-off |
|---|---|---|
| Integer minor-unit pricing | Prevents floating-point errors | Requires consistent unit conversion |
| Candidate-based evaluation | Separates eligibility from optimization | Candidate generation must be accurate |
| Matching and branch-and-bound | Handles different promotion conflict patterns | Complex combinations can increase computation |
| Versioned rule snapshots | Enables historical replay | Requires additional storage |
| PostgreSQL advisory locks | Protects concurrent operations | PostgreSQL-specific implementation |
| Deterministic discount allocation | Supports accurate refund calculations | Requires remainder handling |

## 6. Testing and Performance Validation

The development test suite has successfully reported **73 passing tests** in the latest confirmed full-suite run.

Validation covers:

- Golden cart scenarios and adversarial promotion combinations.
- Deterministic pricing runs.
- Promotion eligibility and evaluation.
- Quote creation and historical replay.
- Concurrent redemption protection.
- Rule publishing during concurrent activity.
- Discount allocation and partial refund calculations.

### Optimizer Benchmark

The optimizer has a dedicated performance test covering generated promotion candidates and cart units.

The latest performance test passed after the optimizer update. The earlier recorded P95 value of 23.356 ms belongs to a previous implementation and is not presented as the latest benchmark.

These measurements represent optimizer execution only. They do not establish that the complete API meets the target of P95 below 50 ms at 200 requests per second. End-to-end database and API load testing must be evaluated separately.

## 7. Limitations and Future Improvements

1. **End-to-end performance validation:** Although the pricing optimizer has passed its performance test, complete API performance should be evaluated with 30-line carts, 500 active promotion rules, and a sustained workload of 200 requests per second.

2. **Payment integration:** The current refund endpoint calculates refund previews but does not execute actual payment refunds. Integration with a payment provider would enable end-to-end refund processing.

3. **Monitoring and observability:** Additional production monitoring could track quote latency, optimizer execution time, database query performance, and advisory-lock contention.

4. **Scalability:** Future improvements could include caching frequently accessed product and promotion data, optimizing database access patterns, and horizontal API scaling.

## 8. Design Summary

SmartPromo combines promotion evaluation, constrained optimization, transactional rule management, historical replay, and deterministic discount allocation in a modular pricing architecture.

Its primary objective is to calculate the lowest valid customer price while preserving pricing consistency, preventing conflicting promotion usage, and maintaining traceable decisions throughout the quote lifecycle.

The implementation demonstrates a structured approach to promotion management, pricing correctness, concurrency control, and refund allocation.

---

**Prepared by:** Dharani R  
**Prepared for:** Aptos P3 Take-Home Assignment  
**Project:** SmartPromo – Promotion and Pricing Engine
