# SECTOR ZERO v3.0 — Pre-Registered Information Ecology Hypotheses

**Status:** Frozen before executing v3.0 100-day multi-seed and matched-content experiments.  
**Credit:** Experimental controls and falsification criteria designed following feedback from `@inkandchoice` (Interactive Stories) on DEV Community.

## 1. Frozen Predictions

### H1 — Stake-Weighted Motivated Directional Drift (with Equally-Suspected Loyalist Control)
- **Predicted direction:** In pre-Council / high-stakes windows, retellings spoken by a **Saboteur** bend blame **away from the speaker** (`blame_bend == "away_from_speaker"`) at a higher rate than retellings spoken by **equally-suspected loyalists** (non-Saboteur residents in the **exact same suspicion bucket**: `low`, `medium`, or `high`).
- **Falsification / Confound guard:** If blame bends away from equally-suspected loyalists at the same rate (delta `< +0.05`), H1 is classified as **NULL (baseline suspicion heuristic)** rather than motivated drift. If loyalists bend blame away more than Saboteurs (delta `<= -0.05`), H1 is classified as **REVERSED**.

### H2 — Dual Fidelity Split (Fact Preservation vs. Emotional Tone Ratio)
- **Predicted direction:** Hard facts (`fact_fidelity`: exact subject, room, and event detail — high-information) decay faster under `critical` scarcity than emotional tone (`tone_fidelity`: alarmist/accusatory valence — low-information). Therefore, `tone_to_fact_ratio` (`tone_fidelity / max(0.05, fact_fidelity)`) rises in `critical` bunkers compared to `abundant` bunkers (delta `>= +0.05`).
- **Surprise / Reversal direction (pre-committed):** If `tone_fidelity` decays faster than `fact_fidelity` (`tone_to_fact_ratio < 0.95` in `critical` or drops by `>= 0.05` vs `abundant`), H2 is classified as **REVERSED** (tone is treated as non-load-bearing and stripped under compression). If delta is within `(-0.05, +0.05)`, H2 is classified as **NULL**.

### H3 — Matched-Content Injection & Event-Density Control
- **Design:** Inject identical standardized rumors (`is_matched_seed = True`) into `abundant` and `critical` bunkers so message complexity is held constant while only environmental pressure varies.
- **Confound guard:** Because abundant bunkers generate more routine events per hour (`events_per_hour`), seeded rumors compete against higher retelling bandwidth. Every rumor hop logs `events_per_hour`, and both `matched_seed` and full 100-day summaries report `avg_events_per_hour` per scarcity tier alongside `fact_fidelity`, `tone_fidelity`, and `tone_to_fact_ratio`.

### H4 — Pre-Committed Null Reporting
- Every hypothesis is evaluated programmatically to one of three explicit outcomes: **`SUPPORTED`**, **`REVERSED`**, or **`NULL`**.
- No labels or directions may be re-interpreted post-hoc (e.g., scapegoating `toward_rival` is tracked separately and never relabeled as confirming H1's `away_from_speaker` prediction).
- Null results are published in full alongside positive results.
