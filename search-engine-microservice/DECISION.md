# Catalog Search Service

## Run 2026-12-08T14:12:36.041449+00:00
- **Config:** catalog_size=2000, iterations=100, budget<25.0ms
- **verify_parity:** PASS (OK across 5 workload profiles)
- **service:DefaultSearchEngine:** p95=0.218ms, mean=0.129ms, budget=PASS
- **candidate_a_precomputed_keys:PrecomputedTopKEngine:** p95=0.196ms, mean=0.096ms, budget=PASS
- **candidate_b_inverted_index:InvertedIndexEngine:** p95=0.159ms, mean=0.058ms, budget=PASS

## Run 2026-12-08T14:14:34.394549+00:00
- **Config:** catalog_size=2000, iterations=100, budget<25.0ms
- **verify_parity:** PASS (OK across 5 workload profiles)
- **service:DefaultSearchEngine:** p95=0.213ms, mean=0.127ms, budget=PASS
- **candidate_a_precomputed_keys:PrecomputedTopKEngine:** p95=0.183ms, mean=0.092ms, budget=PASS
- **OLD_candidate_b_inverted_index:InvertedIndexEngine:** p95=0.158ms, mean=0.058ms, budget=PASS
