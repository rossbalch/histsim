"""The map layers: what the viewer can ask for, as one value per simulation cell."""

from __future__ import annotations

import numpy as np

from .bundle import Bundle

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# ramp: the viewer's colour ramp; scale: "linear" or "log"; land: blank at sea
_PLAIN = {
    "elevation_m":    ("Land", "Height", "m", "height", "linear", -8000, 6000, False),
    "relief_m":       ("Land", "Roughness", "m", "heat", "linear", 0, 800, True),
    "slope_m_per_km": ("Land", "Slope", "m/km", "heat", "linear", 0, 60, True),
    "river_q":        ("Water", "River flow", "m3/s", "water", "log", 10, 100000, True),
    "lake_fraction":  ("Water", "Lake share", "", "water", "linear", 0, 1, False),
    "soil":           ("Food", "Soil", "0-1", "green", "linear", 0, 1, True),
    "flood":          ("Food", "Flood water", "0-1", "water", "linear", 0, 1, True),
    "canal":          ("Food", "Canal water", "0-1", "water", "linear", 0, 1, True),
    "wetland":        ("Food", "Waterlogging", "0-1", "water", "linear", 0, 1, True),
    "pasture":        ("Food", "Pasture", "0-1", "green", "linear", 0, 1, True),
    "volcano":        ("Rock", "Volcanoes", "activity", "heat", "linear", 0, None, False),
}
_CODES = {
    "koppen":    ("Climate", "Köppen class", "koppen", False),
    "rock":      ("Rock", "Rock", "rock", True),
    "boundary":  ("Rock", "Plate boundaries", "boundary", False),
    "staple":    ("Food", "Main staple", "staple", True),
    "lifestyle": ("Food", "Way of life", "lifestyle", True),
}
_MONTHLY = {
    "temp_c":    ("Climate", "Temperature", "°C", "temperature", -40, 40),
    "precip_mm": ("Climate", "Rain", "mm a month", "rain", 0, 350),
}


def catalogue(bundle: Bundle) -> list[dict]:
    """Every layer this bundle can show."""
    legends = bundle.manifest["legends"]
    out = []
    for key, (group, label, unit, ramp, scale, low, high, land) in _PLAIN.items():
        if high is None:
            high = max(float(bundle[key].max()), 1e-6)
        out.append(dict(key=key, group=group, label=label, unit=unit, kind="value", ramp=ramp,
                        scale=scale, min=low, max=high, land=land))
    for key, (group, label, legend, land) in _CODES.items():
        out.append(dict(key=key, group=group, label=label, kind="code", legend=legends.get(legend, []), land=land))
    for key, (group, label, unit, ramp, low, high) in _MONTHLY.items():
        out.append(dict(key=key, group=group, label=label, unit=unit, kind="value", ramp=ramp, scale="linear",
                        min=low, max=high, land=False, monthly=True))
    if "wind_u" in bundle and "wind_v" in bundle:
        out.append(dict(key="wind", group="Climate", label="Wind speed", unit="m/s", kind="value", ramp="heat",
                        scale="linear", min=0, max=15, land=False, monthly=True, arrows=True))
    out.append(dict(key="capacity", group="Food", label="People the land could feed", unit="people per km2",
                    kind="value", ramp="green", scale="log", min=0.1, max=500, land=True, capacity=True))
    names = legends.get("resource", [])
    if "resource" in bundle and names:
        out.append(dict(key="resource", group="Rock", label="Deposits", unit="strength", kind="value", ramp="heat",
                        scale="linear", min=0, max=1, land=False, choices=names))
    return out


def _monthly(array: np.ndarray, month: int, total: bool) -> np.ndarray:
    """One month (0-11), or the year (month -1): the mean, or the sum for amounts."""
    if month >= 0:
        return np.asarray(array[month], np.float32)
    year = np.asarray(array, np.float32)
    return year.sum(axis=0) if total else year.mean(axis=0)


def values(bundle: Bundle, key: str, month: int = -1, case: int | None = None,
           mask: int = 15, index: int = 0) -> np.ndarray:
    """float32 per cell; NaN where the layer says nothing. Raises ValueError on a bad request."""
    if not -1 <= month <= 11:
        raise ValueError("month is 0 to 11, or -1 for the year")
    if key == "capacity":
        case = bundle.manifest["base_case"] if case is None else case
        if not 0 <= case < len(bundle.manifest["climate_cases"]) or not 0 <= mask <= 15:
            raise ValueError("no such climate case or technique mask")
        out = np.full(bundle.cells, np.nan, np.float32)
        out[bundle["land_cells"]] = bundle["capacity"][case, mask]
        return out
    if key in ("staple", "lifestyle"):
        out = np.full(bundle.cells, np.nan, np.float32)
        out[bundle["land_cells"]] = bundle[key]
        return out
    if key == "temp_c":
        return _monthly(bundle[key], month, total=False)
    if key == "precip_mm":
        # a year's rain is shown as its monthly mean, so that the scale holds for both
        return _monthly(bundle[key], month, total=False)
    if key == "wind" and "wind_u" in bundle:
        if month >= 0:
            return np.hypot(bundle["wind_u"][month], bundle["wind_v"][month]).astype(np.float32)
        return np.hypot(bundle["wind_u"], bundle["wind_v"]).mean(axis=0).astype(np.float32)
    if key == "resource" and "resource" in bundle:
        if not 0 <= index < bundle["resource"].shape[0]:
            raise ValueError("no such deposit")
        return np.asarray(bundle["resource"][index], np.float32)
    if key not in _PLAIN and key not in _CODES:
        raise ValueError(f"no layer called {key!r}")
    out = np.array(bundle[key], np.float32)
    land_only = _PLAIN[key][7] if key in _PLAIN else _CODES[key][3]
    if land_only:
        out[bundle["terrain"] == 0] = np.nan
    return out


def wind(bundle: Bundle, month: int) -> np.ndarray:
    """float32 (2, N): east and north components for a month, or the year's mean (month -1)."""
    if "wind_u" not in bundle or not -1 <= month <= 11:
        raise ValueError("no wind for that request")
    pick = (lambda a: a.mean(axis=0)) if month < 0 else (lambda a: a[month])
    return np.stack([pick(bundle["wind_u"]), pick(bundle["wind_v"])]).astype(np.float32)


def describe(bundle: Bundle, cell: int) -> dict:
    """Everything known about one cell, for the readout."""
    if not 0 <= cell < bundle.cells:
        raise ValueError("no such cell")
    legends = bundle.manifest["legends"]

    def name(legend, code):
        names = legends.get(legend, [])
        return names[code] if 0 <= code < len(names) else str(code)

    def number(key, digits=2):
        return round(float(bundle[key][cell]), digits)

    info = {
        "cell": cell, "lat": number("lat"), "lon": number("lon"),
        "terrain": ["ocean", "land", "lake"][min(int(bundle["terrain"][cell]), 2)],
        "area_km2": number("area_km2", 0), "elevation_m": number("elevation_m", 0),
        "relief_m": number("relief_m", 0), "river_q": number("river_q", 0),
        "river_to": int(bundle["river_to"][cell]),
        "temp_c": [round(float(v), 1) for v in bundle["temp_c"][:, cell]],
        "precip_mm": [round(float(v), 0) for v in bundle["precip_mm"][:, cell]],
        "koppen": name("koppen", int(bundle["koppen"][cell])),
        "rock": name("rock", int(bundle["rock"][cell])),
        "boundary": name("boundary", int(bundle["boundary"][cell])),
        "volcano": number("volcano"),
    }
    row = int(bundle.land_row[cell])
    if row >= 0:
        base = bundle.manifest["base_case"]
        info.update(
            soil=number("soil"), pasture=number("pasture"), slope_m_per_km=number("slope_m_per_km", 1),
            staple=name("staple", int(bundle["staple"][row])),
            lifestyle=name("lifestyle", int(bundle["lifestyle"][row])),
            capacity_rain_only=round(float(bundle["capacity"][base, 0, row]), 2),
            capacity_all_techniques=round(float(bundle["capacity"][base, 15, row]), 2))
    if "resource" in bundle:
        found = {n: round(float(bundle["resource"][i, cell]), 2) for i, n in enumerate(legends.get("resource", []))}
        info["resources"] = {n: v for n, v in found.items() if v > 0}
    return info


def totals(bundle: Bundle, case: int | None = None, mask: int = 15) -> float:
    """People the whole planet could feed under one climate case and set of techniques."""
    case = bundle.manifest["base_case"] if case is None else case
    if not 0 <= case < len(bundle.manifest["climate_cases"]) or not 0 <= mask <= 15:
        raise ValueError("no such climate case or technique mask")
    land = bundle["land_cells"]
    return float(np.dot(np.asarray(bundle["capacity"][case, mask], np.float64), bundle["area_km2"][land]))
