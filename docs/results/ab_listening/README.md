# A/B listening files (T5, exploratory)

Written 2026-12-08. Exploratory listening material only: no session data is collected with it, and nothing here is
a reported result. Made by `python -m scripts.ab_listening` (no LLM call; the run records are only read).

**The WAV files are not committed** (they are derived from the DI recording `audio/demo1_di.wav`; `.gitignore`
excludes them). Run the script to regenerate them (about 1 minute; 13 files, 9.8 MB).

## How they were made

- Clip: `audio/demo1_di.wav`, first 8 s, DC removed, 5 ms fades, scaled to 0.3 V peak EMF at the pickup model
  (config `audio`: the dashboard's settings).
- Rendering: the same as the dashboard's demo sound (`pedal_agent.audio`: Checker harness netlist with the clip
  as source, ngspice 41 transient at the clip's rate, oversample 1 so hard fuzz can alias a little). The design
  of each step is the run record's candidate, unchanged.
- Each pair: two **simulated** steps of one accepted run, **same block chain, different values only**. B is
  always the accepted design (the design under review when the reviewer accepted).

## Which file is which

| Folder | Run | A | B (accepted design) | What differs | Checker A / B |
|---|---|---|---|---|---|
| `1_ts808/` | `20261203-205441-i-want-something-a-1f20` | step 3 (initial chain) | step 11 | `od_ts808` tone 0.50 → 0.33 (drive 0.4, level 0.5, Si diodes, C3 47 nF in both) | 5/5 / 5/5 |
| `2_distplus/` | `20261201-223752-i-m-looking-for-8957` | step 5 | step 6 | `dist_distplus` level 0.5 → 1.0 only (gain 0.2, Si, C4 47 nF, C7 4.7 nF) | 3/5 / 5/5 |
| `3_fuzzface/` | `20261201-224041-i-want-a-thick-b810` | step 3 (initial chain) | step 6 | `fuzz_ff_si` volume 0.4 → 0.7 and R5 8.2 k → 10 k (fuzz 0.85, QBC549C, C1 2.2 µF) | 3/5 / 5/5 |

Files in each folder:
- `A_stepNN_normalized.wav`, `B_stepNN_normalized.wav`: **level-normalized.** A and B have the same RMS level
  (one common factor then puts the louder peak at −1 dBFS). Loudness is removed; only the tone differs.
- `A_stepNN_not_normalized.wav`, `B_stepNN_not_normalized.wav`: **NOT normalized.** A and B are scaled by one
  common factor (the louder of the two peaks at −1 dBFS), so the circuit's real level difference is kept.
- `dry.wav` (top folder): the clip as fed to the pickup model, peak at −1 dBFS.

## Measured output levels (from `levels.csv`, written by the script)

| Folder | A peak / RMS (V) | B peak / RMS (V) | B − A (RMS) |
|---|---|---|---|
| `1_ts808/` | 0.2508 / 0.06803 | 0.2397 / 0.06466 | −0.4 dB |
| `2_distplus/` | 0.04977 / 0.01791 | 0.502 / 0.1798 | +20.0 dB |
| `3_fuzzface/` | 0.01639 / 0.007474 | 0.05815 / 0.02336 | +9.9 dB |

Notes for listening:
- `2_distplus/` is a control: only the output level knob changed, so the normalized A and B should sound almost
  the same, and the not-normalized A is about 20 dB quieter.
- In `3_fuzzface/` the not-normalized difference (+9.9 dB) is mostly the volume knob; the normalized pair shows
  what R5 (Q2 bias) changes in the tone.
- The files are named A/B by step, so listening with them is not blind. For a blind test, have someone else
  rename the files first.
