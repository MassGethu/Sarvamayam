# Canopy

**Wildlife AI that admits when it doesn't know.**

**[Try the demo](https://massgethu.github.io/Sarvamayam/)**: pick a photo or a sound and see what it says. It shows saved results from the real models.

Show most animal-recognition models something they've never seen and they'll confidently give you the wrong name. We wanted one that would just say "I don't know this one."

Give Canopy a camera-trap photo or a sound recording and it tells you one of four things: it knows the species, it doesn't recognise the animal, it's only noise, or it can't be sure. Then it groups the animals it didn't recognise, so you can spot something that keeps turning up.

![Canopy marking a wild dog as unfamiliar instead of guessing a name](docs/img/wild-dog.jpg)

*We never taught it wild dogs, so it doesn't pretend to know what this is.*

## Does it work?

Mostly! We hid ten species from training and tested on them. Canopy gave a wrong name to 5.2% of the unfamiliar animals in photos, compared with 15.7% for the usual confidence-score method. The catch is that it's cautious, so it also turns away more animals it should know.

All the numbers, including the ones where we lose, are in [results](docs/results.md).

## Run it yourself

You'll need Python 3.11. This runs the app on a small sample with made-up results, so you can click around without downloading the big models.

```bash
git clone https://github.com/MassGethu/Sarvamayam.git canopy && cd canopy
python3.11 -m venv .venv-core
source .venv-core/bin/activate
pip install -r requirements-core.txt
python -m scripts.data.make_smoke
python app/make_sample.py
python app/manage.py migrate
python app/manage.py runserver
```

Then open http://127.0.0.1:8000/sample/. To check your own photos and recordings, see [setup](docs/setup.md).

## Read more

- [How it works](docs/how-it-works.md)
- [Results and what it can't do yet](docs/results.md)
- [Full setup, tests and reproducing our numbers](docs/setup.md)
- [Slides](docs/slides/canopy.pdf)
- [Design notes and decisions](canopy-docs/README.md)
- [Photo, sound and model credits](docs/credits.md)

## Who made this

Aadarsh, Aryan, Prachi and Vani. We started it at Ooty Hacks 2026 and are entering it in [Hack Club Phantom](https://phantom.hackclub.com/).

Wild dog photo by Royle Safaris (CC BY-NC 4.0).
