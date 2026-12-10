"""Single visual system for every figure in the book (Instrument)."""

from __future__ import annotations

import warnings
from pathlib import Path

import matplotlib as mpl
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt

# --------------------------------------------------------------------------
# Palette (Instrument). The values come from styles/design/tokens.json, which
# mirrors the personal site's assets/css/tokens.css; when they change there
# they must change here, in styles/book.scss and in styles/book.tex.
# --------------------------------------------------------------------------
PALETTE = {
    "ink": "#0A0A0A",
    "muted": "#5A5A5A",
    "paper": "#FFFFFF",
    "surface": "#F7F7F7",
    "surface_strong": "#E3E3E3",
    "rule": "#D0D0D0",
    "grid": "#E3E3E3",
    "accent": "#C8102E",
    "accent_dark": "#990F2B",
    "olive": "#2E8B62",
    "steel": "#1F5FA8",
    # series
    "observed": ["#0A0A0A", "#4A4F57", "#8C8C8C"],
    "estimate": ["#C8102E", "#990F2B"],
    "realized": "#1F5FA8",
    # bands: 0 = outermost, 3 = innermost (cherry over white at 10/20/33/48 %)
    "bands": ["#FAE7EA", "#F4CFD5", "#EDB0BA", "#E58C9B"],
    "shocks": ["#0A0A0A", "#1F5FA8", "#C8102E", "#BE8C1F", "#2E8B62", "#8C8C8C"],
    "shock_linestyle": ["-", "--", "-.", ":", (0, (6, 2)), "-"],
    "shock_marker": ["o", "s", "^", "D", "v", "o"],
    # Fills for stacked charts (historical decomposition, FEVD): validated
    # with the dataviz palette checks (adjacent pairs, protan/deutan), with
    # white separators and a legend as the second signal.
    "fills": ["#1F5FA8", "#C8102E", "#BE8C1F", "#2E8B62", "#7A5BA8", "#8C8C8C"],
    "diverging": ["#990F2B", "#BD6A6D", "#D7AFAE", "#E6E6E6",
                  "#ACBDD2", "#678AB7", "#1B5499"],
    # Sombreados neutros: recesión en gris, ventana de pronóstico en el lavado
    # azul del sitio (la voz del "nowcast").
    "episodes": {"recession": "#EBEBEB", "forecast": "#EAF1FA"},
}

_APPLIED = False


def figsize(ratio: float = 0.58, width: float | None = None):
    """Figure size (width, height) in inches, with height = ratio * width.

    The width comes from Quarto, which sets `figure.figsize` per format: 7 in
    for the web and 4.5 in for the PDF. Chapters therefore never hardcode a
    width, and the same code produces a figure that fits each medium with the
    same point sizes.
    """
    if width is None:
        width = plt.rcParams["figure.figsize"][0]
    return (width, ratio * width)


def project_root(start: Path | str | None = None) -> Path:
    """Repository root: the folder that holds _quarto.yml."""
    current = Path(start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "_quarto.yml").exists():
            return candidate
    return current


def _register_fonts(root: Path) -> None:
    folder = root / "styles" / "fonts"
    if not folder.exists():
        warnings.warn(f"Fonts not found in {folder}.")
        return
    for file in sorted(list(folder.glob("*.ttf")) + list(folder.glob("*.otf"))):
        try:
            fm.fontManager.addfont(str(file))
        except Exception as exc:  # pragma: no cover
            warnings.warn(f"Could not register {file.name}: {exc}")


def patch_macropy() -> None:
    """Stop MacroPy from re-imposing its own style.

    MacroPy's plotting functions call `set_bse_style()`, which overwrites the
    rcParams (serif font, BSE palette) on every call. Here it is replaced by a
    no-op and its colour constants are pointed at the book palette, so that
    `styles/matplotlib.mplstyle` stays the single source of style.
    """
    try:
        from MacroPy import plots_kalman
    except Exception:
        return

    modules = [plots_kalman]
    for name in ("plots_uc", "plots_tvarsv"):
        try:
            modules.append(__import__(f"MacroPy.{name}", fromlist=[name]))
        except Exception:
            pass

    mapping = {
        "BSE_TEAL": PALETTE["ink"],
        "BSE_TEAL_SOFT": PALETTE["muted"],
        "BSE_ORANGE": PALETTE["accent"],
        "BSE_NAVY": PALETTE["steel"],
        "BSE_GRAY": PALETTE["muted"],
        "BSE_LIGHT": PALETTE["surface"],
    }
    for module in modules:
        if hasattr(module, "set_bse_style"):
            module.set_bse_style = lambda: None
        for key, value in mapping.items():
            if hasattr(module, key):
                setattr(module, key, value)


def use_style(force: bool = False) -> None:
    """Apply the book style to matplotlib. Idempotent."""
    global _APPLIED
    if _APPLIED and not force:
        return
    root = project_root()
    _register_fonts(root)
    sheet = root / "styles" / "matplotlib.mplstyle"
    if sheet.exists():
        plt.style.use(str(sheet))
    else:  # pragma: no cover
        warnings.warn(f"{sheet} not found; figures will use matplotlib defaults.")
    if "IBM Plex Sans" not in {f.name for f in fm.fontManager.ttflist}:
        warnings.warn("IBM Plex Sans is not registered; matplotlib will substitute a font.")
    mpl.colormaps.register(
        mpl.colors.LinearSegmentedColormap.from_list("instrument_div", PALETTE["diverging"]),
        force=True,
    )
    patch_macropy()
    _APPLIED = True
