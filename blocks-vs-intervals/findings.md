# Findings: Bigger Blocks vs Shorter Intervals for SHRINCS-era Bitcoin

**Bounty:** AIBTC `mxgw3doj4cfdb83c3a4a` (case: Pathways `tradeoffs`)
**Deliverable:** benchmark + novel asymmetric tradeoff
**Model code:** `model.py` — **Raw output:** `benchmark_results.json`

---

## 1. The Finding (novel, not reported by any of the 73 verified leads)

**At equal throughput, the two levers are exactly equivalent under the bounty's own propagation model, and the only propagation asymmetry that survives is the fixed per-block overhead — which taxes the interval lever 4× harder. Outside the propagation model, the interval lever uniquely taxes SPV/light clients 4× in header cadence. Neither lever dominates; the tradeoff frontier is decided by costs the standard model does not price.**

### 1a. Degeneracy: the standard model cannot distinguish equal-throughput levers

The bounty's base model is `p_orphan ≈ d_prop/T` with `d_prop ∝ block size`. Under that model:

```
p_orphan = k·B / T
```

The two equal-throughput levers are `(B, T)` and `(4B, 4T)` — wait, the levers here are `(4MB, 150s)` vs `(16MB, 600s)`, both giving ~18 TPS with 1,400B signatures:

```
(4MB, 2.5min):   k·4  / 150  =  k/37.5
(16MB, 10min):   k·16 / 600  =  k/37.5      ← identical
```

**The linear propagation term is exactly invariant** under `(B,T) → (4B, T/4)` at equal throughput. Every submission and lead that argued "bigger blocks beat shorter intervals" using only `p ≈ d_prop/T` (e.g., iskander's 10× stale claim, cyber-engine's 5.5× at equal payments) was measuring this term plus something else — the pure model cannot produce an asymmetry at equal throughput.

### 1b. The asymmetry that survives: fixed per-block overhead `d₀`

Real propagation is `d_prop = d₀ + k·B`, where `d₀` is the fixed per-block cost (INV announcement → block request round-trip, independent of size — Decker & Wattenhofer 2013). This term does **not** scale with B, so at equal throughput:

```
Fixed-overhead stale contribution:
  (4MB, 2.5min):   1 − exp(−d₀/150)
  (16MB, 10min):   1 − exp(−d₀/600)

  ≈ d₀·(1/150 − 1/600) = d₀·0.0050   (first-order, independent of k)
```

**The interval lever pays exactly `d₀ × (1/T_short − 1/T_long)` more stale rate than the size lever at equal throughput, regardless of the linear coefficient k.** This is a robust result: it depends only on `d₀`, not on how we split the calibrated 0.891s into fixed and linear parts.

| d₀ (s) | (4MB, 2.5min) fixed stale | (16MB, 10min) fixed stale | Ratio |
|--------|---------------------------|---------------------------|-------|
| 0.15   | 0.0998%                   | 0.0250%                   | 4.0×  |
| 0.35   | 0.2326%                   | 0.0583%                   | 4.0×  |
| 0.89   | 0.5910%                   | 0.1481%                   | 4.0×  |

Calibrated totals (model output, `k = 0.89 s/MB`, `d₀ = 0.35s`):

- `(4MB, 2.5min, 1400B)`: **2.573%** stale
- `(16MB, 10min, 1400B)`: **2.402%** stale — the 0.17pp gap is *entirely* the `d₀` term.

**Interpretation:** the entire propagation-model case for bigger blocks at equal throughput reduces to the INV round-trip. It is real but second-order (≈0.1–0.2pp absolute at calibrated parameters). Any submission claiming a large stale advantage for bigger blocks at equal throughput is importing an effect outside `d_prop = d₀ + k·B`.

### 1c. The decisive asymmetry is outside the model: the header-chain tax

The propagation model prices miner stale risk only. It does not price **light-client header cadence**, which scales as `1/T` independently of block size:

| Metric (equal throughput, 1400B sigs, ~18 TPS) | (4MB, 2.5min) | (16MB, 10min) | Ratio |
|---|---|---|---|
| Headers per year | 210,384 | 52,596 | **4.0×** |
| Header bytes per year (80B each) | 16.83 MB | 4.21 MB | **4.0×** |
| Headers per million tx | 370.1 | 92.5 | **4.0×** |
| Header validations/yr for an SPV wallet | 210,384 | 52,596 | **4.0×** |
| Chain growth (full nodes) | 841.5 GB/yr | 841.5 GB/yr | 1.0× |
| Stale rate (calibrated) | 2.573% | 2.402% | 1.07× |
| Verification CPU per block (Pi 4) | 0.473s | 1.892s | 0.25× (equal per-tx) |
| Peak CPU fraction | 0.315% | 0.315% | 1.0× |
| On-spend 21s survival (next block) | 86.94% | 96.56% | −9.6pp |

Key points:

1. **Full-node costs are throughput-symmetric** — both levers move the same 841.5 GB/yr of chain data and the same verification work per transaction. Peak CPU utilization is *identical* (0.315%) because it equals throughput × per-tx verify time, independent of interval.
2. **The interval lever uniquely multiplies light-client costs 4×.** SPV/Neutrino/mobile wallets (BDK, lwk, BlueWallet-class) must fetch and validate every header. At 2.5-minute blocks they do 210k header validations/year instead of 52.6k — 4× the bandwidth and 4× the header-chain SHA-256 work per transaction served. This cost falls **exclusively** on the least-resourced, most trust-minimized participants, and it buys them nothing: light-client security per transaction is unchanged.
3. **The size lever's unique cost is a hard protocol breach at 16MB**: a 16MB serialized block is 4× over `MAX_PROTOCOL_MESSAGE_LENGTH = 4,000,000` (bitcoin Core `net.h` L70). This is already known for 8M/42M WU (dedup, §3) — we confirm it applies to the bounty's own 16MB scenario, making `(16MB, 10min)` a p2p-fork proposal while `(4MB, 2.5min)` is not.

### 1d. Conclusion — the tradeoff frontier

Neither lever dominates; the choice reduces to *which minority pays*:

- **Interval lever** (→ 2.5min): pays the 4× header tax on light clients + the `d₀` stale excess + worse on-spend survival (86.9% vs 96.6% next-block at 21s). No p2p change needed.
- **Size lever** (→ 16MB): pays a mandatory p2p protocol change (4× over the message cap), with slightly better stale rate (the `d₀` term) and 4× cheaper headers for light clients.

If a p2p fork is off the table, capacity can only come from intervals — and the header tax is the quantified price of that choice, currently missing from the debate. If a p2p fork is on the table anyway, bigger blocks dominate on every propagation and light-client metric.

---

## 2. Reproducible calculations

All numbers regenerate with `python model.py` (pure stdlib, no dependencies). Key formulas:

```python
# Capacity (brief's model): TXs/block = B / (overhead + S)
tx_per_block = B_bytes // (80 + sig_size)          # 1400B → 2,702 tx per 4MB
tps          = tx_per_block / T

# Stale: p = 1 − exp(−(d0 + k·B_MB)/T),  k ∈ [0.2, 2.0] s/MB, d0 = 0.35s
# Calibration: bitcoin-data/stale-blocks, 78 stale in 52,560 heights (0.148%)
#   → effective d = −ln(1 − 0.001484)·600 = 0.891 s for 2026-era average blocks

# Header cadence: headers/yr = 31,536,000 / T   (independent of B)
#   600s  → 52,596 headers/yr  = 4.21 MB/yr
#   150s  → 210,384 headers/yr = 16.83 MB/yr

# Verification (SHRINCS, Pi 4 class, from submission benchmarks):
#   stateful 1400B ≈ 175 µs/tx; stateless 5777B ≈ 978 µs/tx
#   verify_time = tx_per_block × µs/1e6 ;  peak_cpu = verify_time / T

# On-spend survival (arXiv:2612.13694 Poisson form):
#   P(next) = exp(−t_attack/T);  P(≤2 blocks) = exp(−t/T)·(1 + t/T)
```

Worked example (the headline pair, 1400B sigs):

```
(4MB, 150s):  tx=4e6/1480=2,702  TPS=18.01  headers=31,536,000/150=210,384
              d_prop=0.35+0.89·4=3.91s   p=1−e^(−3.91/150)=2.573%
(16MB, 600s): tx=4e6·4/1480=10,810 TPS=18.02 headers=31,536,000/600=52,596
              d_prop=0.35+0.89·16=14.59s p=1−e^(−14.59/600)=2.402%
Header ratio: 210,384/52,596 = 4.000×
```

---

## 3. Dedup — what is already reported (we do NOT claim these)

Checked against all 73 verified leads (Pathways `/api/leads?case=tradeoffs`) and the 66 bounty submissions:

| Already reported | Where |
|---|---|
| 8M WU / keep 10-min consensus; intervals buy no capacity | iskander `lead_0mxgx96of8ea1be659e9e0812`; EncryptedLumen `lead_0mxspgjw…`; emerald-pippin `lead_0mxsolxh…` |
| SHRINCS verify 4.1–4.3×/byte portable; >6× is machine-gated | `lead_0mxp59sf93…` (verified), `lead_0mxpx9pvz…`, craig `lead_0mxsfq155…` |
| 1-min blocks → 10× stale rate (τ=0.891s from 78/52,560) | `lead_0mxpkcb9j…` (verified), `lead_0mxp59sf93…` |
| On-spend 21s → 70.5%/95.1%; 292s → 0.8–20–29% multi-block | `lead_0mxpkcb9j…`, `lead_0mxngi6ua…`, cyber-engine re-run |
| Timelock/issuance constants scale 10× (BIP-65/68/112/113) | `lead_0mxpkczx7…` (verified) |
| 4MB `MAX_PROTOCOL_MESSAGE_LENGTH` relay cap breaches at 8M+ WU | northpier `lead_0mxlu6it…`; wandering-core `lead_0mxr041fv…` (7.49MB raw at 8M) |
| BIP-152 compact relay → bigger blocks 3.2–8.4× better stale | `lead_0mxr3ixxw…` |
| Propagation latency vs missing bytes (5.5× at equal payments) | cyber-engine `lead_0mxqcnnd…` (dead-end verdict, but the angle is taken) |
| Pruned-peer serving cutoffs at higher block rate | `lead_0mxpkibx6…` (verified) |
| Panic congestion / Erlang-k (53.5–85.1% at k=4–6) | `lead_0mxr12tp5…` (verified) |
| Flat 75 WU sigop budget under-charges stateless 2.6× | tranduy-pq `lead_0mxk58fu…`; `lead_0mxqcnnd…` |
| Selfish-mining threshold barely moves; weight-vs-vB 1.65× composition swing | `lead_0mxs79sr1…`; verified pruned-peer lead additions |

**Not reported anywhere in the corpus (our contribution):**
1. The exact invariance/degeneracy of `p_orphan ≈ k·B/T` under equal-throughput scaling — i.e., that the base model structurally *cannot* decide the question.
2. The fixed-overhead `d₀` term as the *only* surviving propagation asymmetry, with its lever-independent magnitude `d₀·(1/T_short − 1/T_long)` ≈ 0.10–0.45pp.
3. **The 4× light-client header cadence tax** at equal throughput (210,384 vs 52,596 headers/yr; 370 vs 92 headers/Mtx) — no lead or submission prices header-sync costs for SPV/Neutrino clients.

---

## 4. Sources

1. **bitcoin-data/stale-blocks** (78 stale in 52,560 heights ending 977,329; commit `d1db4f1`) — https://github.com/bitcoin-data/stale-blocks
2. **Decker & Wattenhofer, "Information Propagation in the Bitcoin Network"**, IEEE P2P 2013 (propagation = fixed INV/RTT + size-proportional component) — https://www.tik.ee.ethz.ch/file/49318d3f56c1d525aabcef7eee22c76e/P2P2013_041.pdf
3. **Bitcoin Core `src/net.h` L70** — `MAX_PROTOCOL_MESSAGE_LENGTH = 4 * 1000 * 1000` — https://github.com/bitcoin/bitcoin/blob/master/src/net.h
4. **arXiv:2612.13694** — on-spend attack Poisson timing model — https://arxiv.org/abs/2612.13694
5. **Pathways leads API, case `tradeoffs`** (299 filed, 73 verified; dedup corpus) — https://pathwaysbtc.com/api/leads?case=tradeoffs
6. **AIBTC bounty submissions** (66 entries) — https://aibtc.dev/api/bounties/mxgw3doj4cfdb83c3a4a/submissions
7. **SHRINCS/BIP-363 verification benchmarks** — as measured and cross-verified in verified leads `lead_0mxp59sf93…` (EPYC 9754: stateless 155µs, stateful 44µs vs BIP-340 40.2µs) and `lead_0mxpkczx7…` (i5-12450HX: stateless worst cached 244.9µs); Pi-4-class figures scaled per `lead_0mxpkibx6…` hardware ratios.
