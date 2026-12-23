"""
AstroVerse AI

Real-Time Astronomical Candidate Engine

This module dynamically builds an astronomical candidate pool
using external VizieR catalogues + the local SQLite catalogue.

Sources:

    1. VizieR NGC 2000.0
       - Galaxies
       - Nebulae
       - Star clusters
       - Other deep-sky objects

    2. VizieR Hipparcos
       - Bright stars

    3. AstroVerse SQLite
       - Local project catalogue / fallback

Skyfield is then used to calculate the current apparent
altitude and azimuth of every candidate.

IMPORTANT:

This module does NOT calculate the A-MARS score.

A-MARS remains responsible for:

    Weather
    Cloud cover
    Humidity
    Visibility
    Moon
    Light pollution
    Telescope
    User preference
    Experience
    Brightness
    Final AstroScore
"""

from __future__ import annotations

import csv
import io
import time
from typing import Dict, List, Optional, Tuple

import requests
from skyfield.api import load, Star, Topos

from app.database.database import SessionLocal
from app.database.models import CelestialObject


# ============================================================
# CONFIGURATION
# ============================================================

VIZIER_URL = (
    "https://vizier.cds.unistra.fr/viz-bin/asu-tsv"
)

# NGC 2000.0 catalogue
NGC_CATALOGUE = "VII/118/ngc2000"

# Hipparcos catalogue
HIP_CATALOGUE = "I/239/hip_main"

# Maximum number of deep-sky objects requested
DEFAULT_NGC_LIMIT = 20000

# Maximum number of stars requested
DEFAULT_STAR_LIMIT = 5000

# Minimum altitude above horizon
DEFAULT_MIN_ALTITUDE = 10.0

# Bright-star magnitude limit
DEFAULT_MAX_STAR_MAGNITUDE = 6.5

# HTTP timeout
REQUEST_TIMEOUT = 30

# External catalogue cache duration
CACHE_TTL_SECONDS = 6 * 60 * 60


# ============================================================
# SKYFIELD INITIALIZATION
# ============================================================

try:
    TS = load.timescale()
    EPHEMERIS = load("de421.bsp")
    EARTH = EPHEMERIS["earth"]
except Exception as exc:
    raise RuntimeError(
        "Unable to initialize Skyfield. "
        "Make sure Skyfield and the DE421 ephemeris "
        "are installed correctly."
    ) from exc


# ============================================================
# IN-MEMORY CATALOGUE CACHE
# ============================================================

_catalogue_cache: Dict[
    str,
    Tuple[float, List[Dict]]
] = {}


# ============================================================
# CACHE FUNCTIONS
# ============================================================

def _cache_is_valid(
    cache_key: str,
) -> bool:

    cached = _catalogue_cache.get(cache_key)

    if cached is None:
        return False

    created_at, _ = cached

    age = time.time() - created_at

    return age < CACHE_TTL_SECONDS


def _get_cached_catalogue(
    cache_key: str,
) -> Optional[List[Dict]]:

    if not _cache_is_valid(cache_key):
        return None

    return _catalogue_cache[cache_key][1]


def _set_cached_catalogue(
    cache_key: str,
    objects: List[Dict],
) -> None:

    _catalogue_cache[cache_key] = (
        time.time(),
        objects,
    )


def clear_realtime_catalogue_cache() -> None:
    """
    Clear the external catalogue cache.
    """

    _catalogue_cache.clear()


def get_cache_status() -> Dict:
    """
    Return cache information for debugging.
    """

    status = {}

    for key, (
        created_at,
        objects,
    ) in _catalogue_cache.items():

        age = time.time() - created_at

        status[key] = {
            "object_count": len(objects),
            "age_seconds": round(age, 2),
            "valid": age < CACHE_TTL_SECONDS,
        }

    return status


# ============================================================
# SAFE CONVERSION HELPERS
# ============================================================

def _safe_float(
    value,
    default: Optional[float] = None,
) -> Optional[float]:
    """
    Safely convert a value to float.
    """

    if value is None:
        return default

    try:
        value = str(value).strip()

        if not value:
            return default

        return float(value)

    except (
        TypeError,
        ValueError,
    ):
        return default


# ============================================================
# RA / DEC PARSING
# ============================================================

def _parse_ra_value(
    value,
) -> Optional[float]:
    """
    Parse Right Ascension.

    Supports:
        Decimal degrees
        HH:MM:SS
        HH MM SS
        HHhMMmSSs

    Returns:
        RA in degrees.
    """

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    # --------------------------------------------------------
    # Try decimal value first
    # --------------------------------------------------------

    try:
        number = float(text)

        # Assume decimal RA from VizieR is degrees.
        return number % 360.0

    except ValueError:
        pass

    # --------------------------------------------------------
    # Normalize sexagesimal formats
    # --------------------------------------------------------

    normalized = (
        text.lower()
        .replace("h", ":")
        .replace("m", ":")
        .replace("s", "")
        .replace(" ", ":")
    )

    parts = [
        part
        for part in normalized.split(":")
        if part != ""
    ]

    if len(parts) < 2:
        return None

    try:
        hours = float(parts[0])
        minutes = float(parts[1])

        seconds = (
            float(parts[2])
            if len(parts) >= 3
            else 0.0
        )

    except ValueError:
        return None

    if hours < 0 or hours >= 24:
        return None

    if minutes < 0 or minutes >= 60:
        return None

    if seconds < 0 or seconds >= 60:
        return None

    ra_hours = (
        hours
        + minutes / 60.0
        + seconds / 3600.0
    )

    return (ra_hours * 15.0) % 360.0


def _parse_dec_value(
    value,
) -> Optional[float]:
    """
    Parse Declination.

    Supports:
        Decimal degrees
        DD:MM:SS
        DD MM SS
        DDdMMmSSs

    Returns:
        Declination in degrees.
    """

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    # --------------------------------------------------------
    # Try decimal value first
    # --------------------------------------------------------

    try:
        number = float(text)

        if number < -90.0 or number > 90.0:
            return None

        return number

    except ValueError:
        pass

    # --------------------------------------------------------
    # Normalize sexagesimal format
    # --------------------------------------------------------

    normalized = (
        text.lower()
        .replace("d", ":")
        .replace("m", ":")
        .replace("s", "")
        .replace(" ", ":")
    )

    sign = (
        -1.0
        if normalized.startswith("-")
        else 1.0
    )

    normalized = normalized.lstrip("+-")

    parts = [
        part
        for part in normalized.split(":")
        if part != ""
    ]

    if len(parts) < 2:
        return None

    try:
        degrees = float(parts[0])
        minutes = float(parts[1])

        seconds = (
            float(parts[2])
            if len(parts) >= 3
            else 0.0
        )

    except ValueError:
        return None

    if degrees < 0 or degrees > 90:
        return None

    if minutes < 0 or minutes >= 60:
        return None

    if seconds < 0 or seconds >= 60:
        return None

    dec = (
        degrees
        + minutes / 60.0
        + seconds / 3600.0
    )

    dec *= sign

    if dec < -90.0 or dec > 90.0:
        return None

    return dec


def _normalize_ra_degrees(
    value: float,
) -> Optional[float]:

    try:
        ra = float(value)

    except (
        TypeError,
        ValueError,
    ):
        return None

    return ra % 360.0


def _normalize_dec(
    value: float,
) -> Optional[float]:

    try:
        dec = float(value)

    except (
        TypeError,
        ValueError,
    ):
        return None

    if dec < -90.0:
        return None

    if dec > 90.0:
        return None

    return dec


def _ra_degrees_to_hours(
    ra_degrees: float,
) -> float:

    return float(ra_degrees) / 15.0


# ============================================================
# OBJECT TYPE NORMALIZATION
# ============================================================

def normalize_object_type(
    object_type: str,
) -> str:

    value = str(
        object_type or ""
    ).strip().lower()

    # Galaxies
    if value in {
        "g",
        "gx",
        "gi",
        "gic",
        "gip",
        "galaxy",
        "galaxies",
    }:
        return "Galaxy"

    # Star clusters
    if value in {
        "oc",
        "gc",
        "ast",
        "cluster",
        "star cluster",
        "open cluster",
        "globular cluster",
    }:
        return "Star Cluster"

    # Nebulae
    if value in {
        "nb",
        "pl",
        "c+n",
        "nebula",
        "nebulas",
        "planetary nebula",
    }:
        return "Nebula"

    # Stars
    if value in {
        "*",
        "**",
        "star",
        "stars",
        "star*",
    }:
        return "Star"

    # Planets
    if value in {
        "planet",
        "planets",
        "planetary",
    }:
        return "Planet"

    return "Other"


def object_type_matches(
    object_type: str,
    preferred_object_type: str = "Any",
) -> bool:

    preferred = str(
        preferred_object_type or "Any"
    ).strip().lower()

    actual = normalize_object_type(
        object_type
    ).lower()

    if preferred in {
        "",
        "any",
        "all",
    }:
        return True

    aliases = {
        "star": {"star"},
        "stars": {"star"},
        "planet": {"planet"},
        "planets": {"planet"},
        "galaxy": {"galaxy"},
        "galaxies": {"galaxy"},
        "nebula": {"nebula"},
        "nebulas": {"nebula"},
        "star cluster": {
            "star cluster"
        },
        "star clusters": {
            "star cluster"
        },
        "cluster": {
            "star cluster"
        },
        "clusters": {
            "star cluster"
        },
    }

    allowed = aliases.get(
        preferred,
        {preferred},
    )

    return actual in allowed


# ============================================================
# OBJECT NAME CLEANING
# ============================================================

def clean_object_name(
    name: str,
) -> str:

    value = str(
        name or ""
    ).strip()

    if not value:
        return ""

    upper = value.upper()

    if upper.startswith("NGC "):
        return (
            "NGC "
            + upper[4:].strip()
        )

    if upper.startswith("IC "):
        return (
            "IC "
            + upper[3:].strip()
        )

    # Numeric NGC names
    if value.isdigit():
        return (
            "NGC "
            + value
        )

    return value


# ============================================================
# VIZIER QUERY
# ============================================================

def _query_vizier(
    catalogue_id: str,
    output_columns: str,
    constraints: Optional[
        Dict[str, str]
    ] = None,
    limit: int = 1000,
) -> str:

    params = {
        "-source": catalogue_id,
        "-out": output_columns,
        "-out.max": str(limit),
        "-oc.form": "dec",
        "-mime": "tsv",
    }

    if constraints:
        for column, condition in constraints.items():
            params[column] = condition

    print(
        f"[VizieR] Querying catalogue: "
        f"{catalogue_id}"
    )

    print(
        f"[VizieR] Limit: {limit}"
    )

    if constraints:
        print(
            f"[VizieR] Constraints: "
            f"{constraints}"
        )

    try:
        response = requests.get(
            VIZIER_URL,
            params=params,
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()

    except requests.RequestException as exc:

        raise RuntimeError(
            f"VizieR request failed for "
            f"{catalogue_id}: {exc}"
        ) from exc

    text = response.text

    if not text.strip():

        raise RuntimeError(
            f"VizieR returned an empty "
            f"response for {catalogue_id}."
        )

    print(
        f"[VizieR] Received "
        f"{len(text)} bytes"
    )

    return text


# ============================================================
# TSV PARSER
# ============================================================

def _parse_tsv(
    text: str,
) -> List[Dict]:
    """
    Parse VizieR TSV output.

    VizieR returns metadata/comment lines
    beginning with '#'.
    """

    lines = []

    for line in text.splitlines():

        stripped = line.strip()

        if not stripped:
            continue

        if stripped.startswith("#"):
            continue

        lines.append(line)

    if not lines:
        return []

    reader = csv.DictReader(
        io.StringIO(
            "\n".join(lines)
        ),
        delimiter="\t",
    )

    rows = []

    for row in reader:

        if row:
            rows.append(dict(row))

    return rows


# ============================================================
# NGC 2000.0
# ============================================================

def fetch_ngc_candidates(
    limit: int = DEFAULT_NGC_LIMIT,
) -> List[Dict]:
    """
    Retrieve deep-sky objects from NGC 2000.0.

    VizieR catalogue:
        VII/118/ngc2000

    Coordinates are read using both:
        RAB2000 / DEB2000
        _RAJ2000 / _DEJ2000

    This supports decimal and sexagesimal formats.
    """

    cache_key = f"ngc:{limit}"

    cached = _get_cached_catalogue(
        cache_key
    )

    if cached is not None:

        print(
            "[VizieR] Using cached "
            "NGC catalogue"
        )

        return cached

    text = _query_vizier(
        catalogue_id=NGC_CATALOGUE,
        output_columns=(
            "Name,Type,RAB2000,DEB2000,mag"
        ),
        limit=limit,
    )

    rows = _parse_tsv(text)

    # --------------------------------------------------------
    # Diagnostics
    # --------------------------------------------------------

    print(
        f"[VizieR] NGC raw rows: "
        f"{len(rows)}"
    )

    if rows:

        print(
            "\n[VizieR] First NGC row:"
        )

        print(rows[0])

        print(
            "\n[VizieR] NGC columns:"
        )

        print(
            list(rows[0].keys())
        )

    # --------------------------------------------------------
    # Parsing counters
    # --------------------------------------------------------

    objects = []
    seen = set()

    skipped_name = 0
    skipped_coordinates = 0
    skipped_magnitude = 0
    skipped_object_type = 0

    # --------------------------------------------------------
    # Parse rows
    # --------------------------------------------------------

    for row in rows:

        # ----------------------------------------------------
        # Name
        # ----------------------------------------------------

        name = clean_object_name(
            row.get(
                "Name",
                "",
            )
        )

        if not name:

            skipped_name += 1
            continue

        # ----------------------------------------------------
        # Object type
        # ----------------------------------------------------

        object_type = normalize_object_type(
            row.get(
                "Type",
                "",
            )
        )

        if object_type == "Other":

            skipped_object_type += 1
            continue

        # ----------------------------------------------------
        # RA
        # ----------------------------------------------------

        ra_raw = row.get(
            "RAB2000"
        )

        ra_degrees = _parse_ra_value(
            ra_raw
        )

        # ----------------------------------------------------
        # DEC
        # ----------------------------------------------------

        dec_raw = row.get(
            "DEB2000"
        )

        dec_degrees = _parse_dec_value(
            dec_raw
        )

        # ----------------------------------------------------
        # Coordinate fallback
        # ----------------------------------------------------

        if ra_degrees is None:

            ra_degrees = _parse_ra_value(
                row.get(
                    "_RAJ2000"
                )
            )

        if dec_degrees is None:

            dec_degrees = _parse_dec_value(
                row.get(
                    "_DEJ2000"
                )
            )

        if ra_degrees is None:

            skipped_coordinates += 1
            continue

        if dec_degrees is None:

            skipped_coordinates += 1
            continue

        # ----------------------------------------------------
        # Magnitude
        # ----------------------------------------------------

        magnitude = _safe_float(
            row.get(
                "mag"
            )
        )

        if magnitude is None:

            skipped_magnitude += 1
            continue

        # ----------------------------------------------------
        # Normalize coordinates
        # ----------------------------------------------------

        ra_degrees = _normalize_ra_degrees(
            ra_degrees
        )

        dec_degrees = _normalize_dec(
            dec_degrees
        )

        if ra_degrees is None:

            skipped_coordinates += 1
            continue

        if dec_degrees is None:

            skipped_coordinates += 1
            continue

        # ----------------------------------------------------
        # Duplicate prevention
        # ----------------------------------------------------

        key = (
            name.lower(),
            object_type.lower(),
        )

        if key in seen:
            continue

        seen.add(key)

        # ----------------------------------------------------
        # Store object
        # ----------------------------------------------------

        objects.append(
            {
                "name": name,

                "object_type": object_type,

                "ra_hours": (
                    _ra_degrees_to_hours(
                        ra_degrees
                    )
                ),

                "dec_degrees": float(
                    dec_degrees
                ),

                "magnitude": float(
                    magnitude
                ),

                "catalogue": (
                    "NGC 2000.0"
                ),

                "catalogue_id": (
                    NGC_CATALOGUE
                ),

                "source": "VizieR",
            }
        )

    # --------------------------------------------------------
    # Parsing statistics
    # --------------------------------------------------------

    print(
        "\n[VizieR] NGC parsing statistics:"
    )

    print(
        f"  Raw rows: "
        f"{len(rows)}"
    )

    print(
        f"  Valid objects: "
        f"{len(objects)}"
    )

    print(
        f"  Skipped name: "
        f"{skipped_name}"
    )

    print(
        f"  Skipped coordinates: "
        f"{skipped_coordinates}"
    )

    print(
        f"  Skipped magnitude: "
        f"{skipped_magnitude}"
    )

    print(
        f"  Skipped object type: "
        f"{skipped_object_type}"
    )

    print(
        f"\n[VizieR] NGC objects parsed: "
        f"{len(objects)}"
    )

    _set_cached_catalogue(
        cache_key,
        objects,
    )

    return objects


# ============================================================
# HIPPARCOS
# ============================================================

def fetch_bright_star_candidates(
    limit: int = DEFAULT_STAR_LIMIT,
    max_magnitude: float = (
        DEFAULT_MAX_STAR_MAGNITUDE
    ),
) -> List[Dict]:
    """
    Retrieve bright stars from Hipparcos.
    """

    cache_key = (
        f"hip:"
        f"{limit}:"
        f"{max_magnitude}"
    )

    cached = _get_cached_catalogue(
        cache_key
    )

    if cached is not None:

        print(
            "[VizieR] Using cached "
            "Hipparcos catalogue"
        )

        return cached

    text = _query_vizier(
        catalogue_id=HIP_CATALOGUE,
        output_columns=(
            "HIP,RAICRS,DEICRS,Vmag"
        ),
        constraints={
            "Vmag": (
                f"..{max_magnitude}"
            )
        },
        limit=limit,
    )

    rows = _parse_tsv(text)

    objects = []
    seen = set()

    for row in rows:

        hip = str(
            row.get(
                "HIP",
                "",
            )
        ).strip()

        if not hip:
            continue

        ra_degrees = _parse_ra_value(
            row.get(
                "RAICRS"
            )
        )

        dec_degrees = _parse_dec_value(
            row.get(
                "DEICRS"
            )
        )

        magnitude = _safe_float(
            row.get(
                "Vmag"
            )
        )

        if ra_degrees is None:
            continue

        if dec_degrees is None:
            continue

        if magnitude is None:
            continue

        ra_degrees = _normalize_ra_degrees(
            ra_degrees
        )

        dec_degrees = _normalize_dec(
            dec_degrees
        )

        if ra_degrees is None:
            continue

        if dec_degrees is None:
            continue

        if magnitude > max_magnitude:
            continue

        name = f"HIP {hip}"

        key = name.lower()

        if key in seen:
            continue

        seen.add(key)

        objects.append(
            {
                "name": name,

                "object_type": "Star",

                "ra_hours": (
                    _ra_degrees_to_hours(
                        ra_degrees
                    )
                ),

                "dec_degrees": float(
                    dec_degrees
                ),

                "magnitude": float(
                    magnitude
                ),

                "catalogue": "Hipparcos",

                "catalogue_id": (
                    HIP_CATALOGUE
                ),

                "source": "VizieR",
            }
        )

    print(
        f"[VizieR] Bright stars parsed: "
        f"{len(objects)}"
    )

    _set_cached_catalogue(
        cache_key,
        objects,
    )

    return objects


# ============================================================
# LOCAL SQLITE CATALOGUE
# ============================================================

def fetch_local_candidates() -> List[Dict]:
    """
    Load objects from existing SQLite database.
    """

    db = SessionLocal()

    try:

        records = (
            db.query(
                CelestialObject
            )
            .order_by(
                CelestialObject.id
            )
            .all()
        )

        objects = []

        for record in records:

            objects.append(
                {
                    "name": record.name,

                    "object_type": (
                        normalize_object_type(
                            record.object_type
                        )
                    ),

                    "ra_hours": float(
                        record.ra_hours
                    ),

                    "dec_degrees": float(
                        record.dec_degrees
                    ),

                    "magnitude": float(
                        record.magnitude
                    ),

                    "catalogue": (
                        record.catalogue
                        or "Local"
                    ),

                    "catalogue_id": (
                        record.catalogue_id
                        or ""
                    ),

                    "source": "SQLite",
                }
            )

        print(
            f"[SQLite] Local objects: "
            f"{len(objects)}"
        )

        return objects

    finally:

        db.close()


# ============================================================
# MERGE CATALOGUES
# ============================================================

def merge_candidate_catalogues(
    *catalogues: List[Dict],
) -> List[Dict]:
    """
    Merge multiple candidate lists and remove duplicates.

    External catalogues are processed before SQLite.
    """

    merged = []
    seen = set()

    for catalogue in catalogues:

        for obj in catalogue:

            name = str(
                obj.get(
                    "name",
                    "",
                )
            ).strip()

            object_type = normalize_object_type(
                obj.get(
                    "object_type",
                    "",
                )
            )

            if not name:
                continue

            key = (
                name.lower(),
                object_type.lower(),
            )

            if key in seen:
                continue

            seen.add(key)

            merged.append(obj)

    return merged


# ============================================================
# BUILD CANDIDATE POOL
# ============================================================

def get_candidate_objects(
    preferred_object_type: str = "Any",
    include_stars: bool = True,
    include_deep_sky: bool = True,
    ngc_limit: int = DEFAULT_NGC_LIMIT,
    star_limit: int = DEFAULT_STAR_LIMIT,
    max_star_magnitude: float = (
        DEFAULT_MAX_STAR_MAGNITUDE
    ),
) -> Dict:

    external_objects = []
    sources = []

    external_source_available = True

    # --------------------------------------------------------
    # NGC / Deep Sky
    # --------------------------------------------------------

    if include_deep_sky:

        try:

            ngc_objects = (
                fetch_ngc_candidates(
                    limit=ngc_limit
                )
            )

            external_objects.extend(
                ngc_objects
            )

            if ngc_objects:

                sources.append(
                    "VizieR NGC 2000.0"
                )

        except Exception as exc:

            print(
                "[WARNING] VizieR NGC "
                f"catalogue unavailable: "
                f"{exc}"
            )

            external_source_available = False

    # --------------------------------------------------------
    # Hipparcos / Stars
    # --------------------------------------------------------

    if include_stars:

        try:

            star_objects = (
                fetch_bright_star_candidates(
                    limit=star_limit,
                    max_magnitude=(
                        max_star_magnitude
                    ),
                )
            )

            external_objects.extend(
                star_objects
            )

            if star_objects:

                sources.append(
                    "VizieR Hipparcos"
                )

        except Exception as exc:

            print(
                "[WARNING] VizieR Hipparcos "
                f"catalogue unavailable: "
                f"{exc}"
            )

            external_source_available = False

    # --------------------------------------------------------
    # SQLite
    # --------------------------------------------------------

    try:

        local_objects = (
            fetch_local_candidates()
        )

    except Exception as exc:

        print(
            "[WARNING] SQLite catalogue "
            f"unavailable: {exc}"
        )

        local_objects = []

    # --------------------------------------------------------
    # Merge
    # --------------------------------------------------------

    all_objects = (
        merge_candidate_catalogues(
            external_objects,
            local_objects,
        )
    )

    # --------------------------------------------------------
    # Object type filter
    # --------------------------------------------------------

    if preferred_object_type not in {
        None,
        "",
        "Any",
        "any",
        "All",
        "all",
    }:

        all_objects = [
            obj
            for obj in all_objects
            if object_type_matches(
                obj.get(
                    "object_type",
                    "",
                ),
                preferred_object_type,
            )
        ]

    # --------------------------------------------------------
    # SQLite source information
    # --------------------------------------------------------

    if local_objects:

        sources.append(
            "AstroVerse SQLite catalogue"
        )

    sources = list(
        dict.fromkeys(
            sources
        )
    )

    print(
        "\n[Candidate Engine]"
    )

    print(
        f"Candidate count: "
        f"{len(all_objects)}"
    )

    print(
        f"Sources: "
        f"{sources}"
    )

    return {
        "objects": all_objects,

        "candidate_count": len(
            all_objects
        ),

        "sources": sources,

        "external_source_available": (
            external_source_available
        ),
    }


# ============================================================
# TIME CONVERSION
# ============================================================

def local_time_to_utc(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
) -> Tuple[
    int,
    int,
    int,
    int,
    int,
]:

    from datetime import datetime, timedelta

    local_datetime = datetime.strptime(
        f"{date} {int(hour):02d}:00",
        "%Y-%m-%d %H:%M",
    )

    utc_datetime = (
        local_datetime
        - timedelta(
            hours=float(
                timezone_offset_hours
            )
        )
    )

    return (
        utc_datetime.year,
        utc_datetime.month,
        utc_datetime.day,
        utc_datetime.hour,
        utc_datetime.minute,
    )


def create_skyfield_time(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
):

    (
        year,
        month,
        day,
        utc_hour,
        utc_minute,
    ) = local_time_to_utc(
        date=date,
        hour=hour,
        timezone_offset_hours=(
            timezone_offset_hours
        ),
    )

    return TS.utc(
        year,
        month,
        day,
        utc_hour,
        utc_minute,
    )


# ============================================================
# SKYFIELD POSITION
# ============================================================

def calculate_deep_sky_position(
    object_data: Dict,
    latitude: float,
    longitude: float,
    skyfield_time,
) -> Dict:
    """
    Calculate the real-time apparent position of a fixed
    deep-sky/catalogue object.

    Skyfield uses Star() for catalogue coordinates.

    The current candidate catalogues provide coordinates and
    magnitude, but this module does not currently load reliable
    distance data for every object.

    Therefore distance_au is returned as None rather than
    exposing Skyfield's artificial default distance for a
    fixed Star() object.

    Returns:
        altitude    : apparent altitude in degrees
        azimuth     : apparent azimuth in degrees
        distance_au : None because reliable distance is not
                      currently available
    """

    star = Star(
        ra_hours=float(
            object_data[
                "ra_hours"
            ]
        ),
        dec_degrees=float(
            object_data[
                "dec_degrees"
            ]
        ),
    )

    observer = (
        EARTH
        + Topos(
            latitude_degrees=float(
                latitude
            ),
            longitude_degrees=float(
                longitude
            ),
        )
    )

    apparent = (
        observer
        .at(skyfield_time)
        .observe(star)
        .apparent()
    )

    altitude, azimuth, _distance = (
        apparent.altaz()
    )

    return {
        "altitude": float(
            altitude.degrees
        ),

        "azimuth": float(
            azimuth.degrees
        ),

        # Distance is intentionally not exposed because
        # reliable catalogue distance is not currently loaded.
        "distance_au": None,
    }


# ============================================================
# OBSERVABILITY
# ============================================================

def is_observable(
    altitude: float,
    minimum_altitude: float = (
        DEFAULT_MIN_ALTITUDE
    ),
) -> bool:

    return (
        float(altitude)
        > float(minimum_altitude)
    )


# ============================================================
# CALCULATE ONE HOUR
# ============================================================

def calculate_realtime_candidates_for_hour(
    date: str,
    hour: int,
    latitude: float,
    longitude: float,
    candidates: List[Dict],
    minimum_altitude: float = (
        DEFAULT_MIN_ALTITUDE
    ),
    timezone_offset_hours: float = 5.5,
) -> List[Dict]:

    skyfield_time = create_skyfield_time(
        date=date,
        hour=hour,
        timezone_offset_hours=(
            timezone_offset_hours
        ),
    )

    visible = []

    for object_data in candidates:

        try:

            position = (
                calculate_deep_sky_position(
                    object_data=object_data,
                    latitude=latitude,
                    longitude=longitude,
                    skyfield_time=skyfield_time,
                )
            )

        except Exception as exc:

            print(
                "[WARNING] Skyfield error "
                f"for "
                f"{object_data.get('name')}: "
                f"{exc}"
            )

            continue

        altitude = position[
            "altitude"
        ]

        if not is_observable(
            altitude=altitude,
            minimum_altitude=(
                minimum_altitude
            ),
        ):
            continue

        result = dict(
            object_data
        )

        result.update(
            {
                "time": (
                    f"{date} "
                    f"{int(hour):02d}:00"
                ),

                "altitude": round(
                    altitude,
                    2,
                ),

                "azimuth": round(
                    position[
                        "azimuth"
                    ],
                    2,
                ),

                "distance_au": position.get(
                    "distance_au"
                ),

                "observable": True,
            }
        )

        visible.append(result)

    return visible


# ============================================================
# MAIN REAL-TIME ENGINE
# ============================================================

def get_realtime_visible_objects(
    date: str,
    latitude: float,
    longitude: float,
    start_hour: int = 20,
    end_hour: int = 24,
    preferred_object_type: str = "Any",
    minimum_altitude: float = (
        DEFAULT_MIN_ALTITUDE
    ),
    timezone_offset_hours: float = 5.5,
    include_stars: bool = True,
    include_deep_sky: bool = True,
    ngc_limit: int = DEFAULT_NGC_LIMIT,
    star_limit: int = DEFAULT_STAR_LIMIT,
    max_star_magnitude: float = (
        DEFAULT_MAX_STAR_MAGNITUDE
    ),
) -> Dict:

    # ========================================================
    # VALIDATION
    # ========================================================

    latitude = float(latitude)
    longitude = float(longitude)

    start_hour = int(start_hour)
    end_hour = int(end_hour)

    if latitude < -90 or latitude > 90:

        raise ValueError(
            "Latitude must be between "
            "-90 and 90 degrees."
        )

    if longitude < -180 or longitude > 180:

        raise ValueError(
            "Longitude must be between "
            "-180 and 180 degrees."
        )

    if start_hour < 0 or start_hour > 23:

        raise ValueError(
            "start_hour must be between "
            "0 and 23."
        )

    if end_hour < 1 or end_hour > 24:

        raise ValueError(
            "end_hour must be between "
            "1 and 24."
        )

    if end_hour <= start_hour:

        raise ValueError(
            "end_hour must be greater "
            "than start_hour."
        )

    # ========================================================
    # BUILD CANDIDATE POOL
    # ========================================================

    candidate_data = (
        get_candidate_objects(
            preferred_object_type=(
                preferred_object_type
            ),

            include_stars=(
                include_stars
            ),

            include_deep_sky=(
                include_deep_sky
            ),

            ngc_limit=ngc_limit,

            star_limit=star_limit,

            max_star_magnitude=(
                max_star_magnitude
            ),
        )
    )

    candidates = candidate_data[
        "objects"
    ]

    # ========================================================
    # REAL-TIME VISIBILITY
    # ========================================================

    visible_objects = []

    evaluation_count = 0

    for hour in range(
        start_hour,
        end_hour,
    ):

        hourly_results = (
            calculate_realtime_candidates_for_hour(
                date=date,

                hour=hour,

                latitude=latitude,

                longitude=longitude,

                candidates=candidates,

                minimum_altitude=(
                    minimum_altitude
                ),

                timezone_offset_hours=(
                    timezone_offset_hours
                ),
            )
        )

        # Every candidate is evaluated
        # for every requested hour.

        evaluation_count += len(
            candidates
        )

        visible_objects.extend(
            hourly_results
        )

    # ========================================================
    # UNIQUE OBSERVABLE OBJECT COUNT
    # ========================================================

    unique_observable_names = {
        str(
            obj.get(
                "name",
                "",
            )
        ).lower()

        for obj in visible_objects

        if obj.get("name")
    }

    # ========================================================
    # RESULT
    # ========================================================

    result = {

        "objects": visible_objects,

        "candidate_count": (
            candidate_data[
                "candidate_count"
            ]
        ),

        "evaluation_count": (
            evaluation_count
        ),

        "observable_object_count": (
            len(
                unique_observable_names
            )
        ),

        "visible_observation_count": (
            len(
                visible_objects
            )
        ),

        "sources": (
            candidate_data[
                "sources"
            ]
        ),

        "external_source_available": (
            candidate_data[
                "external_source_available"
            ]
        ),

        "minimum_altitude": float(
            minimum_altitude
        ),

        "date": date,

        "latitude": latitude,

        "longitude": longitude,

        "observation_window": (
            f"{start_hour:02d}:00-"
            f"{end_hour:02d}:00"
        ),
    }

    # ========================================================
    # DEBUG SUMMARY
    # ========================================================

    print(
        "\n"
        + "=" * 70
    )

    print(
        "REAL-TIME CANDIDATE ENGINE"
    )

    print(
        "=" * 70
    )

    print(
        f"Candidates: "
        f"{result['candidate_count']}"
    )

    print(
        f"Object/hour evaluations: "
        f"{result['evaluation_count']}"
    )

    print(
        f"Observable unique objects: "
        f"{result['observable_object_count']}"
    )

    print(
        f"Visible observations: "
        f"{result['visible_observation_count']}"
    )

    print(
        f"Sources: "
        f"{result['sources']}"
    )

    print(
        "=" * 70
    )

    return result


# ============================================================
# BEST OBSERVATION PER OBJECT
# ============================================================

def get_best_observation_per_object(
    visible_objects: List[Dict],
) -> List[Dict]:
    """
    Return one observation for every unique object.

    The observation with the highest altitude
    is selected.

    NOTE:
    This helper is only for the real-time candidate engine.
    A-MARS recommendation.py selects the best observation
    using AstroScore after all scoring factors are calculated.
    """

    best_by_object = {}

    for obj in visible_objects:

        name = str(
            obj.get(
                "name",
                "",
            )
        ).strip()

        if not name:
            continue

        existing = (
            best_by_object.get(
                name
            )
        )

        if existing is None:

            best_by_object[
                name
            ] = obj

            continue

        current_altitude = float(
            obj.get(
                "altitude",
                0.0,
            )
        )

        existing_altitude = float(
            existing.get(
                "altitude",
                0.0,
            )
        )

        if current_altitude > existing_altitude:

            best_by_object[
                name
            ] = obj

    results = list(
        best_by_object.values()
    )

    results.sort(
        key=lambda item: float(
            item.get(
                "altitude",
                0.0,
            )
        ),
        reverse=True,
    )

    return results


# ============================================================
# DEVELOPMENT TEST
# ============================================================

if __name__ == "__main__":

    print(
        "=" * 70
    )

    print(
        "AstroVerse AI"
    )

    print(
        "Real-Time Astronomical Candidate Engine"
    )

    print(
        "=" * 70
    )

    try:

        result = (
            get_realtime_visible_objects(

                date="2026-09-07",

                # Pune
                latitude=18.5204,
                longitude=73.8567,

                start_hour=20,
                end_hour=24,

                preferred_object_type="Any",

                minimum_altitude=10.0,

                timezone_offset_hours=5.5,

                include_stars=True,

                include_deep_sky=True,

                ngc_limit=20000,

                star_limit=5000,

                max_star_magnitude=6.5,
            )
        )

        print(
            "\n"
            "Candidate count:",
            result[
                "candidate_count"
            ],
        )

        print(
            "Total evaluations:",
            result[
                "evaluation_count"
            ],
        )

        print(
            "Observable objects:",
            result[
                "observable_object_count"
            ],
        )

        print(
            "Visible observations:",
            result[
                "visible_observation_count"
            ],
        )

        print(
            "\nSources:"
        )

        for source in result[
            "sources"
        ]:

            print(
                " -",
                source,
            )

        # ----------------------------------------------------
        # Best observation per object
        # ----------------------------------------------------

        best_objects = (
            get_best_observation_per_object(
                result[
                    "objects"
                ]
            )
        )

        print(
            "\nTop observable candidates "
            "by altitude:"
        )

        for obj in best_objects[:20]:

            print(
                f"{obj['name']:20} "
                f"{obj['object_type']:15} "
                f"Alt="
                f"{obj['altitude']:6.2f}° "
                f"Az="
                f"{obj['azimuth']:6.2f}° "
                f"Mag="
                f"{obj['magnitude']:6.2f} "
                f"Time="
                f"{obj['time']}"
            )

    except Exception as exc:

        print(
            "\n"
            "Real-time engine error:"
        )

        print(exc)