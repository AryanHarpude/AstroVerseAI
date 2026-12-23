from datetime import datetime, timedelta
from typing import Dict, List

from skyfield.api import load, Star, Topos


# ============================================================
# LOAD SKYFIELD ASTRONOMY DATA
# ============================================================

eph = load("de421.bsp")
ts = load.timescale()
earth = eph["earth"]


# ============================================================
# STAR CATALOGUE
# ============================================================
#
# RA is stored in hours.
# DEC is stored in degrees.
#
# These are fixed deep-sky/star catalogue positions.
# Skyfield converts them into apparent altitude/azimuth
# for the selected observer, date and time.
# ============================================================

STARS = [

    # -------------------------
    # URSA MAJOR
    # -------------------------

    {
        "name": "Dubhe",
        "constellation": "Ursa Major",
        "ra_hours": 11.0621,
        "dec_degrees": 61.7510,
        "magnitude": 1.79,
    },

    {
        "name": "Phecda",
        "constellation": "Ursa Major",
        "ra_hours": 11.8970,
        "dec_degrees": 53.6948,
        "magnitude": 2.44,
    },

    {
        "name": "Megrez",
        "constellation": "Ursa Major",
        "ra_hours": 12.2570,
        "dec_degrees": 57.0326,
        "magnitude": 3.31,
    },

    {
        "name": "Alioth",
        "constellation": "Ursa Major",
        "ra_hours": 12.9005,
        "dec_degrees": 55.9598,
        "magnitude": 1.77,
    },

    {
        "name": "Mizar",
        "constellation": "Ursa Major",
        "ra_hours": 13.3988,
        "dec_degrees": 54.9254,
        "magnitude": 2.23,
    },

    {
        "name": "Alkaid",
        "constellation": "Ursa Major",
        "ra_hours": 13.7923,
        "dec_degrees": 49.3133,
        "magnitude": 1.86,
    },


    # -------------------------
    # LYRA
    # -------------------------

    {
        "name": "Vega",
        "constellation": "Lyra",
        "ra_hours": 18.6156,
        "dec_degrees": 38.7837,
        "magnitude": 0.03,
    },


    # -------------------------
    # CYGNUS
    # -------------------------

    {
        "name": "Deneb",
        "constellation": "Cygnus",
        "ra_hours": 20.6905,
        "dec_degrees": 45.2803,
        "magnitude": 1.25,
    },

    {
        "name": "Sadr",
        "constellation": "Cygnus",
        "ra_hours": 20.3705,
        "dec_degrees": 40.2567,
        "magnitude": 2.23,
    },

    {
        "name": "Albireo",
        "constellation": "Cygnus",
        "ra_hours": 19.5120,
        "dec_degrees": 27.9597,
        "magnitude": 3.05,
    },


    # -------------------------
    # AQUILA
    # -------------------------

    {
        "name": "Altair",
        "constellation": "Aquila",
        "ra_hours": 19.8464,
        "dec_degrees": 8.8683,
        "magnitude": 0.77,
    },

    {
        "name": "Tarazed",
        "constellation": "Aquila",
        "ra_hours": 19.7700,
        "dec_degrees": 10.6133,
        "magnitude": 2.72,
    },


    # -------------------------
    # CASSIOPEIA
    # -------------------------

    {
        "name": "Schedar",
        "constellation": "Cassiopeia",
        "ra_hours": 0.6751,
        "dec_degrees": 56.5373,
        "magnitude": 2.24,
    },

    {
        "name": "Caph",
        "constellation": "Cassiopeia",
        "ra_hours": 0.1529,
        "dec_degrees": 59.1498,
        "magnitude": 2.28,
    },

    {
        "name": "Gamma Cassiopeiae",
        "constellation": "Cassiopeia",
        "ra_hours": 0.9451,
        "dec_degrees": 60.7167,
        "magnitude": 2.47,
    },

    {
        "name": "Ruchbah",
        "constellation": "Cassiopeia",
        "ra_hours": 1.4302,
        "dec_degrees": 60.2353,
        "magnitude": 2.68,
    },

    {
        "name": "Segin",
        "constellation": "Cassiopeia",
        "ra_hours": 1.9066,
        "dec_degrees": 63.6701,
        "magnitude": 3.35,
    },


    # -------------------------
    # URSA MINOR
    # -------------------------

    {
        "name": "Polaris",
        "constellation": "Ursa Minor",
        "ra_hours": 2.5303,
        "dec_degrees": 89.2641,
        "magnitude": 1.98,
    },

    {
        "name": "Kochab",
        "constellation": "Ursa Minor",
        "ra_hours": 14.8451,
        "dec_degrees": 74.1554,
        "magnitude": 2.08,
    },

    {
        "name": "Pherkad",
        "constellation": "Ursa Minor",
        "ra_hours": 15.3455,
        "dec_degrees": 71.8340,
        "magnitude": 3.05,
    },


    # -------------------------
    # ANDROMEDA
    # -------------------------

    {
        "name": "Alpheratz",
        "constellation": "Andromeda",
        "ra_hours": 0.1398,
        "dec_degrees": 29.0904,
        "magnitude": 2.06,
    },


    # -------------------------
    # SCORPIUS
    # -------------------------

    {
        "name": "Antares",
        "constellation": "Scorpius",
        "ra_hours": 16.4901,
        "dec_degrees": -26.4319,
        "magnitude": 0.96,
    },

    {
        "name": "Shaula",
        "constellation": "Scorpius",
        "ra_hours": 17.5602,
        "dec_degrees": -37.1038,
        "magnitude": 1.63,
    },
]


# ============================================================
# CONSTELLATION CONNECTIONS
# ============================================================

CONSTELLATION_LINES = [

    {
        "constellation": "Ursa Major",
        "from": "Phecda",
        "to": "Megrez",
    },

    {
        "constellation": "Ursa Major",
        "from": "Megrez",
        "to": "Dubhe",
    },

    {
        "constellation": "Ursa Major",
        "from": "Megrez",
        "to": "Alioth",
    },

    {
        "constellation": "Ursa Major",
        "from": "Alioth",
        "to": "Mizar",
    },

    {
        "constellation": "Ursa Major",
        "from": "Mizar",
        "to": "Alkaid",
    },

    {
        "constellation": "Cygnus",
        "from": "Deneb",
        "to": "Sadr",
    },

    {
        "constellation": "Cygnus",
        "from": "Sadr",
        "to": "Albireo",
    },

    {
        "constellation": "Aquila",
        "from": "Altair",
        "to": "Tarazed",
    },

    {
        "constellation": "Cassiopeia",
        "from": "Caph",
        "to": "Schedar",
    },

    {
        "constellation": "Cassiopeia",
        "from": "Schedar",
        "to": "Gamma Cassiopeiae",
    },

    {
        "constellation": "Cassiopeia",
        "from": "Gamma Cassiopeiae",
        "to": "Ruchbah",
    },

    {
        "constellation": "Cassiopeia",
        "from": "Ruchbah",
        "to": "Segin",
    },

    {
        "constellation": "Ursa Minor",
        "from": "Polaris",
        "to": "Kochab",
    },

    {
        "constellation": "Ursa Minor",
        "from": "Kochab",
        "to": "Pherkad",
    },

    {
        "constellation": "Scorpius",
        "from": "Antares",
        "to": "Shaula",
    },
]


# ============================================================
# PLANETS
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
# LOCAL TIME -> UTC
# ============================================================

def local_time_to_utc(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
):

    local_datetime = datetime.strptime(
        f"{date} {hour:02d}:00",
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

    return utc_datetime


# ============================================================
# SKYFIELD TIME
# ============================================================

def create_skyfield_time(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
):

    utc_datetime = local_time_to_utc(
        date=date,
        hour=hour,
        timezone_offset_hours=
        timezone_offset_hours,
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
# FIXED STAR POSITION
# ============================================================

def calculate_fixed_object_visibility(
    object_data: Dict,
    date: str,
    latitude: float,
    longitude: float,
    hour: int,
    timezone_offset_hours: float = 5.5,
):

    t = create_skyfield_time(
        date=date,
        hour=hour,
        timezone_offset_hours=
        timezone_offset_hours,
    )

    observer = earth + Topos(
        latitude_degrees=latitude,
        longitude_degrees=longitude,
    )

    star = Star(
        ra_hours=object_data["ra_hours"],
        dec_degrees=object_data["dec_degrees"],
    )

    astrometric = (
        observer.at(t).observe(star)
    )

    apparent = (
        astrometric.apparent()
    )

    altitude, azimuth, distance = (
        apparent.altaz()
    )

    altitude_degrees = float(
        altitude.degrees
    )

    azimuth_degrees = float(
        azimuth.degrees
    )

    visible = (
        altitude_degrees > 5.0
    )

    return {

        "name":
            object_data["name"],

        "constellation":
            object_data.get(
                "constellation",
                "Unknown",
            ),

        "object_type":
            "Star",

        "magnitude":
            float(
                object_data["magnitude"]
            ),

        "altitude":
            round(
                altitude_degrees,
                2,
            ),

        "azimuth":
            round(
                azimuth_degrees,
                2,
            ),

        "visible":
            visible,

        "time":
            f"{date}T{hour:02d}:00",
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

    t = create_skyfield_time(
        date=date,
        hour=hour,
        timezone_offset_hours=
        timezone_offset_hours,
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

    astrometric = (
        observer.at(t).observe(planet)
    )

    apparent = (
        astrometric.apparent()
    )

    altitude, azimuth, distance = (
        apparent.altaz()
    )

    altitude_degrees = float(
        altitude.degrees
    )

    azimuth_degrees = float(
        azimuth.degrees
    )

    visible = (
        altitude_degrees > 5.0
    )

    return {

        "name":
            planet_data["name"],

        "constellation":
            None,

        "object_type":
            planet_data["object_type"],

        "magnitude":
            float(
                planet_data["magnitude"]
            ),

        "altitude":
            round(
                altitude_degrees,
                2,
            ),

        "azimuth":
            round(
                azimuth_degrees,
                2,
            ),

        "visible":
            visible,

        "time":
            f"{date}T{hour:02d}:00",
    }


# ============================================================
# GET VISIBLE OBJECTS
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

    visible_objects: List[Dict] = []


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


    preferred = (
        str(
            preferred_object_type
        )
        .strip()
        .lower()
    )


    for hour in range(
        start_hour,
        end_hour,
    ):


        # ----------------------------------------------------
        # STARS
        # ----------------------------------------------------

        if preferred in {
            "any",
            "all",
            "star",
        }:

            for star_data in STARS:

                result = (
                    calculate_fixed_object_visibility(
                        object_data=
                            star_data,
                        date=date,
                        latitude=latitude,
                        longitude=longitude,
                        hour=hour,
                        timezone_offset_hours=
                            timezone_offset_hours,
                    )
                )

                if result["visible"]:

                    visible_objects.append(
                        result
                    )


        # ----------------------------------------------------
        # PLANETS
        # ----------------------------------------------------

        if preferred in {
            "any",
            "all",
            "planet",
        }:

            for planet_data in PLANETS:

                result = (
                    calculate_planet_visibility(
                        planet_data=
                            planet_data,
                        date=date,
                        latitude=latitude,
                        longitude=longitude,
                        hour=hour,
                        timezone_offset_hours=
                            timezone_offset_hours,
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
# SKYFIELD MAP
#
# Returns one observation timestamp and removes duplicate
# hourly entries so the frontend gets one position/object.
# ============================================================

def get_skyfield_map(
    date: str,
    latitude: float,
    longitude: float,
    hour: int = 20,
    timezone_offset_hours: float = 5.5,
):

    objects = get_visible_objects(
        date=date,
        latitude=latitude,
        longitude=longitude,
        start_hour=hour,
        end_hour=min(
            hour + 1,
            24,
        ),
        preferred_object_type="Any",
        timezone_offset_hours=
        timezone_offset_hours,
    )


    stars = [
        obj
        for obj in objects
        if obj.get(
            "object_type"
        ) == "Star"
    ]


    planets = [
        obj
        for obj in objects
        if obj.get(
            "object_type"
        ) == "Planet"
    ]


    return {

        "project":
            "AstroVerse AI",

        "engine":
            "Skyfield",

        "date":
            date,

        "time":
            f"{date}T{hour:02d}:00",

        "latitude":
            latitude,

        "longitude":
            longitude,

        "stars":
            stars,

        "planets":
            planets,

        "constellation_lines":
            CONSTELLATION_LINES,

        "constellations":
            sorted(
                set(
                    star["constellation"]
                    for star in stars
                    if star.get(
                        "constellation"
                    )
                )
            ),
    }


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    latitude = 18.5204
    longitude = 73.8567
    date = "2026-08-25"
    hour = 21


    print()
    print(
        "AstroVerse AI - Skyfield Test"
    )
    print(
        "=============================="
    )

    print(
        f"Location: Pune"
    )

    print(
        f"Latitude: {latitude}"
    )

    print(
        f"Longitude: {longitude}"
    )

    print(
        f"Date: {date}"
    )

    print(
        f"Time: {hour:02d}:00 IST"
    )


    data = get_skyfield_map(
        date=date,
        latitude=latitude,
        longitude=longitude,
        hour=hour,
    )


    print()
    print(
        "---- STARS ----"
    )


    for index, star in enumerate(
        data["stars"],
        start=1,
    ):

        print(
            f"{index}. "
            f"{star['name']} "
            f"({star.get('constellation')})"
        )

        print(
            f"   Altitude: "
            f"{star['altitude']}°"
        )

        print(
            f"   Azimuth: "
            f"{star['azimuth']}°"
        )

        print(
            f"   Magnitude: "
            f"{star['magnitude']}"
        )


    print()
    print(
        "---- PLANETS ----"
    )


    for planet in data[
        "planets"
    ]:

        print(
            f"{planet['name']}: "
            f"{planet['altitude']}° / "
            f"{planet['azimuth']}°"
        )