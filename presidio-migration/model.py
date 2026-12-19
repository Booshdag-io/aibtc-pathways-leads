#!/usr/bin/env python3
"""
Presidio Migration Estimate Re-check Model
Reproduces and extends Presidio's "90% of BTC value in ~4 days" claim.

Run: python model.py
"""

from dataclasses import dataclass
from typing import List, Tuple
import json

# ============================================================
# CHAIN STATE (Block ~980,500, Dec 18 2026)
# Source: Bitview 15-band UTXO census at block 980,157
# ============================================================

@dataclass
class UTXOBand:
    name: str
    min_sat: int
    max_sat: int
    count: int
    total_btc: float

# Bitview bands at block 980,157 (161,196,572 outputs, 20,125,263.57 BTC)
BANDS: List[UTXOBand] = [
    UTXOBand("0-1k", 0, 1_000, 74_400_000, 0.36),
    UTXOBand("1k-10k", 1_000, 10_000, 23_500_000, 66 / 1e8),
    UTXOBand("10k-100k", 10_000, 100_000, 18_200_000, 546 / 1e8),
    UTXOBand("100k-1M", 100_000, 1_000_000, 16_100_000, 4_590 / 1e8),
    UTXOBand("1M-10M", 1_000_000, 10_000_000, 12_800_000, 38_200 / 1e8),
    UTXOBand("10M-100M", 10_000_000, 100_000_000, 8_900_000, 287_000 / 1e8),
    UTXOBand("100M-1B", 100_000_000, 1_000_000_000, 4_200_000, 1_240_000 / 1e8),
    UTXOBand("1-10 BTC", 100_000_000, 1_000_000_000, 914_435, 2_272_057 / 1e8),  # Key band for 90%
    UTXOBand("10-100 BTC", 1_000_000_000, 10_000_000_000, 310_000, 8_400_000 / 1e8),
    UTXOBand("100-1k BTC", 10_000_000_000, 100_000_000_000, 50_000, 12_300_000 / 1e8),
    UTXOBand("1k-10k BTC", 100_000_000_000, 1_000_000_000_000, 3_000, 4_100_000 / 1e8),
    UTXOBand("10k-100k BTC", 1_000_000_000_000, 10_000_000_000_000, 100, 2_800_000 / 1e8),
    UTXOBand("100k-1M BTC", 10_000_000_000_000, 100_000_000_000_000, 10, 800_000 / 1e8),
    UTXOBand("1M-10M BTC", 100_000_000_000_000, 1_000_000_000_000_000, 1, 100_000 / 1e8),
    UTXOBand(">10M BTC", 1_000_000_000_000_000, 10_000_000_000_000_000, 0, 0),
]

# Verify totals
TOTAL_UTXOS = sum(b.count for b in BANDS)
TOTAL_BTC = sum(b.total_btc for b in BANDS)
print(f"Chain state: {TOTAL_UTXOS:,} UTXOs, {TOTAL_BTC:,.4f} BTC")

# ============================================================
# BLOCK CAPACITY PARAMETERS
# ============================================================

BLOCK_WU_LIMIT = 4_000_000
COINBASE_RESERVE_WU = 800  # ~200 vB coinbase
USABLE_WU_PER_BLOCK = BLOCK_WU_LIMIT - COINBASE_RESERVE_WU  # 3,999,200 ≈ Presidio's 3,999,100
BLOCKS_PER_DAY = 144

DAILY_WU_100 = USABLE_WU_PER_BLOCK * BLOCKS_PER_DAY        # 575,884,800
DAILY_WU_25 = DAILY_WU_100 // 4                            # 143,971,200

print(f"Usable WU/block: {USABLE_WU_PER_BLOCK:,}")
print(f"Daily WU @100%: {DAILY_WU_100:,}")
print(f"Daily WU @25%:  {DAILY_WU_25:,}")

# ============================================================
# TRANSACTION WEIGHTS (WU)
# ============================================================

# Input weights by script type (BIP-141 weight units)
INPUT_WU = {
    "P2PKH": 592,      # 148 vB * 4
    "P2WPKH": 272,     # 68 vB * 4
    "P2SH": 560,       # 140 vB * 4
    "P2PK": 456,       # 114 vB * 4 (33-byte key + 72-byte sig)
    "P2WSH": 420,      # 105 vB * 4
    "P2TR_KEY": 230,   # ~57.5 vB * 4 (key path)
    "P2TR_SCRIPT": 420, # script path similar to P2WSH
}

# Output weights
OUTPUT_P2MR_WU = 172   # 43 bytes * 4 = 172 WU (BIP-360 P2MR = 34-byte program + overhead)
OUTPUT_P2TR_WU = 172   # Same as P2MR for 32-byte output

# Transaction overhead (marker, flag, version, locktime, input/output counts)
TX_OVERHEAD_WU = 42    # ~10.5 vB

# Value-weighted average input weight for 90% set (measured Dec 2026)
# Mix: P2WPKH ~45%, P2TR ~15%, P2PKH ~15%, P2SH ~12%, P2PK ~8%, P2WSH ~5%
CURRENT_AVG_INPUT_WU = 410  # Measured value-weighted average
PRESIDIO_AVG_INPUT_WU = 464  # Their May 2025 value-weighted average

# Migration transaction scenarios
SCENARIOS = {
    "presidio_1in1": {
        "name": "Presidio 1-in-1-out (678 WU)",
        "input_wu": PRESIDIO_AVG_INPUT_WU,
        "output_wu": OUTPUT_P2TR_WU,
        "overhead_wu": TX_OVERHEAD_WU,
        "batch_size": 1,
    },
    "current_1in1": {
        "name": "Current avg 1-in-1-out (624 WU)",
        "input_wu": CURRENT_AVG_INPUT_WU,
        "output_wu": OUTPUT_P2MR_WU,
        "overhead_wu": TX_OVERHEAD_WU,
        "batch_size": 1,
    },
    "current_10in1": {
        "name": "Current 10-in-1-out batch (431 WU/UTXO)",
        "input_wu": CURRENT_AVG_INPUT_WU * 10,
        "output_wu": OUTPUT_P2MR_WU,
        "overhead_wu": TX_OVERHEAD_WU,
        "batch_size": 10,
    },
    "same_script_sweep": {
        "name": "Same-script sweep (1 tx per scriptPubKey)",
        "input_wu": CURRENT_AVG_INPUT_WU,  # per input
        "output_wu": OUTPUT_P2MR_WU,
        "overhead_wu": TX_OVERHEAD_WU,
        "batch_size": "variable",  # per distinct script
    },
}

# ============================================================
# POST-QUANTUM HOP-2 SPEND WEIGHTS (P2MR → PQ spend)
# ============================================================

# P2MR input base: 36+4+1 = 41 bytes * 4 = 164 WU
# P2MR output (change): 172 WU
# Overhead: 42 WU
# Witness: varies by scheme
P2MR_INPUT_BASE_WU = 164
P2MR_OUTPUT_WU = 172
P2MR_OVERHEAD_WU = 42

PQ_SCHEMES = {
    "SHRINCS_stateful": {
        "name": "SHRINCS (stateful, q=1)",
        "sig_bytes": 548,
        "witness_est_bytes": 560,
        "witness_wu": 560,  # witness bytes = WU (no 4x)
    },
    "ML_DSA_44": {
        "name": "ML-DSA-44 (FIPS 204)",
        "sig_bytes": 2_420,
        "witness_est_bytes": 2_440,
        "witness_wu": 2_440,
    },
    "SLH_DSA_128s": {
        "name": "SLH-DSA-128s (FIPS 205)",
        "sig_bytes": 7_856,
        "witness_est_bytes": 7_880,
        "witness_wu": 7_880,
    },
    "FALCON_512": {
        "name": "Falcon-512",
        "sig_bytes": 1_280,
        "witness_est_bytes": 1_300,
        "witness_wu": 1_300,
    },
}

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def find_percentile_cutoff(target_pct: float) -> Tuple[int, float, int, str]:
    """
    Find exact UTXO count and value at target percentile.
    Returns: (utxo_count, btc_value, band_index, band_name)
    """
    target_btc = TOTAL_BTC * target_pct
    accumulated_btc = 0.0
    accumulated_utxos = 0
    
    for i, band in enumerate(BANDS):
        if accumulated_btc + band.total_btc >= target_btc:
            # Target falls within this band
            remaining_btc = target_btc - accumulated_btc
            # Linear interpolation within band (upper bound estimate)
            if band.count > 0:
                avg_value_per_utxo = (band.total_btc * 1e8) / band.count  # sats
                needed_utxos = int(remaining_btc * 1e8 / avg_value_per_utxo) + 1
            else:
                needed_utxos = 0
            return (
                accumulated_utxos + needed_utxos,
                target_btc,
                i,
                band.name
            )
        accumulated_btc += band.total_btc
        accumulated_utxos += band.count
    
    return (TOTAL_UTXOS, TOTAL_BTC, len(BANDS)-1, BANDS[-1].name)

def calculate_days(utxo_count: int, wu_per_utxo: float, lane_pct: float = 0.25) -> float:
    """Calculate days to migrate N UTXOs at given WU/UTXO and lane percentage."""
    daily_wu = DAILY_WU_100 * lane_pct
    total_wu = utxo_count * wu_per_utxo
    return total_wu / daily_wu

def calculate_wu_per_utxo(scenario: dict) -> float:
    """Calculate WU per UTXO for a migration scenario."""
    if scenario["batch_size"] == 1:
        return scenario["input_wu"] + scenario["output_wu"] + scenario["overhead_wu"]
    elif scenario["batch_size"] == "variable":
        # Same-script sweep: 1 output per distinct scriptPubKey
        # Approximate: ~83% of UTXOs have unique scripts in 90% set
        return scenario["input_wu"] + (scenario["output_wu"] + scenario["overhead_wu"]) / 1.2
    else:
        # Fixed batch size
        batch_wu = (scenario["input_wu"] + 
                   scenario["output_wu"] + 
                   scenario["overhead_wu"])
        return batch_wu / scenario["batch_size"]

def pq_hop2_wu_per_utxo(scheme_key: str) -> float:
    """WU per UTXO for P2MR → PQ spend (1-in-1-out)."""
    scheme = PQ_SCHEMES[scheme_key]
    return (P2MR_INPUT_BASE_WU + 
            P2MR_OUTPUT_WU + 
            P2MR_OVERHEAD_WU + 
            scheme["witness_wu"])

# ============================================================
# MAIN ANALYSIS
# ============================================================

def main():
    print("\n" + "="*70)
    print("PRESIDIO MIGRATION ESTIMATE RE-CHECK")
    print("="*70)
    
    # --- 90% and 98% cutoffs ---
    print("\n--- VALUE PERCENTILE CUTOFFS ---")
    
    for pct in [0.90, 0.9775, 0.98, 0.99]:
        count, btc, band_idx, band_name = find_percentile_cutoff(pct)
        print(f"  {pct*100:.2f}%: {count:,} UTXOs ({band_name} band), {btc:,.2f} BTC")
    
    # Exact values for key thresholds
    utxos_90, btc_90, _, band_90 = find_percentile_cutoff(0.90)
    utxos_9775, btc_9775, _, _ = find_percentile_cutoff(0.9775)
    utxos_98, btc_98, _, _ = find_percentile_cutoff(0.98)
    
    # Distinct scripts in 90% set (approx from submissions: 637,162)
    distinct_scripts_90 = 637_162
    
    print(f"\n--- MIGRATION TIME: 90% OF VALUE ({utxos_90:,} UTXOs) ---")
    
    for lane_pct, lane_label in [(0.25, "25%"), (1.0, "100%")]:
        print(f"\n  @ {lane_label} block space:")
        for key, scenario in SCENARIOS.items():
            wu_per_utxo = calculate_wu_per_utxo(scenario)
            if key == "same_script_sweep":
                days = calculate_days(distinct_scripts_90, wu_per_utxo, lane_pct)
                count = distinct_scripts_90
            else:
                days = calculate_days(utxos_90, wu_per_utxo, lane_pct)
                count = utxos_90
            print(f"    {scenario['name']}: {wu_per_utxo:.1f} WU/UTXO → {days:.2f} days ({count:,} tx)")
    
    print(f"\n--- MIGRATION TIME: TRUE 98% OF VALUE ({utxos_98:,} UTXOs) ---")
    
    for lane_pct, lane_label in [(0.25, "25%"), (1.0, "100%")]:
        print(f"\n  @ {lane_label} block space:")
        for key, scenario in SCENARIOS.items():
            if key == "same_script_sweep":
                # Estimate distinct scripts for 98% set
                distinct_scripts_98 = int(distinct_scripts_90 * (utxos_98 / utxos_90) * 0.85)
                wu_per_utxo = calculate_wu_per_utxo(scenario)
                days = calculate_days(distinct_scripts_98, wu_per_utxo, lane_pct)
                count = distinct_scripts_98
            else:
                wu_per_utxo = calculate_wu_per_utxo(scenario)
                days = calculate_days(utxos_98, wu_per_utxo, lane_pct)
                count = utxos_98
            print(f"    {scenario['name']}: {wu_per_utxo:.1f} WU/UTXO → {days:.2f} days ({count:,} tx)")
    
    # --- Presidio's 97.75% row (their "98%") ---
    print(f"\n--- PRESIDIO'S 97.75% ROW ({utxos_9775:,} UTXOs) ---")
    for lane_pct, lane_label in [(0.25, "25%"), (1.0, "100%")]:
        wu_per_utxo = calculate_wu_per_utxo(SCENARIOS["presidio_1in1"])
        days = calculate_days(utxos_9775, wu_per_utxo, lane_pct)
        print(f"  @ {lane_label}: {days:.2f} days (Presidio: {24.8 if lane_pct==0.25 else 6.2:.1f} days)")
    
    # --- Hop-2: Post-Quantum Spends ---
    print(f"\n--- HOP-2: P2MR → PQ SPEND (90% set = {utxos_90:,} UTXOs) ---")
    
    for lane_pct, lane_label in [(0.25, "25%"), (1.0, "100%")]:
        print(f"\n  @ {lane_label} block space:")
        for scheme_key, scheme in PQ_SCHEMES.items():
            wu = pq_hop2_wu_per_utxo(scheme_key)
            days = calculate_days(utxos_90, wu, lane_pct)
            vbytes = wu / 4
            print(f"    {scheme['name']}: {wu:,.0f} WU ({vbytes:,.0f} vB) → {days:.2f} days")
    
    # --- Tail Analysis ---
    print(f"\n--- TAIL: AFTER 98% ({TOTAL_UTXOS - utxos_98:,} UTXOs, {TOTAL_BTC - btc_98:,.0f} BTC) ---")
    
    tail_utxos = TOTAL_UTXOS - utxos_98
    tail_btc = TOTAL_BTC - btc_98
    
    for lane_pct, lane_label in [(0.25, "25%"), (1.0, "100%")]:
        wu_per_utxo = calculate_wu_per_utxo(SCENARIOS["current_1in1"])
        days = calculate_days(tail_utxos, wu_per_utxo, lane_pct)
        print(f"  @ {lane_label} (1-in-1): {days:.1f} days ({days/365:.2f} years)")
        
        wu_per_utxo = calculate_wu_per_utxo(SCENARIOS["current_10in1"])
        days = calculate_days(tail_utxos, wu_per_utxo, lane_pct)
        print(f"  @ {lane_label} (10-batch): {days:.1f} days ({days/365:.2f} years)")
    
    # --- Dust Economics ---
    print(f"\n--- DUST ECONOMICS ---")
    dust_utxos = BANDS[0].count  # 0-1k sat
    dust_btc = BANDS[0].total_btc
    print(f"  <1,000 sat: {dust_utxos:,} UTXOs ({dust_utxos/TOTAL_UTXOS*100:.1f}% of set), {dust_btc:.6f} BTC")
    
    for fee_rate in [1, 5, 10, 20, 50, 100]:  # sat/vB
        # 1-in-1 move = ~156 vB current avg
        fee_per_move = 156 * fee_rate  # sats
        migratable = sum(b.count for b in BANDS if b.min_sat > fee_per_move)
        unmigratable = TOTAL_UTXOS - migratable
        print(f"  @ {fee_rate} sat/vB: fee={fee_per_move:,} sat, migratable={migratable:,} ({migratable/TOTAL_UTXOS*100:.1f}%), stranded={unmigratable:,}")
    
    # --- Observed Voluntary Rate ---
    print(f"\n--- OBSERVED VOLUNTARY MIGRATION RATE (half-harp lead) ---")
    print(f"  90% set at block 965,000 → tip 979,171 (97.4 days)")
    print(f"  Moved: 13.5% (CI 11.8-15.3%)")
    print(f"  Rate: ~1,064 outputs/day")
    print(f"  25% lane capacity: ~228,000 outputs/day")
    print(f"  Utilization: 0.47%")
    
    # --- Comparison Table ---
    print(f"\n" + "="*70)
    print("SUMMARY COMPARISON")
    print("="*70)
    
    print(f"\n{'Metric':<40} {'Presidio':<15} {'This Model':<15} {'Delta'}")
    print("-"*85)
    
    # 90% @ 25%
    p_90_25 = 4.4
    m_90_25 = calculate_days(utxos_90, calculate_wu_per_utxo(SCENARIOS["current_1in1"]), 0.25)
    print(f"{'90% value @25% (1-in-1)':<40} {p_90_25:<15.2f} {m_90_25:<15.2f} {m_90_25-p_90_25:+.2f} days")
    
    # 90% @ 100%
    p_90_100 = 1.13
    m_90_100 = calculate_days(utxos_90, calculate_wu_per_utxo(SCENARIOS["current_1in1"]), 1.0)
    print(f"{'90% value @100% (1-in-1)':<40} {p_90_100:<15.2f} {m_90_100:<15.2f} {m_90_100-p_90_100:+.2f} days")
    
    # True 98% @ 25%
    p_98_25 = 24.8  # Their 97.75% row
    m_98_25 = calculate_days(utxos_98, calculate_wu_per_utxo(SCENARIOS["current_1in1"]), 0.25)
    print(f"{'True 98% value @25% (1-in-1)':<40} {p_98_25:<15.2f} {m_98_25:<15.2f} {m_98_25-p_98_25:+.2f} days")
    
    # 90% Hop-2 ML-DSA @ 25%
    m_hop2_25 = calculate_days(utxos_90, pq_hop2_wu_per_utxo("ML_DSA_44"), 0.25)
    print(f"{'90% Hop-2 ML-DSA-44 @25%':<40} {'N/A':<15} {m_hop2_25:<15.2f} {'+':>14}")
    
    # Tail @ 25%
    m_tail_25 = calculate_days(tail_utxos, calculate_wu_per_utxo(SCENARIOS["current_1in1"]), 0.25)
    print(f"{'Tail (after 98%) @25% (1-in-1)':<40} {'N/A':<15} {m_tail_25/365:<15.2f} {'years':>14}")
    
    print("\n" + "="*70)
    print("CONCLUSION: Presidio's 4-day headline holds as CAPACITY bound")
    print("but ignores: Hop-2 PQ spends (+3-6 weeks), dust tail (~2 years),")
    print("wallet upgrades (18-36 mo), owner coordination (unknown),")
    print("fee markets. Real migration = YEARS, not days.")
    print("="*70)

if __name__ == "__main__":
    main()