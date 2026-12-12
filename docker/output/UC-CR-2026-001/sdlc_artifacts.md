# SDLC Artefacts
## UC-CR-2026-001 · Credit Exposure Consolidation — S&P Global Integration

**Generated:** 2026-03-24 | **Status:** Approved for Production | **Version:** 1.2

---

## 1. Data Contract

### Contract Parties
| Role | Name | Business Unit |
|---|---|---|
| Data Producer | S&P Global (External) | — |
| Data Producer | Core Banking Platform Team | Technology |
| Data Consumer | Credit Risk Analytics | Risk Management |
| Data Consumer | Finance Regulatory Reporting | Finance |

### SLA Agreement
| Metric | Target | Breach Action |
|---|---|---|
| Gold table availability | 07:30 UTC daily | P1 incident, escalate to CRO |
| Data freshness | < 26 hours | Stale flag, notify consumers |
| DQ pass rate | ≥ 98.5% | P2 incident, root cause in 4h |
| Schema change notice | 10 business days | Breaking change freeze |
| P99 LEI lookup latency | < 500ms | SRE review |

### Data Contract v1.2 — Key Terms
- Consumers must not read Bronze tables directly; Silver and Gold only
- `counterparty_name` is never stored in Gold; use `cpty_token` with Vault lookup
- Schema changes to Gold require approval from Finance Regulatory Reporting and Credit Risk Analytics
- Historical grades (SCD2) must be preserved for minimum 7 years (regulatory retention)

---

## 2. Lineage Summary

```
S&P Global RatingsXpert
  └─ [SFTP batch, 06:00 UTC] ──► bronze.sp_ratings_raw
                                      │
Core Banking System                   │ Credit Grade Mapping
  └─ [JDBC, real-time] ──────────►   │ (AAA→1 … D→10)
                                      │
CRM                                   │ Counterparty ID Harmonisation
  └─ [REST API, hourly] ─────────►   │ (LEI → CPTY_ID + CRM_ACCOUNT_ID)
                                      │
                             silver.credit_exposure_silver
                                      │
                                      │ Net Exposure Calculation
                                      │ (gross - collateral × haircut)
                                      │
                                      │ PII Tokenisation
                                      │ (name → cpty_token, AES-256)
                                      │
                             gold.credit_exposure_gold ──► Daily Credit Risk Dashboard
                                      │                ──► Credit Portfolio Outlook
                                      │
                             gold.regulatory_capital_staging ──► Regulatory Capital Report
```

---

## 3. Change Log

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 2026-02-15 | Data Architecture | Initial design approved |
| 1.1 | 2026-03-01 | Quality Engineering | Added DQ-005 freshness rule |
| 1.2 | 2026-03-24 | NiData Pipeline | SCD2 for grade history, PII tokenisation |

---

## 4. Governance Decisions

### PII Classification
- `counterparty_name`: **PII (Indirect)** — legal entity name. Tokenised in Gold layer.
- `counterparty_lei`: **Non-PII** — public identifier (GLEIF registry).
- `credit_grade_internal`: **Confidential** — internal classification, not for external disclosure.

### Access Control Matrix
| Table | Credit Risk | Finance Regulatory | Technology | Audit |
|---|---|---|---|---|
| `bronze.*` | — | — | RW | R |
| `silver.*` | R | R | RW | R |
| `gold.credit_exposure_gold` | R | R | R | R |
| `gold.regulatory_capital_staging` | R | RW | R | R |
| `reference.internal_grade_map` | R | R | RW | R |

### Retention Policy
| Table | Retention | Justification |
|---|---|---|
| `bronze.*` | 90 days | Source auditability, rolling window |
| `silver.*` | 2 years | Operational reconciliation |
| `gold.*` | 7 years | BCBS 239 / Basel III regulatory minimum |
| `reference.*` | Indefinite | Configuration data |

---

## 5. Operational Runbook

### Daily Pipeline Health Checks
1. Verify S&P SFTP delivery: check `bronze.sp_ratings_raw._ingested_at` within 15 min of 06:00 UTC
2. Monitor DQ dashboard for rule DQ-005 (freshness) — alert if any source > 24h stale
3. Confirm Gold table row count ≥ prior day (unexpected drops indicate ingestion failure)
4. Check `match_status = 'REQUIRES_MANUAL_REVIEW'` count — escalate if > 5% of daily volume

### Incident Response
| Scenario | Response | Owner |
|---|---|---|
| S&P SFTP delay > 30 min | Use prior day ratings with `_data_staleness_flag = TRUE` | Data Engineering |
| DQ pass rate < 98.5% | Quarantine batch, notify Credit Risk, root cause in 4h | Quality Engineering |
| Gold table not available by 07:30 UTC | P1 — wake on-call, notify Finance Regulatory | Data Engineering |
| LEI match rate drops below 95% | Investigate S&P feed; check GLEIF API status | Data Architecture |

---

## 6. Open Items

| ID | Item | Owner | Target |
|---|---|---|---|
| OI-001 | LEI lookup service SLA confirmation with S&P | Data Architecture | 2026-04-07 |
| OI-002 | Vault secret rotation policy for PII tokenisation key | InfoSec | 2026-04-14 |
