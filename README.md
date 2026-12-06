# ENV-01: Surface Meteorological Conditions and Carbon Monoxide (CO) Accumulation Analysis (Aotizhongxin, 2016)

**Author:** Azumi C. Celo (`TUPM-26-1941`)  
**Program & Section:** Bachelor of Science in Electronics Engineering (BSECE 1D)  
**Institution:** Technological University of the Philippines – Manila  
**Course:** Computer Programming 1 – Final Engineering Data Science Project  
**Topic ID:** `ENV-01` (Thermal Inversion and CO Trapping)

## 1. Project Overview
This web application extends the Laboratory Activity 10 Flask authentication foundation into an interactive engineering data science platform. It processes hourly air-quality and surface meteorological measurements from the **Beijing Multi-Site Air-Quality Data Set (Aotizhongxin Station, 2016)** to examine how low surface temperatures and stagnant wind speeds associate with elevated ground-level Carbon Monoxide (CO) concentrations.

## 2. Dataset Details & Unique Filter
* **Dataset Source:** [Beijing Multi-Site Air-Quality Data Set (UCI Machine Learning Repository)](https://uci.edu)
* **License:** Creative Commons Attribution 4.0 International (CC BY 4.0)
* **Core Variables & Units:** `CO` (`μg/m³`), `TEMP` (`°C`), `WSPM` (`m/s`), `PRES` (`hPa`), `DEWP` (`°C`), and `timestamp` (`ISO-8601`)
* **Unique Filter Criteria:** `station == 'Aotizhongxin'` and `year == 2016` (`8,784` raw hourly rows; `8,649` validated observations after listwise deletion of `135` incomplete rows)
* **Comparison Groups:** Winter (`DJF`: Dec–Feb, `n = 2,170`) vs. Summer (`JJA`: Jun–Aug, `n = 2,167`)

## 3. Retained Activity 10 Foundation & New Features
* **Retained Foundation:** `app.py`, `models.py`, `forms.py`, `base.html`, `Flask-SQLAlchemy` (SQLite), `Flask-Login`, `Flask-WTF` CSRF protection, and salted password hashing (`werkzeug.security`).
* **New Enhancements:**
  * Modular 8-stage Python analytical pipeline (`analysis/pipeline.py`) using `Pandas`, `NumPy` (`ddof=1`), `SciPy`, `Matplotlib`, and `Plotly`.
  * Custom TUP crimson monochrome theme with CSS `@keyframes` and JavaScript parallax animations across **Sign Up**, **Sign In**, and **Sign Out** views.
  * Institutional `@tup.edu.ph` domain validation on registration and login forms.
  * Protected **Research Dashboard** (`/dashboard`) with pipeline regeneration controls, statistical tables, 3 high-DPI static PNG graphs, 2 playable Plotly HTML animations, CSV/JSON exports, and graceful `PipelineError` handling.

## 4. Repository Structure
```text
EDS_TUPM-26-1941_Celo/
├── analysis/
│   ├── __init__.py
│   └── pipeline.py
├── data/
│   └── PRSA_Data_Aotizhongxin_20130301-20170228.csv
├── outputs/
│   ├── animations/
│   │   ├── anim_1_monthly_scatter.html
│   │   └── anim_2_cumulative_trend.html
│   ├── static/
│   │   ├── static_1_co_histogram.png
│   │   ├── static_2_season_boxplot.png
│   │   └── static_3_temp_co_scatter.png
│   └── tables/
│       ├── analysis_results.json
│       └── cleaned_aotizhongxin_2016.csv
├── static/
│   ├── css/
│   │   └── style.css
│   └── images/
│       └── TUP.jpg
├── templates/
│   ├── 404.html
│   ├── about.html
│   ├── base.html
│   ├── dashboard.html
│   ├── home.html
│   ├── login.html
│   ├── logout.html
│   └── register.html
├── .env.example
├── .gitignore
├── README.md
├── app.py
├── forms.py
├── models.py
└── requirements.txt
```

## 5. Setup & Execution Instructions
1. **Clone the repository:**
   ```bash
   git clone https://github.com
   cd EDS_TUPM-26-1941_Celo
   ```
2. **Create and activate a virtual environment:**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure environment variables:**
   Copy `.env.example` to `.env` and set `SECRET_KEY` (if `.env` is omitted locally, `app.py` generates a runtime key via `os.urandom(24)`).
5. **Launch the Flask web application:**
   ```bash
   python app.py
   ```
   *(SQLite initializes `instance/app.db` automatically on first run.)*
6. **Register, Run Pipeline, and View Visualizations:**
   * Open `http://127.0.0.1:5000` in a browser.
   * Click **Sign Up** and register a new `@tup.edu.ph` account.
   * Click **Sign In** to enter the protected **Research Dashboard**.
   * Click **Refresh / Run Pipeline** to regenerate all statistics, static PNGs, and playable Plotly animations, and use the **Play / Pause** controls inside each interactive chart.

## 6. Key Analytical Findings & Limitations
* **Descriptive Metrics (`ddof=1`, `n = 8,649`):** `CO` mean = `1195.468 μg/m³`, median = `800.000 μg/m³`, sample SD = `1199.404 μg/m³`, IQR = `900.000 μg/m³`, skewness = `2.601`, with `858` upper IQR outlier episodes (`> 2750.000 μg/m³`).
* **Correlations:** `CO vs. TEMP` Pearson `r = -0.3674` | `CO vs. WSPM` Pearson `r = -0.3605`.
* **Seasonal Contrast:** Winter (`DJF`) mean `CO` (`1804.608 μg/m³`) is `2.31×` higher than Summer (`JJA`) mean `CO` (`782.833 μg/m³`).
* **Known Limitations:** Surface sensors measure near-surface temperature rather than vertical radiosonde profiles, establishing surface meteorological trapping associations rather than direct upper-air thermal inversions; winter CO elevation also reflects seasonal heating emissions, and `@tup.edu.ph` validation checks email domain format rather than live mailbox ownership.