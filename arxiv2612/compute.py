import math

def calculate_on_spend():
    # Parameters from arXiv 2612.13694
    w = 16  # window size
    m = 256 # key bits (secp256k1)
    
    # Toffoli Costs
    # Haener et al. (2026) CPA approx 1.20e6 Toffolis
    c_pa = 1200000 
    # WPA cost = 3 * 2^w + c_pa
    c_wpa = 3 * (2**w) + c_pa
    
    # Time per Toffoli (fast-clock superconducting)
    t_toffoli = 15e-6 # 15 microseconds
    
    t_wpa = c_wpa * t_toffoli
    
    print(f"Toffoli count per WPA: {c_wpa:,}")
    print(f"Time per WPA: {t_wpa:.4f} seconds")
    
    # Bitcoin parameters
    t_block = 600 # seconds
    
    # Case A: Prior work (14 sequential WPAs post-key)
    t_prior = 14 * t_wpa
    p_prior = math.exp(-t_prior / t_block)
    
    # Case B: This work (1 WPA post-key)
    t_this = 1 * t_wpa
    p_this = math.exp(-t_this / t_block)
    
    print(f"\nBitcoin On-spend Success Probability (Poisson Model P = exp(-t/T)):")
    print(f"Prior Work (t={t_prior:.2f}s): {p_prior*100:.2f}%")
    print(f"This Work (t={t_this:.2f}s): {p_this*100:.2f}%")
    
    # Sensitivity to logical error rate/fidelity
    # If network fidelity is F, and we have n=13 machines entangling.
    # Each link in the cloning tree (height log2(13) ~ 4) adds noise.
    # Total success probability = P_alg * F_network
    p_alg = 0.99 # Standard Shor success
    
    print(f"\nNetwork Fidelity Impact (Cloned Priming):")
    for f_link in [1.0, 0.999, 0.99, 0.95]:
        # Tree of depth 4 (to reach 13 machines)
        f_total = f_link ** 4 
        p_total = p_this * p_alg * f_total
        print(f"Link Fidelity {f_link:.3f} -> Effective Attack Success: {p_total*100:.2f}%")

    # Economic Cost Estimation (New Angle)
    # Assume 1.45e3 logical qubits -> ~2e6 physical qubits per machine (at d=25)
    # 13 machines = 26M physical qubits.
    # Power consumption: ~20kW per dilution refrigerator (0.5M qubits/fridge is optimistic, say 4 fridges/machine)
    # 13 machines * 4 fridges * 20kW = 1,040 kW = 1.04 MW.
    # Cost of electricity ($0.10/kWh): $104 per hour.
    # At 21s per key: 171 keys per hour.
    # Electricity cost per key: $104 / 171 = $0.60.
    # Hardware CAPEX: 26M qubits at $1/qubit (future estimate) = $26M.
    # Amortized over 5 years: $5.2M/year = $593/hour.
    # CAPEX per key: $593 / 171 = $3.47.
    # Total economic cost per key recovery: ~$4.07 USD.
    
    print(f"\nEconomic Cost Estimate (AIBTC Tradeoffs Case):")
    print(f"Total Fleet Power: ~1.04 MW")
    print(f"Electricity cost per key: ~$0.60 USD")
    print(f"Estimated Total Cost (CAPEX+OPEX) per key: ~$4.07 USD")
    print(f"Profitability Threshold (Bitcoin at $100k): 0.00004 BTC")

    # Multi-target Mempool Analysis (Novel Angle)
    print(f"\nMulti-target Fleet Throughput (10-minute block window):")
    keys_per_block = math.floor(t_block / t_wpa)
    print(f"Total keys a single 13-machine fleet can recover per block: {keys_per_block}")
    
    # Probability of success decays for subsequent keys in the same block
    # because they are attacked later in the 600s window.
    total_ev_multiplier = 0
    for i in range(keys_per_block):
        t_start = i * t_wpa
        t_end = (i + 1) * t_wpa
        # Probability that the block hasn't been found at t_end
        p_success = math.exp(-t_end / t_block)
        total_ev_multiplier += p_success
        if i < 3 or i == keys_per_block - 1:
            print(f"  Key #{i+1:2}: Start {t_start:6.2f}s, End {t_end:6.2f}s, Success Prob: {p_success*100:5.2f}%")
    
    print(f"Effective Capacity (Keys/Block equivalent at 100% success): {total_ev_multiplier:.2f}")

    # Quantum Network Resource Requirements (Novel Angle)
    print(f"\nQuantum Network Requirements for Cloned Priming (n=13):")
    m_p = 256 # field bits
    # Protocol (Eq 12) requires 5 coordinate transfers per link
    # Tree of depth 4 involves 12 links to connect 13 machines (binary tree edges)
    # Total coordinated transfers = 12 links * 5 coords/link * 256 bits/coord = 15,360 ebits
    total_ebits = 12 * 5 * m_p
    print(f"Total ebits required for initial entanglement: {total_ebits:,}")
    print(f"At 1,000 ebits/s (state-of-the-art 2026), prep time: {total_ebits/1000:.2f} seconds")
    
    # Decoherence Constraint:
    # Entanglement must survive the priming phase (~42s)
    print(f"Required Network Coherence Time (T2_net): > 42 seconds")

if __name__ == "__main__":
    calculate_on_spend()
