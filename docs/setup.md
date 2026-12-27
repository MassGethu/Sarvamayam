# Setup

Needs Python 3.11. This runs the app on small sample data, with made-up decisions that are clearly marked.

```bash
git clone https://github.com/MassGethu/Sarvamayam.git canopy && cd canopy
python3.11 -m venv .venv-core
.venv-core/bin/pip install -r requirements-core.txt
.venv-core/bin/python -m scripts.data.make_smoke
.venv-core/bin/python app/make_sample.py
.venv-core/bin/python -m tests.fixtures.ghost.make_artifacts
.venv-core/bin/python app/manage.py migrate
.venv-core/bin/python app/manage.py runserver
```

Open http://127.0.0.1:8000/sample/ and http://127.0.0.1:8000/ghost/. The full Nilgiris results are not in the repository, because of their size and the media licences. Checking your own file also needs the model environments: see [app/README.md](../app/README.md), [canopy/vision/README.md](../canopy/vision/README.md) and [canopy/audio/README.md](../canopy/audio/README.md).

**Reproduce the numbers** once the data is built ([scripts/data/NILGIRIS.md](../scripts/data/NILGIRIS.md)):

```bash
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml
for i in 0 1 2 3 4; do .venv-core/bin/python -m canopy.evaluation.rotate --config configs/nilgiris.yaml --index $i; done
.venv-core/bin/python -m canopy.evaluation.rotate --config configs/nilgiris.yaml --summarise
.venv-core/bin/python -m canopy.evaluation.stage --config configs/nilgiris.yaml
```

**Tests:** `.venv-core/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio`
