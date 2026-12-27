# How Canopy works

```text
photos, recordings, tables
  -> clean and check files, remove duplicates
  -> split by session, with whole species hidden
  -> photos: MegaDetector finds animals, BioCLIP 2 describes them
     sound:  Perch 2.0 describes each few seconds
  -> gates: quality -> noise -> species probability, margin and distance
  -> known / unfamiliar / noise / unsure, with the reasons
  -> group the unfamiliar ones and rank the groups for people to review
```

- **Explained:** each verdict shows the checks it went through, their limits and the closest known examples.
- **Learns from a few examples:** in tests, five example photos were enough to recognise 80% of wild dog detections.
- **Works offline** on a laptop CPU. No cloud, no paid API.

![The discovery map with the wild dog group open](img/map.jpg)

*Canopy grouped 90 unfamiliar detections from 54 sources by itself. Checking the hidden labels afterwards showed that all 90 are wild dogs.*

![A white-throated kingfisher recording recognised, with the sound strip and the checks](img/sound.jpg)

## The Ghost Population

Are animals disappearing, or did the survey change? Canopy corrects the organisers' synthetic survey for effort and detector changes, then plans which sites to visit within the budget.

- When it calls a loss real, it is right **79%** of the time, against **39%** for raw counts. It also finds more of the real losses: 59% against 55%.
- It links the four survey waves: a species present in one wave usually still is in the next. That cut the error in its presence estimates by about a third.
- Its ranges held the true value in **55 of 60** region and wave checks.

![Raw detections against corrected presence for three regions](img/ghost.jpg)

## Where things are

| Folder | What it holds |
|---|---|
| `canopy/` | The pipeline: ingest, split, audio, vision, decisions, groups, evaluation, and `ghost/` |
| `app/` | The Django app |
| `configs/` | Dataset settings, including every chosen value |
| `canopy-docs/` | [Design](../canopy-docs/CONTEXT.md), [file formats](../canopy-docs/CONTRACT.md), [evaluation plan](../canopy-docs/EVALUATION.md), [decisions and why](../canopy-docs/DECISIONS.md), [demo script](../canopy-docs/demo.md), work logs |
| `tests/` | Tests, also run by GitHub Actions |
