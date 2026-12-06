## Run 2026-12-06T11:07:52.684705+00:00
- **Config:** catalog_size=5000, iterations=1000, budget<25.0ms
- **verify_parity:** PASS (OK across 5 workload profiles)
- **Candidate A (Top-K Heap):** p95=0.441ms, mean=0.232ms, budget=PASS
- **Candidate B (Inverted+Sort):** p95=0.402ms, mean=0.144ms, budget=PASS

## Run 2026-12-06T11:10:11.796704+00:00
- **Config:** catalog_size=50000, iterations=500, budget<25.0ms
- **verify_parity:** PASS (OK across 5 workload profiles)
- **Candidate A (Top-K Heap):** p95=4.431ms, mean=2.415ms, budget=PASS
- **Candidate B (Inverted+Sort):** p95=7.255ms, mean=2.325ms, budget=PASS
