---
title: Route Atlas
emoji: 🌐
colorFrom: blue
colorTo: gray
sdk: gradio
sdk_version: "6.34.0"
python_version: "3.11"
app_file: app.py
suggested_hardware: cpu-basic
---

# Route Atlas

Compare SEAL and WalkPool on any two different catalog airports, then reveal whether a zero-stop
connection was recorded in the historical snapshot. Run `28beba1ffd1eaeea` serves live CPU inference.
The staged Space ships with both verified model checkpoints.

Use `python app.py` to launch locally with Python 3.11 and the pinned requirements.
The Gradio endpoints are `/pairs`, `/compare` and `/reveal`. Use integer IDs from the
`airports` list in `/pairs`. Its separate `pairs` list defines the held-out benchmark.
Other predictions are exploratory and may involve training examples.

## Data attribution

The historical airport, airline and zero-stop route records come from the
[OpenFlights snapshot packaged on Kaggle](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets).
OpenFlights identifies its databases as [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
and individual contents as [DbCL 1.0](https://opendatacommons.org/licenses/dbcl/1-0/).
Its route feed stopped updating in June 2014. [OpenFlights data and licensing](https://www.openflights.org/data#license)

Airport names, coordinates and runway details may include public-domain
[OurAirports downloads](https://ourairports.com/data/). The historical route labels and
carrier listings remain from the OpenFlights snapshot.

This staged repository contains a derived airport catalog, a visible graph and historical
answer records. Review ODbL attribution, share-alike and source-access terms and check the
Kaggle repackaging terms before public use or redistribution. The records support historical
comparison only.
