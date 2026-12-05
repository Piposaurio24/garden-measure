"""Error messages in English and Spanish.

Every error a user can cause with bad input is an InputError: a message code
plus the values to fill in. str(error) is the English text, so it reads (and
is caught) like any ValueError; error.message("es") gives the Spanish text.

In Spanish, decimal numbers in a message use a decimal comma (0,5). Values
quoted from the user's files ({value!r}), JSON keys (areas[1].width_m) and
price-list column names (unit_price) are shown as they are.
"""

import string
from decimal import Decimal
from typing import Any

LANGUAGES = ("en", "es")

MESSAGES: dict[str, dict[str, str]] = {
    # --- geometry ---
    "slope_vertical": {
        "en": "Points are directly above each other; slope is undefined.",
        "es": "Los puntos están uno encima del otro; la pendiente no está definida.",
    },
    "boundary_too_few": {
        "en": "A boundary needs at least 3 points, got {count}.",
        "es": "Un contorno necesita al menos 3 puntos; tiene {count}.",
    },
    "polygon_repeated_corner": {
        "en": "Corners {a} and {b} are at the same place; remove one of them.",
        "es": "Las esquinas {a} y {b} están en el mismo lugar; quitar una de ellas.",
    },
    "polygon_no_area": {
        "en": "The corners enclose no area: they lie on one straight line.",
        "es": "Las esquinas no encierran ninguna superficie: están sobre una línea recta.",
    },
    "polygon_crosses_itself": {
        "en": (
            "Sides {a} and {b} cross or touch. List the corners in order around "
            "the edge (side 1 runs from corner 1 to corner 2)."
        ),
        "es": (
            "Los lados {a} y {b} se cruzan o se tocan. Listar las esquinas en orden "
            "alrededor del borde (el lado 1 va de la esquina 1 a la 2)."
        ),
    },
    "plane_too_few": {
        "en": "A plane needs at least 3 points, got {count}.",
        "es": "Un plano necesita al menos 3 puntos; tiene {count}.",
    },
    "plane_in_line": {
        "en": (
            "The points lie on one straight line on the plan, so the slope across "
            "that line is unknown. Measure at least one point off the line."
        ),
        "es": (
            "Los puntos están sobre una misma línea recta en el plano, así que no se "
            "conoce la pendiente transversal a esa línea. Medir al menos un punto "
            "fuera de la línea."
        ),
    },
    # --- irrigation ---
    "radius_not_positive": {
        "en": "Throw radius must be positive, got {radius} m.",
        "es": "El radio de alcance debe ser positivo; es {radius} m.",
    },
    "head_flow_not_positive": {
        "en": "Flow must be positive, got {flow} L/min.",
        "es": "El caudal debe ser positivo; es {flow} L/min.",
    },
    "spacing_not_positive": {
        "en": "Head spacings must be positive.",
        "es": "Las separaciones entre aspersores deben ser positivas.",
    },
    "precipitation_not_positive": {
        "en": "Precipitation rate must be positive.",
        "es": "La tasa de precipitación debe ser positiva.",
    },
    "area_size_not_positive": {
        "en": "Area must have positive width and length, got {width} x {length} m.",
        "es": "El área debe tener ancho y largo positivos; tiene {width} x {length} m.",
    },
    "arc_out_of_range": {
        "en": "Arc must be between 0 and 360 degrees, got {arc}.",
        "es": "El arco debe estar entre 0 y 360 grados; es {arc}.",
    },
    "pipe_length_negative": {
        "en": "Pipe length can't be negative, got {length} m.",
        "es": "La longitud del caño no puede ser negativa; es {length} m.",
    },
    "flow_negative": {
        "en": "Flow can't be negative, got {flow} L/min.",
        "es": "El caudal no puede ser negativo; es {flow} L/min.",
    },
    "diameter_not_positive": {
        "en": "Inside diameter must be positive, got {diameter} mm.",
        "es": "El diámetro interior debe ser positivo; es {diameter} mm.",
    },
    "hazen_c_not_positive": {
        "en": "Hazen-Williams C must be positive, got {c}.",
        "es": "El coeficiente C de Hazen-Williams debe ser positivo; es {c}.",
    },
    "zone_no_heads": {
        "en": "A zone has no heads.",
        "es": "Una zona no tiene aspersores.",
    },
    "bucket_not_positive": {
        "en": "Bucket size and fill time must both be positive.",
        "es": "El volumen del balde y el tiempo de llenado deben ser positivos.",
    },
    "head_exceeds_supply": {
        "en": (
            "A head needs {head_flow:.1f} L/min but the supply gives only "
            "{supply:.1f} L/min."
        ),
        "es": (
            "Un aspersor necesita {head_flow:.1f} L/min pero el suministro da solo "
            "{supply:.1f} L/min."
        ),
    },
    # --- quote ---
    "no_zones": {
        "en": "The design has no zones, so there is nothing to quote.",
        "es": "El diseño no tiene zonas, así que no hay nada para presupuestar.",
    },
    "bom_negative": {
        "en": "Pipe length, area and pipe waste cannot be negative.",
        "es": (
            "La longitud de caño, el área y el desperdicio de caño no pueden ser "
            "negativos."
        ),
    },
    "tax_negative": {
        "en": "Tax cannot be negative, got {tax} %.",
        "es": "El impuesto no puede ser negativo; es {tax} %.",
    },
    "unit_mismatch": {
        "en": (
            "Item '{code}' is priced per {item_unit}, but this role needs a price "
            "per {unit}."
        ),
        "es": (
            "El ítem '{code}' tiene precio por {item_unit}, pero este uso necesita un "
            "precio por {unit}."
        ),
    },
    "cuit_need_ten": {
        "en": "Expected 10 digits, got '{digits}'.",
        "es": "Se esperaban 10 dígitos; se recibió '{digits}'.",
    },
    "cuit_no_valid": {
        "en": "No valid CUIT starts {prefix}-{rest}: check the number.",
        "es": "Ningún CUIT válido empieza con {prefix}-{rest}: revisar el número.",
    },
    "cuit_length": {
        "en": "CUIT '{text}' must have 11 digits, like 20-12345678-6.",
        "es": "El CUIT '{text}' debe tener 11 dígitos, como 20-12345678-6.",
    },
    "cuit_check_digit": {
        "en": (
            "CUIT '{text}' has check digit {given}, but it should be {expected}: "
            "check the number."
        ),
        "es": (
            "El CUIT '{text}' tiene dígito verificador {given}, pero debería ser "
            "{expected}: revisar el número."
        ),
    },
    "font_character": {
        "en": "The quote contains a character the PDF font cannot show: {detail}",
        "es": (
            "El presupuesto contiene un carácter que la fuente del PDF no puede "
            "mostrar: {detail}"
        ),
    },
    "logo_no_size": {
        "en": "Logo has no size: {width} x {height} pixels.",
        "es": "El logo no tiene tamaño: {width} x {height} píxeles.",
    },
    "logo_format": {
        "en": "Logo {path} is {image_format}; save it as PNG or JPG.",
        "es": "El logo {path} es {image_format}; guardarlo como PNG o JPG.",
    },
    "logo_not_found": {
        "en": "Logo file not found: {path}",
        "es": "No se encontró el archivo del logo: {path}",
    },
    "logo_not_image": {
        "en": "Logo {path} is not an image; use PNG or JPG.",
        "es": "El logo {path} no es una imagen; usar PNG o JPG.",
    },
    "quote_language": {
        "en": "Quote language '{language}' is not available; use one of {options}.",
        "es": (
            "El idioma '{language}' no está disponible para el presupuesto; usar "
            "uno de: {options}."
        ),
    },
    "duplicate_code": {
        "en": "Item code '{code}' appears more than once.",
        "es": "El código de ítem '{code}' aparece más de una vez.",
    },
    "unknown_code": {
        "en": "No item with code '{code}' in the price list.",
        "es": "No hay ningún ítem con código '{code}' en la lista de precios.",
    },
    "file_empty": {
        "en": "The file is empty.",
        "es": "El archivo está vacío.",
    },
    "missing_column": {
        "en": "Missing column '{column}'. Found: {found}.",
        "es": "Falta la columna '{column}'. Columnas encontradas: {found}.",
    },
    "code_required": {
        "en": "line {line}: code is required.",
        "es": "línea {line}: falta el código.",
    },
    "unit_unknown": {
        "en": "line {line}: unit '{unit}' is not one of {options}.",
        "es": "línea {line}: la unidad '{unit}' no es una de: {options}.",
    },
    "price_not_number": {
        "en": "line {line}: unit_price '{raw}' is not a number.",
        "es": "línea {line}: unit_price '{raw}' no es un número.",
    },
    "price_negative": {
        "en": "line {line}: unit_price must be zero or more, got '{raw}'.",
        "es": "línea {line}: unit_price debe ser cero o más; es '{raw}'.",
    },
    # --- export ---
    "csv_language": {
        "en": "CSV language '{language}' is not available; use one of {options}.",
        "es": (
            "El idioma '{language}' no está disponible para los CSV; usar uno de: "
            "{options}."
        ),
    },
    "delimiter": {
        "en": 'Delimiter must be "," or ";", got {delimiter!r}.',
        "es": 'El separador debe ser "," o ";"; es {delimiter!r}.',
    },
    "dxf_pipe_mismatch": {
        "en": (
            "The pipe estimate has {pipe_zones} zones but the design has {zones}; "
            "estimate the pipe for these zones."
        ),
        "es": (
            "La estimación de caño tiene {pipe_zones} zonas pero el diseño tiene "
            "{zones}; estimar el caño para estas zonas."
        ),
    },
    "plan_no_extent": {
        "en": "The plan has no size: every point is at the same place.",
        "es": "El plano no tiene tamaño: todos los puntos están en el mismo lugar.",
    },
    "plan_language": {
        "en": "Plan language '{language}' is not available; use one of {options}.",
        "es": "El idioma '{language}' no está disponible para el plano; usar uno de: {options}.",
    },
    "plan_zone_names": {
        "en": "The plan got {names} lawn names for {zones} zones; give one per zone.",
        "es": "El plano recibió {names} nombres de césped para {zones} zonas; indicar uno por zona.",
    },
    # --- site files ---
    "json_invalid": {
        "en": "Not valid JSON: {detail} at line {line}, column {column}.",
        "es": "JSON no válido: {detail} en la línea {line}, columna {column}.",
    },
    "boundary_corners": {
        "en": "boundary: needs at least 3 corners, got {count}.",
        "es": "boundary: necesita al menos 3 esquinas; tiene {count}.",
    },
    "no_areas": {
        "en": "areas: needs at least one lawn area.",
        "es": "areas: necesita al menos un área de césped.",
    },
    "area_shape_both": {
        "en": (
            "{where}: give either corners or x_m, y_m, width_m and length_m "
            "(a rectangle), not both."
        ),
        "es": (
            "{where}: indicar corners o bien x_m, y_m, width_m y length_m "
            "(un rectángulo), no ambos."
        ),
    },
    "bad_date": {
        "en": "quote.issue_date: '{text}' is not a date like 2026-12-04.",
        "es": "quote.issue_date: '{text}' no es una fecha como 2026-12-04.",
    },
    "field_error": {
        "en": "{where}: {detail}",
        "es": "{where}: {detail}",
    },
    "logo_field_missing": {
        "en": "quote.logo: file not found: {path}",
        "es": "quote.logo: no se encontró el archivo: {path}",
    },
    "site_language": {
        "en": "quote.language: '{language}' is not available; use one of {options}.",
        "es": (
            "quote.language: el idioma '{language}' no está disponible; usar uno "
            "de: {options}."
        ),
    },
    "areas_touch": {
        "en": (
            "areas: '{a}' and '{b}' touch or overlap. Heads would double up where "
            "they meet: leave a gap (a path or bed) between them, or describe them "
            "as one lawn with corners."
        ),
        "es": (
            "areas: '{a}' y '{b}' se tocan o se superponen. Los aspersores quedarían "
            "duplicados donde se juntan: dejar un espacio (un camino o cantero) "
            "entre ellas, o describirlas como un solo césped con sus esquinas."
        ),
    },
    "file_not_object": {
        "en": "The file: expected an object {{...}}.",
        "es": "El archivo: se esperaba un objeto {{...}}.",
    },
    "expected_object": {
        "en": "{where}: expected an object {{...}}.",
        "es": "{where}: se esperaba un objeto {{...}}.",
    },
    "field_missing": {
        "en": "{where}: missing.",
        "es": "{where}: falta.",
    },
    "expected_list": {
        "en": "{where}: expected a list [...].",
        "es": "{where}: se esperaba una lista [...].",
    },
    "expected_text": {
        "en": "{where}: expected text, got {value!r}.",
        "es": "{where}: se esperaba texto; es {value!r}.",
    },
    "expected_text_list": {
        "en": "{where}: expected a list of text lines.",
        "es": "{where}: se esperaba una lista de líneas de texto.",
    },
    "expected_number": {
        "en": "{where}: expected a number, got {value!r}.",
        "es": "{where}: se esperaba un número; es {value!r}.",
    },
    "not_positive": {
        "en": "{where}: must be more than 0, got {value}.",
        "es": "{where}: debe ser mayor que 0; es {value}.",
    },
    "below_minimum": {
        "en": "{where}: must be {minimum} or more, got {value}.",
        "es": "{where}: debe ser {minimum} o más; es {value}.",
    },
    # --- run_site ---
    "summary_language": {
        "en": "Summary language '{language}' is not available; use one of {options}.",
        "es": (
            "El idioma '{language}' no está disponible para el resumen; usar uno "
            "de: {options}."
        ),
    },
    "file_not_found": {
        "en": "File not found: {path}",
        "es": "No se encontró el archivo: {path}",
    },
    "no_permission": {
        "en": "No permission to use {path}",
        "es": "Sin permiso para usar {path}",
    },
    "file_problem": {
        "en": "Could not read or write {path}: {detail}",
        "es": "No se pudo leer o escribir {path}: {detail}",
    },
    # --- field_test ---
    "field_not_number": {
        "en": "line {line}, column {column}: '{raw}' is not a number.",
        "es": "línea {line}, columna {column}: '{raw}' no es un número.",
    },
    "field_xy_required": {
        "en": "line {line}: x_m and y_m are both required.",
        "es": "línea {line}: x_m e y_m son obligatorios.",
    },
}


class InputError(ValueError):
    """Bad input, with its message available in every language in LANGUAGES."""

    # message_code is positional-only, so a message can have its own "code" value
    def __init__(self, message_code: str, /, **params: Any) -> None:
        if message_code not in MESSAGES:
            raise KeyError(f"No message with code '{message_code}'.")
        self.code = message_code
        self.params = params
        super().__init__(self.message("en"))

    def message(self, language: str = "en") -> str:
        """The message in language; English if that language is not available."""
        if language not in LANGUAGES:
            language = "en"
        return _Formatter(language).format(MESSAGES[self.code][language], **self.params)

    def __str__(self) -> str:
        return self.message("en")


class InputKeyError(InputError, KeyError):
    """An InputError for a missing key (e.g. an unknown price-list code).

    Also a KeyError, so code that looks things up can catch it as one.
    """


class _Formatter(string.Formatter):
    """Fills in a message: nested InputErrors in the same language, and decimal
    commas for numbers in languages that use them."""

    def __init__(self, language: str) -> None:
        self.language = language

    def format_field(self, value: Any, format_spec: str) -> str:
        if isinstance(value, InputError):
            return value.message(self.language)
        text = super().format_field(value, format_spec)
        # Any number, including a whole one shown with decimals ({:.1f} of 8 is
        # "8.0"); bool is an int in Python but is never a measurement.
        is_number = isinstance(value, int | float | Decimal) and not isinstance(
            value, bool
        )
        if self.language == "es" and is_number:
            text = text.replace(".", ",")
        return text


def error_message(error: Exception, language: str = "en") -> str:
    """The text to show for an error that stopped a command, in language.

    InputErrors use their own message; file problems (missing file, no
    permission) get a plain message; anything else is shown as Python reports it.
    """
    if isinstance(error, InputError):
        return error.message(language)
    if isinstance(error, FileNotFoundError):
        problem = InputError("file_not_found", path=error.filename)
    elif isinstance(error, PermissionError):
        problem = InputError("no_permission", path=error.filename)
    elif isinstance(error, OSError):
        problem = InputError(
            "file_problem", path=error.filename, detail=error.strerror or str(error)
        )
    else:  # not expected from bad input
        return str(error)
    return problem.message(language)
