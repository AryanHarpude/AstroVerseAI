from datetime import datetime, timedelta
from typing import Dict, List, Optional

from skyfield.api import load, Star, Topos

from app.database.database import SessionLocal
from app.database.models import CelestialObject


# ============================================================
# LOAD ASTRONOMY DATA
# ============================================================

eph = load("de421.bsp")
ts = load.timescale()
earth = eph["earth"]


# ============================================================
# PLANET CATALOGUE
# ============================================================
#
# Planet positions are calculated dynamically with Skyfield.
#
# The reference magnitude is used by the current scoring model.
# It can later be replaced with a more advanced dynamic
# planetary brightness calculation.
# ============================================================

PLANETS = [
    {
        "name": "Mercury",
        "object_type": "Planet",
        "ephemeris_key": "mercury",
        "magnitude": -0.4,
    },
    {
        "name": "Venus",
        "object_type": "Planet",
        "ephemeris_key": "venus",
        "magnitude": -4.0,
    },
    {
        "name": "Mars",
        "object_type": "Planet",
        "ephemeris_key": "mars",
        "magnitude": -0.5,
    },
    {
        "name": "Jupiter",
        "object_type": "Planet",
        "ephemeris_key": "jupiter barycenter",
        "magnitude": -2.5,
    },
    {
        "name": "Saturn",
        "object_type": "Planet",
        "ephemeris_key": "saturn barycenter",
        "magnitude": 0.5,
    },
]


# ============================================================
# LOAD CATALOGUE OBJECTS FROM SQLITE
# ============================================================

def get_catalogue_objects():
    """
    Load fixed celestial objects from the SQLite catalogue.

    Catalogue objects include:
        - Stars
        - Galaxies
        - Nebulae
        - Star clusters

    RA and Dec come from the astronomical catalogue.

    Skyfield uses RA/Dec together with the observer's
    location and observation time to calculate the
    object's apparent altitude and azimuth.
    """

    db = SessionLocal()

    try:
        records = (
            db.query(CelestialObject)
            .order_by(CelestialObject.id)
            .all()
        )

        objects = []

        for record in records:
            objects.append(
                {
                    "name": record.name,
                    "object_type": record.object_type,
                    "ra_hours": record.ra_hours,
                    "dec_degrees": record.dec_degrees,
                    "magnitude": record.magnitude,
                }
            )

        return objects

    finally:
        db.close()


# ============================================================
# LOCAL TIME -> UTC
# ============================================================

def local_time_to_utc(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
):
    """
    Convert local observation time to UTC.

    Default:
        UTC+5:30 (India Standard Time)

    The offset can be supplied by the caller for locations
    outside India.

    Example:
        20:00 at UTC+5:30
        -> 14:30 UTC
    """

    local_datetime = datetime.strptime(
        f"{date} {hour:02d}:00",
        "%Y-%m-%d %H:%M",
    )

    utc_datetime = (
        local_datetime
        - timedelta(
            hours=float(timezone_offset_hours)
        )
    )

    return utc_datetime


# ============================================================
# SKYFIELD TIME
# ============================================================

def create_skyfield_time(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
):
    """
    Create a Skyfield UTC time from the user's local
    observation date and hour.
    """

    utc_datetime = local_time_to_utc(
        date=date,
        hour=hour,
        timezone_offset_hours=timezone_offset_hours,
    )

    return ts.utc(
        utc_datetime.year,
        utc_datetime.month,
        utc_datetime.day,
        utc_datetime.hour,
        utc_datetime.minute,
        utc_datetime.second,
    )


# ============================================================
# FIXED OBJECT POSITION
# ============================================================

def calculate_fixed_object_visibility(
    object_data: Dict,
    date: str,
    latitude: float,
    longitude: float,
    hour: int,
    timezone_offset_hours: float = 5.5,
):
    """
    Calculate altitude, azimuth and visibility for a fixed
    celestial object such as a star, galaxy, nebula or cluster.
    """

    t = create_skyfield_time(
        date=date,
        hour=hour,
        timezone_offset_hours=timezone_offset_hours,
    )

    observer = earth + Topos(
        latitude_degrees=latitude,
        longitude_degrees=longitude,
    )

    star = Star(
        ra_hours=object_data["ra_hours"],
        dec_degrees=object_data["dec_degrees"],
    )

    astrometric = observer.at(t).observe(star)

    apparent = astrometric.apparent()

    altitude, azimuth, distance = apparent.altaz()

    altitude_degrees = float(
        altitude.degrees
    )

    azimuth_degrees = float(
        azimuth.degrees
    )

    visible = altitude_degrees > 10.0

    return {
        "name": object_data["name"],
        "object_type": object_data["object_type"],
        "magnitude": float(
            object_data["magnitude"]
        ),
        "altitude": round(
            altitude_degrees,
            2,
        ),
        "azimuth": round(
            azimuth_degrees,
            2,
        ),
        "visible": visible,
        "time": (
            f"{date}T{hour:02d}:00"
        ),
    }


# ============================================================
# PLANET POSITION
# ============================================================

def calculate_planet_visibility(
    planet_data: Dict,
    date: str,
    latitude: float,
    longitude: float,
    hour: int,
    timezone_offset_hours: float = 5.5,
):
    """
    Calculate the apparent altitude and azimuth of a planet
    using the Skyfield ephemeris.
    """

    t = create_skyfield_time(
        date=date,
        hour=hour,
        timezone_offset_hours=timezone_offset_hours,
    )

    observer = earth + Topos(
        latitude_degrees=latitude,
        longitude_degrees=longitude,
    )

    try:
        planet = eph[
            planet_data["ephemeris_key"]
        ]

    except KeyError:
        return None

    astrometric = observer.at(t).observe(
        planet
    )

    apparent = astrometric.apparent()

    altitude, azimuth, distance = (
        apparent.altaz()
    )

    altitude_degrees = float(
        altitude.degrees
    )

    azimuth_degrees = float(
        azimuth.degrees
    )

    visible = altitude_degrees > 10.0

    return {
        "name": planet_data["name"],
        "object_type": planet_data["object_type"],
        "magnitude": float(
            planet_data["magnitude"]
        ),
        "altitude": round(
            altitude_degrees,
            2,
        ),
        "azimuth": round(
            azimuth_degrees,
            2,
        ),
        "visible": visible,
        "time": (
            f"{date}T{hour:02d}:00"
        ),
    }


# ============================================================
# FILTER OBJECT TYPE
# ============================================================

def object_type_matches(
    object_data_type: str,
    preferred_object_type: str,
):
    """
    Determine whether an object matches the user's
    preferred object category.
    """

    preferred = (
        str(preferred_object_type)
        .strip()
        .lower()
    )

    actual = (
        str(object_data_type)
        .strip()
        .lower()
    )

    if preferred in {
        "",
        "any",
        "all",
    }:
        return True

    # Direct category match
    if preferred == actual:
        return True

    # Common aliases
    aliases = {
        "planet": {"planet"},
        "star": {"star"},
        "galaxy": {"galaxy"},
        "nebula": {"nebula"},
        "star cluster": {
            "star cluster",
            "cluster",
        },
    }

    if preferred in aliases:
        return actual in aliases[
            preferred
        ]

    return False


# ============================================================
# GET VISIBLE CELESTIAL OBJECTS
# ============================================================

def get_visible_objects(
    date,
    latitude,
    longitude,
    start_hour=20,
    end_hour=24,
    preferred_object_type="Any",
    timezone_offset_hours=5.5,
):
    """
    Find visible celestial objects during the requested
    local observation window.

    Fixed catalogue objects are loaded dynamically from
    the SQLite celestial_objects table.

    Planet positions are calculated dynamically using
    the Skyfield ephemeris.

    The preferred object type is used to filter candidates.

    Examples:
        preferred_object_type="Planet"
            -> Planet candidates

        preferred_object_type="Galaxy"
            -> Galaxy candidates from SQLite

        preferred_object_type="Any"
            -> All supported candidates
    """

    visible_objects: List[Dict] = []

    # --------------------------------------------------------
    # Validate observation window
    # --------------------------------------------------------

    if start_hour < 0 or start_hour > 23:
        raise ValueError(
            "start_hour must be between 0 and 23."
        )

    if end_hour < 1 or end_hour > 24:
        raise ValueError(
            "end_hour must be between 1 and 24."
        )

    if start_hour >= end_hour:
        raise ValueError(
            "end_hour must be greater than start_hour."
        )

    # --------------------------------------------------------
    # Load catalogue objects ONCE
    # --------------------------------------------------------
    #
    # This replaces the old hard-coded CELESTIAL_OBJECTS list.
    #
    # --------------------------------------------------------

    catalogue_objects = get_catalogue_objects()

    # --------------------------------------------------------
    # Loop through requested hours
    # --------------------------------------------------------

    for hour in range(
        start_hour,
        end_hour,
    ):

        # ====================================================
        # FIXED CATALOGUE OBJECTS
        # ====================================================

        for object_data in catalogue_objects:

            if not object_type_matches(
                object_data["object_type"],
                preferred_object_type,
            ):
                continue

            result = (
                calculate_fixed_object_visibility(
                    object_data=object_data,
                    date=date,
                    latitude=latitude,
                    longitude=longitude,
                    hour=hour,
                    timezone_offset_hours=(
                        timezone_offset_hours
                    ),
                )
            )

            if result["visible"]:
                visible_objects.append(
                    result
                )

        # ====================================================
        # PLANETS
        # ====================================================

        for planet_data in PLANETS:

            if not object_type_matches(
                planet_data["object_type"],
                preferred_object_type,
            ):
                continue

            result = (
                calculate_planet_visibility(
                    planet_data=planet_data,
                    date=date,
                    latitude=latitude,
                    longitude=longitude,
                    hour=hour,
                    timezone_offset_hours=(
                        timezone_offset_hours
                    ),
                )
            )

            if (
                result is not None
                and result["visible"]
            ):
                visible_objects.append(
                    result
                )

    return visible_objects


# ============================================================
# DATABASE + SKYFIELD TEST
# ============================================================

if __name__ == "__main__":

    latitude = 18.5204
    longitude = 73.8567
    date = "2026-08-25"

    print()
    print(
        "AstroVerse AI - Celestial Visibility Test"
    )
    print(
        "=========================================="
    )

    print(
        "Location: Pune, Maharashtra"
    )

    print(
        f"Latitude: {latitude}"
    )

    print(
        f"Longitude: {longitude}"
    )

    print(
        "Timezone Offset: UTC+5:30"
    )

    # --------------------------------------------------------
    # DATABASE TEST
    # --------------------------------------------------------

    catalogue_objects = get_catalogue_objects()

    print()
    print(
        "---- DATABASE CATALOGUE ----"
    )

    print(
        f"Total catalogue objects: "
        f"{len(catalogue_objects)}"
    )

    for index, obj in enumerate(
        catalogue_objects[:5],
        start=1,
    ):
        print(
            f"{index}. {obj['name']}"
        )
        print(
            f"   Type: {obj['object_type']}"
        )
        print(
            f"   RA: {obj['ra_hours']} hours"
        )
        print(
            f"   Dec: {obj['dec_degrees']}°"
        )
        print(
            f"   Magnitude: {obj['magnitude']}"
        )
        print(
            "----------------------------------"
        )

    # --------------------------------------------------------
    # PLANET TEST
    # --------------------------------------------------------

    print()
    print(
        "---- PLANETS ----"
    )

    planets = get_visible_objects(
        date=date,
        latitude=latitude,
        longitude=longitude,
        start_hour=20,
        end_hour=24,
        preferred_object_type="Planet",
        timezone_offset_hours=5.5,
    )

    for index, obj in enumerate(
        planets,
        start=1,
    ):
        print(
            f"{index}. {obj['name']}"
        )

        print(
            f"   Type: {obj['object_type']}"
        )

        print(
            f"   Time: {obj['time']}"
        )

        print(
            f"   Altitude: {obj['altitude']}°"
        )

        print(
            f"   Azimuth: {obj['azimuth']}°"
        )

        print(
            f"   Magnitude: {obj['magnitude']}"
        )

        print(
            f"   Visible: {obj['visible']}"
        )

        print(
            "----------------------------------"
        )

    # --------------------------------------------------------
    # CATALOGUE OBJECT TEST
    # --------------------------------------------------------

    print()
    print(
        "---- CATALOGUE OBJECTS ----"
    )

    catalogue_visible = get_visible_objects(
        date=date,
        latitude=latitude,
        longitude=longitude,
        start_hour=20,
        end_hour=24,
        preferred_object_type="Any",
        timezone_offset_hours=5.5,
    )

    # Only show non-planet catalogue objects
    catalogue_visible = [
        obj
        for obj in catalogue_visible
        if obj["object_type"] != "Planet"
    ]

    for index, obj in enumerate(
        catalogue_visible[:20],
        start=1,
    ):
        print(
            f"{index}. {obj['name']}"
        )

        print(
            f"   Type: {obj['object_type']}"
        )

        print(
            f"   Time: {obj['time']}"
        )

        print(
            f"   Altitude: {obj['altitude']}°"
        )

        print(
            f"   Azimuth: {obj['azimuth']}°"
        )

        print(
            f"   Magnitude: {obj['magnitude']}"
        )

        print(
            f"   Visible: {obj['visible']}"
        )

        print(
            "----------------------------------"
        )