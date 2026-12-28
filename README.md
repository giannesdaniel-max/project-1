# ChemEng Labs

This is a Streamlit app I wrote for Chemical Engineering Laboratories I. You enter the measurements from the lab sheet, the app runs the calculations, shows the plots, and can export a Word report.

This branch (`no-ai`) is the copy that runs without AI or Gemini. There is no comment button and no API key.

The screens are in Greek, same as the course material.

## Labs in the app

Labs 1 and 4 are not in this repo. The five exercises that are here:

- **Lab 2, boiling and condensation.** R-141b on the H655 unit. Boiling curve against Rohsenow, critical heat flux, and condensation on the coil.
- **Lab 3, fluidized bed.** Sieve analysis and Sauter mean diameter, pressure drop across the bed, and minimum fluidization velocity compared with Ergun and Wen-Yu.
- **Lab 5, heat exchanger.** 1-2 shell-and-tube exchanger. Time to steady state, then heat duties, corrected LMTD, and Kern film coefficients and pressure drops.
- **Lab 6, fluid mechanics and pumps.** Station A calibrates the rotameter, orifice, and current meter, then looks at pipe losses and the Darcy friction factor. Station B is centrifugal pumps in single, series, and parallel duty, including NPSH and cavitation. Station C is the diaphragm and gear pumps.
- **Lab 7, heat transfer coefficient.** Heated cylinder in cross-flow air. Experimental $h$ from the heater power, and a theoretical $h$ from the Nusselt correlation in `labs/lab7_heat_transfer.py`.

Each lab page opens with zeros. There is a button that loads sample numbers if you only want to see the calculation path. You can also download the measurement tables as JSON or CSV and load them again after a refresh. After a successful run you can download a `.docx` with the tables, plots, and worked substitutions.

## Run it

Python 3.11 or 3.12 is enough. CI uses 3.12.

```bash
python -m venv .venv
```

Activate the environment (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Linux or macOS), then:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Streamlit usually opens the app at `http://localhost:8501`.

## Tests

```bash
pip install pytest
python -m pytest
```

GitHub Actions runs those tests on Python 3.12 and then `pip-audit` on `requirements.txt`.

## Where the code sits

- `app.py` — home page and lab navigation
- `views/` — Streamlit page for each lab
- `labs/` — calculations, plots, and Word reports
- `utils/` — Word formatting and input checks
- `tests/` — regression tests

The home page has a short terms-of-use note. The app is there to check the numbers. The report you hand in is still yours.

The source is under the copyright notice in `LICENSE`. Copying, redistribution, or commercial use needs the author's permission.
