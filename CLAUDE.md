# Macroeconometrics Book

## Objective

Develop a modern graduate-level textbook on applied
macroeconometrics using Python.

The book should bridge economic intuition, econometric theory,
computation, and empirical macroeconomic applications.

**Language: the first edition is written in Spanish.** Prose, headings, figure
labels and block labels are in Spanish; code, including its comments and
docstrings, is in English (see Figures). This file and the technical
scaffolding stay in English.

## Audience

Advanced undergraduate, MSc, beginning PhD students, central-bank
economists, policy economists and applied researchers.

Readers should know:
- undergraduate econometrics
- linear algebra
- probability
- basic Python

## Model reference

*Applied Bayesian Econometrics for Central Bankers* (Blake and Mumtaz, CCBS,
Bank of England, 2017) is the closest reference in spirit: applied, algorithm
first, written for people who have to produce results. This book aims at the
same usefulness, in Python, with uniform notation and somewhat more formality.

## Pedagogical philosophy

Models should be introduced as solutions to empirical problems.

Each chapter should generally follow:

1. Economic question
2. Motivation
3. Model
4. Statistical assumptions
5. Estimation
6. Economic interpretation
7. Python implementation
8. Empirical application
9. Diagnostics
10. Limitations
11. Extensions
12. Exercises

Do not present models as disconnected mathematical objects.

Whenever possible:

simple model -> limitation -> richer model

## Mathematical style

Use matrix notation when it simplifies the exposition.

Explain important equations in words.

Do not skip identification assumptions.

Separate clearly:
- model
- estimator
- identification assumptions
- computational algorithm

### Notation (fixed across the book)

- Vectors in bold (`\mathbf{y}_t`, `\mathbf{u}_t`) so they are not confused with
  GDP (`y_t`); matrices uppercase (`\Phi_\ell`, `\Sigma`).
- Lag matrices are `\Phi_1, ..., \Phi_p` (as in the 2023 slides); `B` is reserved
  for the stacked `k x n` matrix of the compact form, with the constant in the
  FIRST row. MacroPy stacks it last, so reorder when comparing with MacroPy.
  Reduced-form innovations are `u_t`, structural shocks `\varepsilon_t`, impact
  matrix `S`. Vectorised objects are lowercase: `y = vec(Y)`, `b = vec(B)`,
  `u = vec(U)`.
- Reduced form: `\mathbf{y}_t = c + \Phi_1 \mathbf{y}_{t-1} + ... + \Phi_p \mathbf{y}_{t-p} + \mathbf{u}_t`,
  `\mathbf{u}_t ~ N(0, \Sigma)`; compact form `Y = XB + U` with `k = np + 1`.
- Bayesian objects follow Blake and Mumtaz: prior `b ~ N(b_0, H)`,
  `\Sigma ~ IW(S_0, \nu_0)`; Minnesota hyperparameters `\lambda_1` to
  `\lambda_4` and `\delta_i`.
- State space (chapters 7 to 10): state `\boldsymbol{\alpha}_t`, measurement
  `\mathbf{y}_t = Z \boldsymbol{\alpha}_t + \mathbf{e}_t` with `\mathbf{e}_t ~ N(0, R)`,
  transition `\boldsymbol{\alpha}_t = \mathbf{c} + F \boldsymbol{\alpha}_{t-1} + \mathbf{w}_t`
  with `\mathbf{w}_t ~ N(0, Q)`; filtered/smoothed moments `\mathbf{a}_{t|s}`,
  `P_{t|s}`; innovation `\mathbf{v}_t`, covariance `\Omega_t`, gain `K_t`.
  `F` coincides with the companion matrix; `Q` doubles as the SVAR rotation
  of chapter 4 (documented in the appendix). Trend-cycle model: `\tau_t`, `g_t`,
  `c_t` with shocks `\eta_t`, `\zeta_t`, `\varepsilon_t`.
- `appendices/a-notacion.qmd` is the single source of truth; update it when a
  new symbol appears.

## Computational philosophy

Python is the primary language.

Code should illuminate the econometrics rather than replace it.

Three levels may be used:

1. equations / algorithm
2. transparent NumPy/Pandas implementation
3. high-level MacroPy implementation

Avoid unnecessarily long code blocks. Keep code lines at or under 64
characters: that is exactly what fits the PDF column at the current mono size.
Longer lines wrap (fvextra in the PDF, `code-overflow: wrap` on the web) and
the continuation reads badly.

Forecast bands: say the level explicitly and keep it across chapters.
Frequentist chapters report a single 95 % interval; the Bayesian chapters report
68 % and 95 % posterior quantiles. The 68 % convention of the SVAR literature
(Sims and Zha, 1999) is discussed in @sec-var-pronostico, not used by default.

`Cuidado` blocks are at most 120 words. Anything longer belongs in the running
text.

Standard topics the book does not develop (lag selection, residual diagnostics,
unit roots and cointegration) live in one "Otros temas" section per chapter:
criteria, good practice and where to study them.

Syntax highlighting: `styles/instrument.theme` (monochrome plus cherry, as the
site's `chroma.css`: cherry keywords, semibold ink function names, support-blue
strings, grey italic comments) on a light panel in both formats.

MacroPy is pinned to 0.1.11 in `pyproject.toml` (and in `uv.lock`); the book
depends on its API and its behaviour. Chapters 7 and 8 do not use MacroPy's
state-space code: they implement everything in `macrobook` (transparent
NumPy) and cross-check against `statsmodels` in the text. The Gibbs sampler of
`macrobook.uc` was validated offline against MacroPy 0.3.3's `UCTrendCycle`
(precision-based sampler, the author's MATLAB toolbox port): posterior means
within Monte Carlo error and WAIC within 0.2 on US GDP, with and without the
pandemic scales.

## Figures

Figures should use a common Matplotlib style defined in:

styles/matplotlib.mplstyle

Figures should be publication quality.

Do not manually specify styling independently in individual scripts.

**All code in the book is written in English**: identifiers, comments and
docstrings, in the chapters and in the package. Prose, figure labels and block
labels stay in Spanish.

Every chapter that draws starts with:

```python
from macrobook import use_style, PALETTE, charts
use_style()
```

`use_style()` registers the fonts, applies the style sheet and neutralises
MacroPy's own `set_bse_style()`, which otherwise overwrites the rcParams on
every call to its plotting functions.

Recurring figures (fan charts, IRF grids, stacked decompositions, prior vs
posterior, traces, unit circle) have helpers in `code/python/macrobook/charts.py`.
Extend that module instead of restyling inside a chapter. VAR mechanics (lag
matrix, OLS, companion, roots, Wold weights, forecasting, simulation) live in
`code/python/macrobook/var.py`; identification, impulse responses, FEVD,
historical decomposition, bootstrap bands and local projections live in
`code/python/macrobook/svar.py`; the Minnesota prior, the Gibbs sampler and the
predictive density live in `code/python/macrobook/bvar.py`; the linear
Gaussian state-space toolkit (Kalman filter with missing data and
time-varying `Z`/`Q`, smoother, Carter-Kohn simulation smoother, the
precision-based smoother/sampler of Chan and Jeliazkov with its banded
Cholesky and integrated likelihood, companion and stationary-covariance
helpers) lives in `code/python/macrobook/state_space.py`; the trend-cycle
machinery (HP, Hamilton and Beveridge-Nelson filters, the UC model in
state-space form, Clark's MLE with several starting points, the calibrated
priors, the Gibbs sampler with the pandemic variance scales and a choice of
state sampler (`precision`, the default, or `carter-kohn`), WAIC,
conditional forecasts and the Harding-Pagan dating rules) lives in
`code/python/macrobook/uc.py`; forecast construction and evaluation (iterated and direct AR forecasts for the average of the next h periods, the recursive or rolling pseudo out-of-sample loop, Diebold-Mariano with the HLN correction, Clark-West, PIT, log score and CRPS, the two-piece normal of fan charts, the Azzalini-Capitanio skewed t fitted to quantiles, and Waggoner-Zha and structural conditional forecasts of a VAR) lives in `code/python/macrobook/forecast.py`; FRED-MD loading
(transformation codes and groups), features, direct targets, the six forecasting
models, time-ordered tuning, the expanding-window backtest, the Diebold-Mariano
test and grouped permutation importance live in `code/python/macrobook/ml.py`.

**Figures never hardcode a width.** Quarto sets `figure.figsize` per format
(7 in for the web, 4.5 in for the PDF) and chapters call
`figsize(ratio)` from `macrobook`, which returns `(width, ratio * width)`. Both
formats then draw at their own physical size with the same 8.5 pt type, and the
web shows the figure at the full width of the text column. `styles/matplotlib.mplstyle`
deliberately does not set `figure.figsize`.

Stacked decompositions use `PALETTE["fills"]`, not `PALETTE["shocks"]`: see
`styles/design/NOTAS-IMPLEMENTACION.md` for why. Figures are labelled in IBM
Plex Sans; the shock palette is ink, support blue, cherry, amber, green, grey,
with line styles and markers as the second signal.

## Content blocks

Eight blocks, and only these eight:

| Block | Syntax | Cross-reference |
|:------|:-------|:----------------|
| Supuesto | `::: {#cnj-name}` with `## Title` | `@cnj-name` |
| Definición | `::: {#def-name}` | `@def-name` |
| Resultado | `::: {#thm-name}` / `prp-` / `lem-` / `cor-` | `@thm-name` |
| Algoritmo | `::: {#alg-name}`, caption as the last paragraph | `@alg-name` |
| Ejemplo | `::: {#exm-name}` | `@exm-name` |
| Ejercicio | `::: {#exr-name}` | `@exr-name` |
| Intuición | `::: {.intuicion}` | none |
| Cuidado | `::: {.cuidado}` | none |

Solutions go in `::: {.solucion}` right after the exercise. Chapter-opening
components: `::: {.pregunta}`, `::: {.aprendizajes}`, `::: {.datos-usados}`;
chapter closing: `::: {.ideas-clave}`, `::: {.lecturas}`.

Code tab titles inside `::: {.panel-tabset}` use level-4 headings (`####`).

Chapter-closing headings (`## Ideas clave`, `## Lecturas recomendadas`,
`## Ejercicios`) carry `{.unnumbered}`.

Chapter 0 simulates almost everything (fixed seeds) and uses the US CPI (NSA,
with the October 2025 gap left in place) and the PCE price index; chapter 1 opens
with four FRED series (daily USD/EUR, monthly unemployment NSA, monthly fed funds,
quarterly real GDP SA) and seasonally adjusts Peru's quarterly GDP (BCRP
`PN02538AQ`, NSA) and US GDP NSA (`ND000334Q`, only from 2002) with X-13;
chapter 2 uses US real GDP growth (`GDPC1`) and PCE inflation (`PCEPI`),
quarterly, estimated on 1960Q1-2019Q4, with 2020-2023 held out (it also holds the
AR(1) Gibbs sampler moved from chapter 0); chapters 3, 4 and 5 share the
Stock and Watson (2001) system (inflation, unemployment and fed funds,
1960Q1-2000Q4, four lags; chapter 3 refits it to 1998Q4 to forecast 1999-2000)
and chapter 4 adds Blanchard and Quah (1989), so that the reduced-form,
structural and Bayesian results can be checked against published numbers. The
Peruvian VAR (BCRP inflation and policy rate, 2003Q4-2017Q4) is exercise 3.7,
and chapter 4 extends it with activity in its own exercise. Prose writes
quarters as 1960T1; code keeps pandas' 1960Q1. `code/python/build_us_data.py`
rebuilds the US CSVs (the replication
samples and the FRED files) and `code/python/build_peru_data.py` the Peruvian ones,
always from `data/raw/`. The Uhlig (2005) sample is kept in `data/raw/` for the
sign-restriction replication; no chapter reads it yet.

Chapter 6 evaluates point and density forecasts with US real GDP growth and
PCE inflation (quarterly, annualised, 1960Q1-2019Q4, recursive origins from
1984Q4, the design of chapter 2), with the average of the next h quarters as
the target; it compares iterated and direct AR(4) forecasts, applies
Diebold-Mariano and Clark-West against the chapter-2 rivals (historical mean
for growth, the four-quarter average for inflation) and evaluates Gaussian
one-step densities with the PIT, log score and CRPS (recursive against a
20-year rolling window: the Great Moderation makes the recursive bands too
wide). Growth-at-risk replicates Adrian, Boyarchenko and Giannone (2019) with
the quarterly NFCI (`nfci` column of `us_quarterly.csv`, 1971Q1-2019Q3) and
skewed-t fits at three dates. The density forecast that used to be section
5.7 lives here (section 5.7 keeps a one-paragraph bridge): the Peruvian
macro-fiscal BVAR of the MA_2026 session 1 (export prices, GDP and general
government revenue, year-on-year growth, `peru_macrofiscal.csv`, VAR(2),
Minnesota lambda1 = 0.2 and delta = 0.5, estimated 2002Q2-2017Q4 and
forecast for 2018-2019), a two-piece-normal balance of risks on its GDP
density and an adverse export-price scenario solved both with Waggoner-Zha
and as a structural scenario (only the external shock), after
Antolin-Diaz, Petrella and Rubio-Ramirez (2021). Nowcasting is deliberately
left out for now (the owner's decision). Interpretive prose is guarded with
`assert`s.

Chapter 7 uses monthly PCE inflation (`1200 dlog`, January 1960 to July
2026, T = 799) for the local level model: at the quarterly frequency the
signal-to-noise ratio is 0.8 and the filtered trend tracks the series, at the
monthly one it is 0.11 and the filter has something to filter (the quarterly
fit is still computed for a remark in the text). It also uses US real GDP
growth 1960Q1-2019Q4 (the AR(2) likelihood check) and the four coincident
series of Stock and Watson (1989) from the FRED-MD panel (one-factor model by
MLE), with the monthly NBER indicator (`USREC`, in `us_monthly.csv`) for
shading. Section 7.7 derives the precision sampler, checks it against the
smoother, the Kalman likelihood and Carter-Kohn draws on the local level
model (asserts), and chapter 8's Gibbs uses it with the cycle eliminated
(Grant and Chan, 2017): same posteriors as Carter-Kohn within Monte Carlo
error, about three times faster. Chapter 8 uses US real GDP 1947Q1-2026Q2 in 100 log, the CBO
potential (`GDPPOT`, column `potential` of `us_quarterly.csv`) and the
quarterly NBER indicator (`USRECQ`, column `recession`) as external
benchmarks, and Peru's quarterly GDP from 1979Q1 (the raw BCRP file now starts
there; chapter 1 slices it to 1996 so its results are unchanged), seasonally
adjusted with X-13 inside the chapter. Both chapters state their samples in
the prose from executed code. Chapter 8 runs four Gibbs samplers (6000
sweeps each, under half a minute per model with the precision sampler) and
two multi-start MLEs, so a full re-execution takes three to four minutes;
its interpretive prose is guarded with `assert`s (the lowest 2021-2022 gap,
the smallest Clark amplitude, the Beveridge-Nelson sign and size, the
three Peruvian likelihood corners, the first four Peruvian peaks, the
within-year dispersion pattern of the conditional forecast). The
Beveridge-Nelson AR(2) is fitted up to 2019Q4 (the pandemic quarters halve
the OLS coefficients). The Peruvian fan chart draws its bands from a normal
approximation by horizon with the dispersion smoothed over three quarters,
as the session-5 slides do (`plot_fan_chart(method="normal", smooth=3)`),
because hard annual-average restrictions make the raw quantiles saw-toothed
within each year; the text says so.

Chapter 11 uses the FRED-MD panel (vintage 2026-07, `data/raw/fredmd_2026-07.csv`,
sample 1960-03 to 2025-09, series with gaps dropped), which `build_us_data.py`
writes to `data/processed/fredmd_panel.csv` together with CPI inflation. Its
pseudo out-of-sample forecasts take about ten minutes, so
`code/python/build_ml_backtest.py` writes them to `data/processed/ml_backtest.csv`
and `ml_hyperparameters.csv`, and the chapter only reads those files. Rerun the
script whenever the panel, `macrobook.ml` or the design change. The chapter
guards its interpretive prose with `assert`s (which groups matter, which
coefficients the lasso keeps): if a rerun changes them, the render fails
instead of printing a sentence that is no longer true.

## Chapter 0 (preliminaries)

`chapters/00-preliminares.qmd` is a guided review of the Python, linear algebra
and probability the other chapters assume. Every section ends by linking to
where the tool is used, and every chapter's **Requisitos previos** line links
back to the relevant section. Keep both directions in sync when a chapter adds a
new prerequisite: add the tool to chapter 0 and to its map table (section 0.1).

Quarto numbers book chapters from 1 and treats 0 as "unnumbered", so chapter 0
is numbered by hand:

- The heading is
  `# [0]{.chapter-number}&nbsp; [Title]{.chapter-title} {#sec-prelim .unnumbered .capitulo-cero}`
  and each level-2 heading carries its number:
  `## [0.4]{.header-section-number} Title {#sec-prelim-x .unnumbered}`.
  In HTML this reproduces the markup of a numbered chapter. In LaTeX,
  `filters/blocks.lua` (the `Header` function) turns them into a numbered
  `\chapter` with the counter at -1 ("Capítulo 0") and numbered `\section`s.
- Links into chapter 0 are explicit Markdown links,
  `[texto](00-preliminares.qmd#sec-prelim-x)`, never `@sec-prelim-x`: Quarto does
  not index sections of an unnumbered chapter. Inside chapter 0, links to other
  chapters also use explicit links, so the text reads the same in both formats.
- Figures may be labelled (`fig-prelim-*`): both formats number them "Figura 1,
  2, ...". Equations must **not** be labelled (HTML gives "(1)", the PDF
  "(0.1)"), and exercises are a plain numbered list with `.solucion` divs, not
  `#exr-` blocks, for the same reason.

The running example is the AR(1), the one-variable VAR: every tool is applied to
it before the main chapters apply it to matrices.

## Numbers in the prose

Every number in the text must come from executed code. When a number would only
clutter the page as printed output, compute it in a cell with `#| include: false`
and quote it inline with `` `{python} f["key"]` `` (chapter 1's stylized facts do
this). Format negative numbers with a real minus sign (U+2212).

Never put an inline `{python}` expression inside `$...$`. Quarto escapes
the decimal point of the result as `\.`, which TeX reads as a dot accent:
`$\phi_1 = 1\.26$` prints "126". Close the math before the value:
`$\phi_1 =$ `` `{python} f["phi1"]` ``.

## Known typesetting quirks

- In the PDF, math operator names containing "ct" (e.g. `\arctan`) render the
  "ct" as a ligature glyph from the math font. Avoid them or give the operator
  font `Ligatures=NoCommon` if one becomes necessary.
- Inline code that is long and unbreakable stretches justified lines in the PDF;
  put code longer than about 30 characters in a code block instead.
- The PDF needs the Spanish hyphenation patterns (`texlive-lang-spanish`, or
  `tlmgr install hyphen-spanish` in TinyTeX). Without them LuaLaTeX does not
  hyphenate at all and long words run into the margin.
- Tables and printed output wider than the text block (324 pt, about 64
  mono characters) run into the margin. Transpose wide DataFrames, split
  long `print` lines, and break wide display equations with `aligned` or
  `gathered`.

## Reproducibility

Every empirical result should be reproducible from code.

Raw data should never be modified manually.

Use:

data/raw/
data/processed/

Generated figures belong in:

figures/generated/

Chapters execute with `execute-dir: project`, so paths are relative to the
repository root. `freeze: auto` caches chapter output; commit `_freeze/` when a
chapter's results are stable.

Build (the environment is managed with uv; `pyproject.toml` + `uv.lock`):

```bash
uv sync                         # creates .venv with Python 3.11 and macrolibro
uv run quarto preview           # web
uv run quarto render --to pdf   # PDF (LuaLaTeX; `quarto install tinytex` if needed)
```

Always call Quarto through `uv run` (or with `.venv` activated): Quarto starts
the Jupyter kernel from whatever `python3` is on PATH, and the system one has
no jupyter.

## Writing style

Precise, concise and intuitive.

Avoid unnecessary jargon.

Do not sacrifice econometric rigor for simplicity.

Use economic examples whenever possible.

The tone should resemble a professor explaining the material
carefully rather than a reference manual.

Spanish specifics: "usted" is avoided; address the reader directly and sparely.
Do not use the em dash.

## Source material

Legacy slides, MATLAB programs, Python scripts and notes are stored
under archive/.

These files are SOURCE MATERIAL.

Do not automatically reproduce their organization or wording.

Extract useful:
- explanations
- equations
- examples
- algorithms
- exercises
- empirical applications

and rewrite them into a coherent textbook.

`archive/` is git-ignored and temporary: it will be removed once the extraction
is done. It is not a dependency of the build.

**Warning about `archive/VAR/2026/_archivo_version_mensual/`:** those notebooks
used MacroPy's block-exogeneity mask inverted (see their `LEEME.md`), so every
result estimated with `b_exo` there is wrong. Reuse the explanations, never the
numbers or the figures.

## Cover and social card

The PDF cover is drawn in TikZ inside `styles/book.tex` (`\maketitle` is
redefined): grey canvas, a white module with a hairline, the kicker in mono
blue, title and subtitle in Plex Sans, a fan-chart motif and a readout strip
(format, licence, code licence, build date). The same motif is an inline SVG at
the top of `index.qmd` for the web. To change the title or the author, edit the
`\inportada*` macros. The 1200 x 630 social card is
`styles/design/tarjeta-social.html`, rendered to `styles/social-card.png` by
`scripts/tarjeta_social.py` (Playwright); `_quarto.yml` points `book.image` at
it with `open-graph` and `twitter-card` on.

## Design system

The visual system is "Instrument", the personal site's system (December 2026);
see `styles/design/README.md`. Tokens live in `styles/design/tokens.json`,
which mirrors the site's `assets/css/tokens.css` and adds what the book needs;
the deliberate deviations between web and PDF, and the LaTeX traps met on the
way (tracked fonts inside TikZ nodes, babel's `bidi=basic`, `\chapapp`), are in
`styles/design/NOTAS-IMPLEMENTACION.md`. Change a colour or a size there first,
then in `book.scss`, `book.tex`, `matplotlib.mplstyle` and `style.py`. Fonts:
IBM Plex Serif (text), Plex Sans (headings, labels, figures), Plex Mono (code
and every label: uppercase, tracked 0.06 em) and STIX Two Math (PDF math), all
vendored in `styles/fonts/` as TTF plus woff2, SIL OFL.
