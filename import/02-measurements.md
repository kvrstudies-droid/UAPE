# Chapter 2: Empirical Measurements

Subsequent chapters are partitioned at level-1 headings, optimized
independently by the closed-loop controller, and reassembled with
deterministic page breaks. Tabular inputs dropped into the import folder
arrive as native Typst tables with header repetition and span support.

## Settling-time summary

| Trial | Damping Ratio | Settling Time (s) | Overshoot (%) |
| :--- | :--- | :--- | :--- |
| T-01 | 0.14 | 4.82 | 41.2 |
| T-02 | 0.28 | 2.41 | 18.7 |
| T-03 | 0.45 | 1.63 | 6.9 |

The measured settling times decrease monotonically with the damping ratio,
matching the closed-form envelope $t_s \approx 4/(\zeta \omega_0)$ to within
the sensor resolution of the rig.
