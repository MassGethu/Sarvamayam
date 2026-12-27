# Results

Tested on Nilgiris species: 3,208 photos and 1,807 recordings. Whole species were hidden from training to see how Canopy treats animals it has never met. The baseline is the usual method, trusting the model's confidence.

| Main test (10 hidden species) | Photos: Canopy | Photos: baseline | Sound: Canopy | Sound: baseline |
|---|---|---|---|---|
| Unfamiliar animals wrongly called known (lower is better) | **5.2%** | 15.7% | **18.9%** | 29.7% |
| Right species, when it names one | **98.3%** | 96.0% | **95.8%** | 93.0% |
| Known animals accepted as known | 60.0% | **72.6%** | 68.2% | **74.1%** |
| AUROC, known against unfamiliar | **0.818** | 0.811 | 0.801 | **0.811** |
| Purity of the groups it finds | 99.3% | | 96.5% | |

**Is that one lucky split?** We repeated everything five times, so that every species with enough files was hidden once:

| Mean of five folds | Photos: Canopy | Photos: baseline | Sound: Canopy | Sound: baseline |
|---|---|---|---|---|
| Unfamiliar animals wrongly called known | **5.8%** | 21.9% | **5.1%** | 12.0% |
| Right species, when it names one | **99.4%** | 97.5% | **96.7%** | 94.3% |

**The trade-off:** Canopy is careful, so it turns away more known animals than the baseline does. In a forest survey, a false name costs more than a second look.

Every number comes from evaluation code and is shown on the app's Evaluation page, including the ones where the baseline wins. Thresholds and settings were chosen on validation data, never on the test data.

## What it can't do yet

- "Never taught" means our classifier, thresholds and groups never saw the species' labels. The public models underneath (BioCLIP 2, Perch 2.0) may have met it in their own training, so a species new to them could be harder.
- Two animals calling at once: it found both in 16 of 100 mixed clips.
- Sound groups are less reliable than photo groups. Agreement with the true species ranged from 0.09 to 0.82 (ARI) over the five folds.
- Photos and recordings come from different events, so evidence from the two is not combined for the same animal.
- Blurred, dark or partly hidden photos were not tested separately.
- Naming a group records a person's decision. It does not retrain the model.
- "Unfamiliar" means not in our reference set. It never means a new species.
