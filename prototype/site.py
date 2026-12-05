"""Site files: everything needed to design and quote one garden, as JSON.

A site file (see data/sample-sites/example-garden.json) has these sections.
Units are in the key names: metres, kPa, litres, seconds, L/min, mm.

    name          the garden's name, used in messages
    boundary      garden corners in order around the edge: point (optional
                  label), x_m, y_m, and z_m (optional height). Heights at 3 or
                  more corners give the ground slope for the pressure check.
    water_source  x_m, y_m, optional z_m (height; taken from the ground slope
                  if left out), pressure_kpa (static pressure at the tap),
                  bucket_litres and bucket_seconds (bucket test for the flow)
    head          the sprinkler model: name, radius_m, full_circle_flow_lpm,
                  required_kpa
    areas         lawns to water, each with a name and either
                    - a rectangle with sides along x and y: x_m, y_m (the
                      corner nearest the origin), width_m (along x), length_m
                      (along y); or
                    - any shape: corners, a list of x_m, y_m in order around
                      its edge (like boundary, without z_m).
                  Areas must not touch or overlap.
    pipe          inner_diameter_mm and c (Hazen-Williams roughness, e.g. 140
                  for PE/PVC)
    materials     price-list codes: head_code, valve_code, controller_code,
                  pipe_code, and optional labour_code (priced per m²)
    quote         business_name, customer_name, site_address, quote_number,
                  issue_date (YYYY-MM-DD), tax_percent, and optional
                  valid_days (30), currency ("$"), pipe_waste_percent (10),
                  notes (list of lines), language ("en" English or "es"
                  Spanish: labels, number and date format on the quote),
                  cuit (business CUIT, check digit verified), logo (PNG or
                  JPG path, relative to the site file's folder)
"""

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from prototype.geometry.measure import Point2D
from prototype.geometry.polygon import check_simple_polygon, polygons_apart
from prototype.irrigation.heads import HeadType
from prototype.messages import InputError
from prototype.quote.bom import DEFAULT_PIPE_WASTE_PERCENT, Materials
from prototype.quote.cuit import normalise_cuit
from prototype.quote.pdf_quote import LABELS, QuoteDetails


@dataclass(frozen=True)
class Corner:
    label: str
    x_m: float
    y_m: float
    z_m: float | None


@dataclass(frozen=True)
class WaterSource:
    x_m: float
    y_m: float
    z_m: float | None
    pressure_kpa: float
    bucket_litres: float
    bucket_seconds: float


@dataclass(frozen=True)
class LawnArea:
    """A lawn to water: its corners in order around the edge, in metres.

    rectangle is (x_m, y_m, width_m, length_m) when the lawn was given as a
    rectangle with sides along x and y, and None when given by its corners.
    """

    name: str
    corners_m: tuple[Point2D, ...]
    rectangle: tuple[float, float, float, float] | None = None

    def corners(self) -> list[Point2D]:
        return list(self.corners_m)


@dataclass(frozen=True)
class PipeSpec:
    inner_diameter_mm: float
    c: float  # Hazen-Williams roughness coefficient


@dataclass(frozen=True)
class Site:
    name: str
    boundary: tuple[Corner, ...]
    source: WaterSource
    head: HeadType
    areas: tuple[LawnArea, ...]
    pipe: PipeSpec
    materials: Materials
    quote: QuoteDetails
    tax_percent: float
    pipe_waste_percent: float


def read_site(path: str | Path) -> Site:
    """Read and check a site file. Raises ValueError naming the bad field."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise InputError(
            "json_invalid", detail=error.msg, line=error.lineno, column=error.colno
        ) from None
    root = _Section(data, "")

    boundary = tuple(
        Corner(
            label=c.text("point", default=str(i + 1)),
            x_m=c.number("x_m"),
            y_m=c.number("y_m"),
            z_m=c.number("z_m", default=None),
        )
        for i, c in enumerate(root.items("boundary"))
    )
    if len(boundary) < 3:
        raise InputError("boundary_corners", count=len(boundary))

    s = root.section("water_source")
    source = WaterSource(
        x_m=s.number("x_m"),
        y_m=s.number("y_m"),
        z_m=s.number("z_m", default=None),
        pressure_kpa=s.number("pressure_kpa", positive=True),
        bucket_litres=s.number("bucket_litres", positive=True),
        bucket_seconds=s.number("bucket_seconds", positive=True),
    )

    h = root.section("head")
    head = HeadType(
        name=h.text("name"),
        radius_m=h.number("radius_m", positive=True),
        full_circle_flow_lpm=h.number("full_circle_flow_lpm", positive=True),
        required_kpa=h.number("required_kpa", positive=True),
    )

    areas = tuple(_area(a, i) for i, a in enumerate(root.items("areas")))
    if not areas:
        raise InputError("no_areas")
    _require_apart(areas)

    p = root.section("pipe")
    pipe = PipeSpec(
        inner_diameter_mm=p.number("inner_diameter_mm", positive=True),
        c=p.number("c", positive=True),
    )

    m = root.section("materials")
    materials = Materials(
        head_code=m.text("head_code"),
        valve_code=m.text("valve_code"),
        controller_code=m.text("controller_code"),
        pipe_code=m.text("pipe_code"),
        labour_code=m.text("labour_code", default=None),
    )

    q = root.section("quote")
    issue_text = q.text("issue_date")
    try:
        issue_date = date.fromisoformat(issue_text)
    except ValueError:
        raise InputError("bad_date", text=issue_text) from None
    quote = QuoteDetails(
        business_name=q.text("business_name"),
        customer_name=q.text("customer_name"),
        site_address=q.text("site_address"),
        quote_number=q.text("quote_number"),
        issue_date=issue_date,
        valid_days=int(q.number("valid_days", default=30, positive=True)),
        currency=q.text("currency", default="$"),
        notes=tuple(q.text_list("notes")),
        language=_language(q),
        cuit=_cuit(q),
        logo_path=_logo(q, Path(path).parent),
    )

    return Site(
        name=root.text("name"),
        boundary=boundary,
        source=source,
        head=head,
        areas=areas,
        pipe=pipe,
        materials=materials,
        quote=quote,
        tax_percent=q.number("tax_percent", minimum=0),
        pipe_waste_percent=q.number(
            "pipe_waste_percent", default=DEFAULT_PIPE_WASTE_PERCENT, minimum=0
        ),
    )


def _cuit(quote: "_Section") -> str | None:
    text = quote.text("cuit", default=None)
    if text is None:
        return None
    try:
        return normalise_cuit(text)
    except InputError as error:
        raise InputError("field_error", where="quote.cuit", detail=error) from None


def _logo(quote: "_Section", site_folder: Path) -> Path | None:
    text = quote.text("logo", default=None)
    if text is None:
        return None
    logo = site_folder / text
    if not logo.is_file():
        raise InputError("logo_field_missing", path=logo)
    return logo


def _language(quote: "_Section") -> str:
    language = quote.text("language", default="en").lower()
    if language not in LABELS:
        raise InputError("site_language", language=language, options=", ".join(LABELS))
    return language


_RECTANGLE_KEYS = ("x_m", "y_m", "width_m", "length_m")


def _area(a: "_Section", index: int) -> LawnArea:
    """One lawn, given as a rectangle or by its corners."""
    name = a.text("name", default=f"Area {index + 1}")
    if not a.given("corners", default=None):
        x, y = a.number("x_m"), a.number("y_m")
        width = a.number("width_m", positive=True)
        length = a.number("length_m", positive=True)
        corners = ((x, y), (x + width, y), (x + width, y + length), (x, y + length))
        return LawnArea(name, corners, rectangle=(x, y, width, length))

    if any(key in a.data for key in _RECTANGLE_KEYS):
        raise InputError("area_shape_both", where=a.path)
    corners = tuple((c.number("x_m"), c.number("y_m")) for c in a.items("corners"))
    try:
        check_simple_polygon(corners)
    except InputError as error:
        raise InputError(
            "field_error", where=f"{a.path}.corners", detail=error
        ) from None
    return LawnArea(name, corners)


def _require_apart(areas: tuple[LawnArea, ...]) -> None:
    """Touching or overlapping lawns would put two heads on a shared edge."""
    for i, a in enumerate(areas):
        for b in areas[i + 1 :]:
            if not polygons_apart(a.corners_m, b.corners_m):
                raise InputError("areas_touch", a=a.name, b=b.name)


_MISSING = object()


class _Section:
    """A JSON object with its path in the file, for error messages.

    A wrong type in the file is bad input like any other, so it raises
    InputError, a ValueError (not TypeError): callers catch one error type for
    a bad file, with its message in English or Spanish.
    """

    def __init__(self, data: Any, path: str) -> None:
        if not isinstance(data, dict):
            if not path:
                raise InputError("file_not_object")
            raise InputError("expected_object", where=path)
        self.data = data
        self.path = path

    def _where(self, key: str) -> str:
        return f"{self.path}.{key}" if self.path else key

    def given(self, key: str, default: Any = _MISSING) -> bool:
        """True if key has a value; False if it is absent but has a default."""
        if key in self.data and self.data[key] is not None:
            return True
        if default is _MISSING:
            raise InputError("field_missing", where=self._where(key))
        return False

    def _value(self, key: str, default: Any) -> Any:
        return self.data[key] if self.given(key, default) else default

    def section(self, key: str) -> "_Section":
        return _Section(self._value(key, _MISSING), self._where(key))

    def items(self, key: str) -> list["_Section"]:
        value = self._value(key, _MISSING)
        if not isinstance(value, list):
            raise InputError("expected_list", where=self._where(key))
        return [_Section(v, f"{self._where(key)}[{i}]") for i, v in enumerate(value)]

    def text(self, key: str, default: Any = _MISSING) -> Any:
        if not self.given(key, default):
            return default
        value = self.data[key]
        if not isinstance(value, str) or not value.strip():
            raise InputError("expected_text", where=self._where(key), value=value)
        return value.strip()

    def text_list(self, key: str) -> list[str]:
        value = self._value(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise InputError("expected_text_list", where=self._where(key))
        return value

    def number(
        self,
        key: str,
        default: Any = _MISSING,
        *,
        positive: bool = False,
        minimum: float | None = None,
    ) -> Any:
        if not self.given(key, default):
            return default
        value = self.data[key]
        # bool is a kind of int in Python; true/false is never a measurement
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise InputError("expected_number", where=self._where(key), value=value)
        if positive and value <= 0:
            raise InputError("not_positive", where=self._where(key), value=value)
        if minimum is not None and value < minimum:
            raise InputError(
                "below_minimum", where=self._where(key), minimum=minimum, value=value
            )
        return float(value)
