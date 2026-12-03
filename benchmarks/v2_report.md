# Benchmark set v2: generation report (topology-requiring targets)

Seed 1203, commit `1de27664a6`, generated 2026-12-03T09:27:28+00:00, 2727 s. Categories: {'B': 7, 'C': 8}.

Rules: **generator**: scripts/make_benchmarks.py functions unchanged (v1 floors, eligibility, calibration); **draws_per_chain**: 250; **quotas**: {'B': 7, 'C': 8}; **calibration**: smallest factor in [1.0, 1.15, 1.3, 1.5, 1.75, 2.0, 2.3, 2.6, 3.0, 3.5, 4.0] with hit rate >= 0.05 on the solution's chain; **floors**: solution out_pk_v >= 0.05 V; thd_pct only if THD >= 0.0013 %; even_odd only if THD >= 1 %; **reachability**: rejected if any od_ts808 design passes: corner grid, 2000 uniform full-range samples per block, generator pool, single-block designs from D:\Users\jsong3\ME295-JSong\runs\bench, local search (3 starts x <= 100 sims); C also requires every other single block to fail the same check

Generation statistics: attempts 621, dc_or_sim_failure 125, too_quiet 236, too_few_eligible_metrics 0, calibration_capped 157, excluded_default_passes 4, self_check_failed 0, start_chain_pool_passes 56, start_chain_evidence_passes 19, start_chain_search_passes 5, category_full 4, local_search_sims 3007, evidence_designs {'dist_distplus': 7586, 'fuzz_ff_si': 3197, 'od_ts808': 24214}, seconds 2727

| Id | Cat. | Targets | Factor | Hit rate (at factor 1) | od_ts808 evidence / search | Other single blocks |
|---|---|---|---|---|---|---|
| G01 | B | gain_1k_db 34.35–44.85; thd_pct 18.86–89.95; ac_peak_db 45.89–56.39; out_pk_v 0.7982–2.86 | 3.5 | 0.068 (0.000) | 0 pass; search 60 sims, best score 0.0102 | dist_distplus: 232 pass, fuzz_ff_si: 0 pass |
| G02 | B | gain_1k_db 45.55–53.35; thd_pct 12.07–38.51; ac_peak_db 52.92–60.72; even_odd 0.03723–0.3066 | 2.6 | 0.052 (0.000) | 0 pass; search 51 sims, best score 0.2306 | dist_distplus: 4 pass, fuzz_ff_si: 0 pass |
| G03 | B | gain_1k_db -4.342–6.158; ac_peak_db 3.325–13.82; even_odd 0.1359–2.323; out_pk_v 0.06424–0.2302 | 3.5 | 0.060 (0.004) | 0 pass; search 125 sims, best score 0.0943 | dist_distplus: 4 pass, fuzz_ff_si: 286 pass |
| G04 | B | gain_1k_db 5.398–17.4; ac_peak_db 12.79–24.79; even_odd 0.354–9.072; out_pk_v 0.05499–0.2365 | 4 | 0.056 (0.000) | 0 pass; search 156 sims, best score 0.8687 | dist_distplus: 0 pass, fuzz_ff_si: 243 pass |
| G05 | B | gain_1k_db -6.09–4.41; ac_peak_db 1.746–12.25; even_odd 0.2817–4.814; out_pk_v 0.0415–0.1487 | 3.5 | 0.060 (0.000) | 0 pass; search 235 sims, best score 0.0317 | dist_distplus: 0 pass, fuzz_ff_si: 278 pass |
| G06 | B | gain_1k_db 42.96–54.96; thd_pct 11.1–66.14; ac_peak_db 54.17–66.17 | 4 | 0.064 (0.000) | 0 pass; search 53 sims, best score 0.1954 | dist_distplus: 114 pass, fuzz_ff_si: 0 pass |
| G07 | B | gain_1k_db 15.11–27.11; ac_peak_db 22.69–34.69; even_odd 0.2003–5.133; out_pk_v 0.2827–1.216 | 4 | 0.052 (0.004) | 0 pass; search 123 sims, best score 0.1732 | dist_distplus: 0 pass, fuzz_ff_si: 1 pass |
| G08 | C | gain_1k_db 50.13–62.13; thd_pct 6.784–40.43; even_odd 0.006185–0.4363; out_pk_v 0.3778–1.625 | 4 | 0.068 (0.000) | 0 pass; search 51 sims, best score 0.1895 | dist_distplus: 0 pass, search 60 sims none, fuzz_ff_si: 0 pass, search 42 sims none |
| G09 | C | gain_1k_db 47.19–56.19; ac_peak_hz 468.1–1786; ac_peak_db 47.25–56.25 | 3 | 0.056 (0.012) | 0 pass; search 114 sims, best score 0.2583 | dist_distplus: 0 pass, search 69 sims none, fuzz_ff_si: 0 pass, search 50 sims none |
| G10 | C | gain_1k_db 45.06–57.06; thd_pct 6.063–36.14; ac_peak_db 50.82–62.82; even_odd 0.09433–2.418 | 4 | 0.060 (0.000) | 0 pass; search 51 sims, best score 0.1853 | dist_distplus: 0 pass, search 67 sims none, fuzz_ff_si: 0 pass, search 40 sims none |
| G11 | C | gain_1k_db 44.22–53.22; thd_pct 7.796–29.74; out_pk_v 0.7903–2.36 | 3 | 0.052 (0.004) | 0 pass; search 51 sims, best score 0.0811 | dist_distplus: 0 pass, search 43 sims none, fuzz_ff_si: 0 pass, search 44 sims none |
| G12 | C | gain_1k_db 49.4–59.9; thd_pct 15.04–71.71; ac_peak_hz 663.5–3164; ac_peak_db 50.29–60.79 | 3.5 | 0.052 (0.000) | 0 pass; search 118 sims, best score 0.3499 | dist_distplus: 0 pass, search 42 sims none, fuzz_ff_si: 0 pass, search 62 sims none |
| G13 | C | gain_1k_db 48.97–59.47; thd_pct 19.18–91.48; ac_peak_db 50.36–60.86 | 3.5 | 0.056 (0.016) | 0 pass; search 53 sims, best score 0.2508 | dist_distplus: 0 pass, search 42 sims none, fuzz_ff_si: 0 pass, search 51 sims none |
| G14 | C | gain_1k_db 50.27–60.77; thd_pct 15.78–75.23; ac_peak_hz 605.1–2885; ac_peak_db 50.47–60.97 | 3.5 | 0.056 (0.008) | 0 pass; search 114 sims, best score 0.3672 | dist_distplus: 0 pass, search 42 sims none, fuzz_ff_si: 0 pass, search 62 sims none |
| G15 | C | gain_1k_db 46.28–56.78; thd_pct 7.049–33.61; even_odd 0.01754–0.3618; out_pk_v 0.3481–1.247 | 3.5 | 0.056 (0.000) | 0 pass; search 51 sims, best score 0.122 | dist_distplus: 0 pass, search 65 sims none, fuzz_ff_si: 0 pass, search 42 sims none |
