# Money fixes, 2026-12-13

**Status:** implemented and tested. Replayed in commerce-only dry run. Not live-validated. No live actions were taken.

This record covers the approved money findings FIN-001, FIN-002, FIN-003, FIN-005, FIN-008, FIN-009, FIN-010 and FIN-011 in `docs/ai/agent_org/org_manifest.json`. FIN-004 and FIN-006 are held and unchanged. Every number that changed is listed below with its before and after value, from the fixture `docs/ai/agent_org/pilots/money-fixes-2026-12-13.fixture.py`.

## Decisions

- Approved: FIN-001, FIN-002, FIN-003, FIN-005, FIN-008, FIN-009, FIN-010, FIN-011 (decision of 2026-12-13, relayed from the governance pilot session with the user's approval).
- Held: FIN-004 (`calculate_ltv_adjusted_margin`) until FIN-006 (`effective_cac`) is decided. Its figure moves only through the FIN-001 knock-on.
- Not changed: scenario fixture labels (see follow-up 1), MarketLane.duty_rate default (follow-up 2).

## Changes by finding

| Finding | Result | File | Change | Defect anchor (absent after the fix) |
| --- | --- | --- | --- | --- |
| FIN-001 | closed | `backend/validation/margin_calculator.py` | `calculate_margin` and `calculate_margin_geo` share `_margin_row`, which calls the kernel with the return rate on retail price | `return_loss = gross_margin * return_rate` |
| FIN-002 | closed | `backend/validation/margin_calculator.py` | Duty, refusal reserve and handling go through the kernel (`duty_amount`, `refusal_reserve`, payment fee) instead of being subtracted locally | `net_margin = base["net_margin"] - duty - ...` |
| FIN-003 | closed | `backend/economics/margin_ratios.py` (new) | `geo_margin_adjusted_roas` and its thresholds move to the file that owns them; `margin_calculator` re-exports it. Values unchanged | `def geo_margin_adjusted_roas(` (no longer in `margin_calculator.py`) |
| FIN-005 | closed | `services/unit_economics/break_even.py` | `break_even_cac` passes the category return rate to the kernel; the local return subtraction is removed | `return result.contribution_before_cac.amount - (gross_margin * resolved_return)` |
| FIN-008 | closed | `backend/economics/kernel.py` | `convert()` caps a fixture, simulated or assumed rate source at `assumed`. Matched by name token, so `fixture_fx` is capped too (a fix beyond the exact-name check) | `evidence_state=self.evidence_state,` |
| FIN-009 | closed | `backend/economics/kernel.py` | Result evidence is the weakest of its evidence refs and its provided Money inputs. Missing inputs are neutral (placeholder label `missing`) | `evidence_state=_evidence_state(refs),` |
| FIN-010 | closed | `backend/economics/kernel.py` | Money `+` and `-` take the weaker operand's evidence state, in either order | `return self._derived(self.amount - other.amount)` |
| FIN-011 | closed | `backend/economics/kernel.py` | `MarketLane.tax_rate` defaults to `None` (missing), not zero. `UnitEconomicsAssumptions` gains `duty_amount` and `refusal_reserve` (FIN-002 inputs) | `tax_rate: Decimal \| int \| str \| float = _ZERO` |
| FIN-021 to FIN-023 | accepted | margin_calculator, break_even | Name-based hits on thin wrappers that now delegate to the kernel (`calculate_margin`, `calculate_margin_geo`, `break_even_cac`). Re-open if one computes money locally | n/a |
| FIN-004, FIN-006 | open (held) | `margin_calculator.py`, `ltv.py` | Unchanged | n/a |

## Before and after figures (fixture)

Each row is one value that changed between the captures at `HEAD` (386df5d) and after the fixes. Values are rounded as the code rounds them. Nothing else in the fixture changed.

| Case | Field | Before | After | Change | Cause |
| --- | --- | ---: | ---: | ---: | --- |
| `margin.M1` | `net_margin` | 16.31 | 14.51 | -1.8 | FIN-001 |
| `margin.M1` | `net_margin_pct` | 40.8 | 36.3 | -4.5 | FIN-001 |
| `margin.M1` | `return_loss` | 3.0 | 4.8 | +1.8 | FIN-001 |
| `margin.M2` | `net_margin` | 27.78 | 26.38 | -1.4 | FIN-001 |
| `margin.M2` | `net_margin_pct` | 46.3 | 44.0 | -2.3 | FIN-001 |
| `margin.M2` | `return_loss` | 1.6 | 3.0 | +1.4 | FIN-001 |
| `break_even.B1` | `break_even_cac` | 20.31 | 18.51 | -1.8 | FIN-005 |
| `break_even.B1` | `required_roas` | 1.9695 | 2.161 | +0.1915 | FIN-005 |
| `break_even.B2` | `break_even_cac` | 27.78 | 26.38 | -1.4 | FIN-005 |
| `break_even.B2` | `required_roas` | 2.1598 | 2.2745 | +0.1147 | FIN-005 |
| `break_even.invariant_B1` | `break_even_cac` | 20.31 | 18.51 | -1.8 | FIN-005 |
| `break_even.invariant_B1` | `calculate_margin_net_at_zero_spend` | 20.31 | 18.51 | -1.8 | FIN-005 |
| `geo.G1` | `net_margin` | 15.31 | 13.51 | -1.8 | FIN-001 (return base) |
| `geo.G1` | `net_margin_pct` | 38.3 | 33.8 | -4.5 | FIN-001 (return base) |
| `geo.G1` | `return_loss` | 3.0 | 5.8 | +2.8 | FIN-001 (return base) + FIN-002 (refusal reserve) |
| `geo.G2` | `net_margin` | 51.47 | 48.62 | -2.85 | FIN-001 (return base) |
| `geo.G2` | `net_margin_pct` | 42.9 | 40.5 | -2.4 | FIN-001 (return base) |
| `geo.G2` | `payment_fee` | 3.78 | 6.18 | +2.4 | FIN-002 (handling, 2% of retail) |
| `geo.G2` | `return_loss` | 9.15 | 24.0 | +14.85 | FIN-001 (return base) + FIN-002 (refusal reserve) |
| `geo.G3` | `net_margin` | 476.98 | 467.38 | -9.6 | FIN-001 (return base) |
| `geo.G3` | `net_margin_pct` | 53.0 | 51.9 | -1.1 | FIN-001 (return base) |
| `geo.G3` | `payment_fee` | 26.4 | 44.4 | +18 | FIN-002 (handling, 2% of retail) |
| `geo.G3` | `return_loss` | 98.4 | 198.0 | +99.6 | FIN-001 (return base) + FIN-002 (refusal reserve) |
| `ltv_held` | `net_margin` | 16.54 | 14.74 | -1.8 | FIN-001 |
| `ltv_held` | `net_margin_pct` | 41.3 | 36.8 | -4.5 | FIN-001 |
| `ltv_held` | `return_loss` | 3.0 | 4.8 | +1.8 | FIN-001 |

Net margin changes equal the negative of the change in the return base (retail price times the rate, instead of gross margin times the rate). Refusal and handling were already in net margin before the fix, so moving them into the displayed buckets does not change net. The ratio values (`geo_margin_adjusted_roas`) are unchanged, and M3 (zero return rate) is unchanged.

### Kernel labels (`backend/economics/kernel.py`)

| Case | Field | Before | After | Cause |
| --- | --- | --- | --- | --- |
| `K1_convert_fixture_source` | `evidence_state` | "verified" | "assumed" | FIN-008 |
| `K2_verified_minus_fixture` | `evidence_state` | "verified" | "fixture" | FIN-010 |
| `K2_verified_plus_fixture` | `evidence_state` | "verified" | "fixture" | FIN-010 |
| `K3_fixture_cost_verified_refs` | `contribution_after_cac.evidence_state` | "verified" | "fixture" | FIN-009 |
| `K3_fixture_cost_verified_refs` | `contribution_before_cac.evidence_state` | "verified" | "fixture" | FIN-009 |
| `K3_fixture_cost_verified_refs` | `evidence_state` | "verified" | "fixture" | FIN-009 |
| `K4_lane_tax_rate_value` | `(top level)` | "0" | null | FIN-011 |
| `K4_lane_without_tax_rate` | `missing_inputs` | missing_inputs without tax_rate | missing_inputs with tax_rate | FIN-011 |

Also 14 placeholder labels changed from `unknown` to `missing` in the K3 and K4 cases (neutral for totals, FIN-009). No number changed in K1 to K4 except K4 `tax_rate`, which went from 0 to missing (`null` in the capture).

## Replay golden hashes: re-pinned

The five published aggregate hashes in `scripts/benchmarks/lab_certification.py` changed, and they are updated in that file and in `docs/ai/COMMERCIAL_REPLAY_LABORATORY_REPORT.md` and `docs/ai/INTEGRATED_REPLAY_PERFORMANCE.md`.

Evidence: the 17 lifecycle events of each scenario were dumped at `HEAD` (worktree at 386df5d) and in the working tree, with `lifecycle_events(run_dry_run_lifecycle(builder()), workspace_id=f"ws-{builder.__name__}")`, and compared event by event.

| Scenario | Changed events | Changed field | Numbers changed | Old aggregate (first 16) | New aggregate (first 16) |
| --- | --- | --- | --- | --- | --- |
| `hydroponics_positive_candidate` | 1 (event index 4) | `contribution_before_cac.evidence_state`: observed → unknown | none | `6fb5335152136dd1` | `8227bd446181887a` |
| `smart_pet_support_burden_candidate` | 1 (event index 4) | `contribution_before_cac.evidence_state`: observed → unknown | none | `454324ce4704c1e2` | `a6856d1ecbf7eb62` |
| `solar_4g_security_blocked_candidate` | 1 (event index 4) | `contribution_before_cac.evidence_state`: assumed → unknown | none | `44ea844bac5e4822` | `701f83400d0134ba` |
| `commodity_electronics_rejected_candidate` | 1 (event index 4) | `contribution_before_cac.evidence_state`: observed → unknown | none | `b19c522f0ecc954a` | `c035e0f32b866d19` |
| `high_ticket_deferred_candidate` | 1 (event index 4) | `contribution_before_cac.evidence_state`: observed → unknown | none | `f9d709c9366b3598` | `90b4132c139bf035` |

Cause: each scenario declares its fixed payment fee as `Money("0.30", "USD")` with no evidence state, so the input is `unknown` (`evaluation/commerce/dry_run_scenarios.py`). FIN-009 and FIN-010 make that label the floor of the derived contribution. The change is correct under the approved fixes, and it is the only change in the trail. Certification fields are unchanged: `replay_equal`, event count (17), `evidence_classification`, `achievable_stage`, authority violations, sequence issues and live-action flags. The terminal event hash is unchanged.

## Verification status

| Tier | Status |
| --- | --- |
| Implemented | Kernel, margin, break-even and ratio changes listed above |
| Tested | Unit tests `tests/test_financial_economics_kernel.py` and `tests/test_money_fixes_2026_12_13.py`; the fixture before and after captures |
| Dry-run | Commerce-only replay laboratory (`tests/benchmarks/test_commercial_replay_lab.py`, 11 passed) |
| Integration-tested | Replay integration in dry-run (`tests/system/test_commercial_dry_run_replay_integration.py`); no external providers |
| Live-validated | No. No live action was taken |

## Follow-ups that need a decision

1. **Scenario fee label.** All five scenarios declare the $0.30 payment fee with no evidence state. Labelling it (for example `assumed`, with its source) moves the contribution label again and changes the published hashes again. Decide the label; it was not changed here.
2. **`MarketLane.duty_rate`** still defaults to zero, as `tax_rate` did before FIN-011. FIN-011 covers only `tax_rate`.
3. **Default `unknown` on constructed Money.** `break_even_cac` and `target_cac` build Money objects with the default `unknown` state (pre-existing).
4. **Money state vs. its ref.** `Money.evidence_state` is independent of `evidence_ref.evidence_state`. A Money bound to verified evidence but left at the default `unknown` lowers results to `unknown`. This is conservative; decide whether Money should inherit its ref's state.
5. **Negative ad spend.** `calculate_margin` with a negative `monthly_ad_spend` floors CAC at zero in the kernel. Edge case, pre-existing.
6. **Name-based pattern.** `second-money-calculator` matches by name, so thin kernel wrappers need accepted entries (FIN-021 to FIN-023). Each entry names its anchor.

## Reproduce

```bash
python3 -I -B docs/ai/agent_org/pilots/money-fixes-2026-12-13.fixture.py > money_after.json
python3 -m pytest -q tests/test_financial_economics_kernel.py tests/test_money_fixes_2026_12_13.py tests/benchmarks/test_commercial_replay_lab.py
```
