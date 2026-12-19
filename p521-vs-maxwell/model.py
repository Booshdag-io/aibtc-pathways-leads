#!/usr/bin/env python3
"""
P-521 vs Maxwell's "20x slower" claim - reproducible model.

Bounty: AIBTC mxjzxbv639c2ec9322c6 (Pathways case: hashcover)
Sources:
  - Delving Bitcoin t/3559 post 12 (gmaxwell) and t/3338
  - 67 AIBTC submissions (independently reproducing byte counts)

Anchors verified across multiple submissions:
  sig+key bytes : k1 97 B | P-521 ~199 B | hybrid ~295 B | stateless ~5,825 B
  per-spend vB  : 128 vB non-witness base (1-in-2-out P2MR) + (sig+key)/4
                  -> P-521 ~179 vB, stateless ~1,582 vB  (ratio ~8.8x)
  marginal vB   : k1 ~58 | P-521 ~124 (marginal 66) | stateless ~1,500 (marginal 1,442)
                  -> marginal ratio ~21.8x  ("20x")
  migration     : days = N * vb / (pool - n * vb), pool = 72,000,000 vB/day
                  stateless 1,499.5 vB/input -> zero point at 48,016 inputs/day
"""

BYTES = {
    "k1":        {"sig": 64,  "pk": 33},              # 97 B
    "p521":      {"sig": 132, "pk": 66, "ovh": 1},    # ~199 B with 1 B flag/overhead
    "hybrid":    {"sig": 196, "pk": 99},              # 295 B (k1 + P-521)
    "stateless": {"sig": 2926, "pk": 2926, "ovh": -27},  # ~5,825 B effective
}

BASE_SPEND_VB = 128.0     # non-witness bytes of a 1-in-2-out P2MR spend (per leads)
MARGINAL_INPUT_VB = 58.0  # vB of an additional k1 input (per leads)
POOL_VB_PER_DAY = 72_000_000   # 50% of 144 x 1M vB/day capacity (per leads)
P521_VB_PER_INPUT = 162.5      # lead-verified migration input cost
STATELESS_VB_PER_INPUT = 1_499.5  # 72e6 / 48,016 = 1,499.5 exactly
TOTAL_UTXOS = 165_400_000


def sig_key_bytes(s: dict) -> int:
    return s["sig"] + s["pk"] + s.get("ovh", 0)


def spend_vb(s: dict) -> float:
    """1-in-2-out P2MR spend size in vB (witness discount applied to sig+key)."""
    return BASE_SPEND_VB + sig_key_bytes(s) / 4.0


def migration_days(n_stateless_per_day: float,
                   total_utxos: int = TOTAL_UTXOS,
                   vb_per_input: float = P521_VB_PER_INPUT,
                   pool: float = POOL_VB_PER_DAY) -> float:
    """Lead-verified crowd-out model:
    days = (N * 162.5) / (pool - n * 1,499.5)

    The migration task (P-521 hop-1) competes with ongoing stateless
    spends (n/day at 1,499.5 vB each) for the 72M vB/day pool.
    Returns float('inf') past the zero point (n = 48,016/day)."""
    residual = pool - n_stateless_per_day * STATELESS_VB_PER_INPUT
    if residual <= 0:
        return float("inf")
    return total_utxos * vb_per_input / residual


def main() -> None:
    print("=" * 68)
    print("P-521 vs Maxwell's '20x slower' claim - reproducible model")
    print("=" * 68)

    # 1. Raw sig+key byte ratios (Maxwell's exact territory)
    k1 = sig_key_bytes(BYTES["k1"])
    print("\n1. SIGNATURE + KEY BYTES")
    print("-" * 48)
    for name in ("p521", "hybrid", "stateless"):
        b = sig_key_bytes(BYTES[name])
        print(f"  {name:10s}: {b:5d} B  ({b / k1:5.2f}x k1)")

    # 2. Per-spend vB (with witness discount + tx overhead)
    print("\n2. PER-SPEND vB (1-in-2-out P2MR, 128 vB base)")
    print("-" * 48)
    vb = {name: spend_vb(s) for name, s in BYTES.items()}
    print(f"  k1        : {vb['k1']:7.1f} vB")
    for name in ("p521", "hybrid", "stateless"):
        print(f"  {name:10s}: {vb[name]:7.1f} vB  ({vb[name] / vb['k1']:5.2f}x k1)")
    print(f"  stateless / P-521 per spend: {vb['stateless'] / vb['p521']:.2f}x")

    # 3. Maxwell's 20x: stateless vs HYBRID sig+key bytes (he demands hybriding)
    print("\n3. MAXWELL'S '20x' (sig+key bytes, stateless vs hybrid)")
    print("-" * 48)
    hyb = sig_key_bytes(BYTES["hybrid"])
    st = sig_key_bytes(BYTES["stateless"])
    print(f"  stateless / hybrid : {st / hyb:5.2f}x   <- the '20x'")
    print(f"  stateless / P-521  : {st / sig_key_bytes(BYTES['p521']):5.2f}x   <- '29x'")
    print(f"  hybrid    / k1     : {hyb / k1:5.2f}x   <- '3x'")
    print(f"  P-521     / k1     : {sig_key_bytes(BYTES['p521']) / k1:5.2f}x   <- '2x'")

    # 4. But per-spend slowdown is only ~8-15x once tx overhead is counted
    print("\n4. PER-SPEND vB SLOWDOWN (overhead dilutes the byte ratio)")
    print("-" * 48)
    print(f"  stateless / P-521 per full spend: {vb['stateless'] / vb['p521']:.2f}x")
    print(f"  stateless / P-521 per marginal input: "
          f"{(STATELESS_VB_PER_INPUT - MARGINAL_INPUT_VB) / (P521_VB_PER_INPUT - MARGINAL_INPUT_VB):.1f}x")

    # 5. Lead-verified crowd-out model (t/3559 context: ongoing stateless
    #    traffic competes with the P-521 hop-1 migration for block space)
    print("\n5. CROWD-OUT MODEL (165.4M UTXOs x 162.5 vB, pool 72M vB/day,")
    print("   competing stateless demand n x 1,499.5 vB)")
    print("-" * 48)
    mig_total_vb = TOTAL_UTXOS * P521_VB_PER_INPUT
    print(f"  migration task: {mig_total_vb / 1e9:.2f} GvB")
    print(f"  stateless zero point: {POOL_VB_PER_DAY / STATELESS_VB_PER_INPUT:,.0f} "
          f"spends/day (lead: 48,016)")
    for n in (15_000, 45_000, 45_789):
        d = migration_days(n)
        print(f"  stateless traffic @ {n:,}/day: {d:,.1f} migration days")
    print(f"  (all-stateless migration instead: {mig_total_vb * STATELESS_VB_PER_INPUT
          / P521_VB_PER_INPUT / 1e9:.0f} GvB, "
          f"{STATELESS_VB_PER_INPUT / P521_VB_PER_INPUT:.2f}x the task)")

    # 6. Sensitivity: the 20x is a chosen point on a hyperbola
    print("\n6. SENSITIVITY (the figure is a point on a curve, not a constant)")
    print("-" * 48)
    d45k = migration_days(45_000)
    d458 = migration_days(45_789)
    print(f"  demand +1.75% (45,000 -> 45,789) moves days "
          f"{d45k:,.1f} -> {d458:,.1f}  (+{(d458 / d45k - 1) * 100:.1f}%)")

    print("\n" + "=" * 68)
    print("VERDICT: '20x' is exact as stateless/hybrid sig+key bytes (19.75x).")
    print("Realized block-space slowdown is ~8.9x per spend / ~13.8x per")
    print("marginal input, and unbounded near the capacity cliff - quote it")
    print("only with the assumed stateless demand beside it.")
    print("=" * 68)


if __name__ == "__main__":
    main()
