from datetime import datetime, timedelta
from typing import Dict, List, Optional

from skyfield.api import load, Star, Topos


# ============================================================
# LOAD SKYFIELD ASTRONOMY DATA
# ============================================================

eph = load("de421.bsp")
ts = load.timescale()
earth = eph["earth"]


# ============================================================
# BRIGHT STAR CATALOGUE
# ============================================================
#
# RA  = Right Ascension in hours
# Dec = Declination in degrees
#
# These are catalogue coordinates.
# Skyfield calculates their apparent Altitude and Azimuth
# dynamically according to:
#
#   - observation date
#   - observation time
#   - latitude
#   - longitude
#
# ============================================================

SKY_MAP_STARS: List[Dict] = [

    # --------------------------------------------------------
    # ORION
    # --------------------------------------------------------

    {
        "name": "Betelgeuse",
        "constellation": "Orion",
        "ra_hours": 5.9195,
        "dec_degrees": 7.4071,
        "magnitude": 0.42,
    },
    {
        "name": "Bellatrix",
        "constellation": "Orion",
        "ra_hours": 5.4189,
        "dec_degrees": 6.3497,
        "magnitude": 1.64,
    },
    {
        "name": "Alnilam",
        "constellation": "Orion",
        "ra_hours": 5.6036,
        "dec_degrees": -1.2019,
        "magnitude": 1.69,
    },
    {
        "name": "Alnitak",
        "constellation": "Orion",
        "ra_hours": 5.6793,
        "dec_degrees": -1.9426,
        "magnitude": 1.74,
    },
    {
        "name": "Mintaka",
        "constellation": "Orion",
        "ra_hours": 5.5334,
        "dec_degrees": -0.2991,
        "magnitude": 2.23,
    },
    {
        "name": "Rigel",
        "constellation": "Orion",
        "ra_hours": 5.2423,
        "dec_degrees": -8.2016,
        "magnitude": 0.13,
    },
    {
        "name": "Saiph",
        "constellation": "Orion",
        "ra_hours": 5.7959,
        "dec_degrees": -9.6696,
        "magnitude": 2.06,
    },

    # --------------------------------------------------------
    # URSA MAJOR
    # --------------------------------------------------------

    {
        "name": "Dubhe",
        "constellation": "Ursa Major",
        "ra_hours": 11.0621,
        "dec_degrees": 61.7510,
        "magnitude": 1.79,
    },
    {
        "name": "Merak",
        "constellation": "Ursa Major",
        "ra_hours": 11.0307,
        "dec_degrees": 56.3824,
        "magnitude": 2.37,
    },
    {
        "name": "Phecda",
        "constellation": "Ursa Major",
        "ra_hours": 11.8972,
        "dec_degrees": 53.6948,
        "magnitude": 2.44,
    },
    {
        "name": "Megrez",
        "constellation": "Ursa Major",
        "ra_hours": 12.2571,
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
        "ra_hours": 13.3989,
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

    # --------------------------------------------------------
    # TAURUS
    # --------------------------------------------------------

    {
        "name": "Aldebaran",
        "constellation": "Taurus",
        "ra_hours": 4.5987,
        "dec_degrees": 16.5093,
        "magnitude": 0.85,
    },
    {
        "name": "Elnath",
        "constellation": "Taurus",
        "ra_hours": 5.4382,
        "dec_degrees": 28.6075,
        "magnitude": 1.65,
    },

    # --------------------------------------------------------
    # GEMINI
    # --------------------------------------------------------

    {
        "name": "Pollux",
        "constellation": "Gemini",
        "ra_hours": 7.7553,
        "dec_degrees": 28.0262,
        "magnitude": 1.14,
    },
    {
        "name": "Castor",
        "constellation": "Gemini",
        "ra_hours": 7.5767,
        "dec_degrees": 31.8883,
        "magnitude": 1.58,
    },

    # --------------------------------------------------------
    # CANIS MAJOR
    # --------------------------------------------------------

    {
        "name": "Sirius",
        "constellation": "Canis Major",
        "ra_hours": 6.7525,
        "dec_degrees": -16.7161,
        "magnitude": -1.46,
    },
    {
        "name": "Adhara",
        "constellation": "Canis Major",
        "ra_hours": 6.9771,
        "dec_degrees": -28.9721,
        "magnitude": 1.50,
    },

    # --------------------------------------------------------
    # CANIS MINOR
    # --------------------------------------------------------

    {
        "name": "Procyon",
        "constellation": "Canis Minor",
        "ra_hours": 7.6550,
        "dec_degrees": 5.2250,
        "magnitude": 0.34,
    },

    # --------------------------------------------------------
    # LYRA
    # --------------------------------------------------------

    {
        "name": "Vega",
        "constellation": "Lyra",
        "ra_hours": 18.6156,
        "dec_degrees": 38.7837,
        "magnitude": 0.03,
    },

    # --------------------------------------------------------
    # CYGNUS
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # AQUILA
    # --------------------------------------------------------

    {
        "name": "Altair",
        "constellation": "Aquila",
        "ra_hours": 19.8463,
        "dec_degrees": 8.8683,
        "magnitude": 0.77,
    },
    {
        "name": "Tarazed",
        "constellation": "Aquila",
        "ra_hours": 19.7710,
        "dec_degrees": 10.6133,
        "magnitude": 2.72,
    },

    # --------------------------------------------------------
    # CASSIOPEIA
    # --------------------------------------------------------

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
        "ra_hours": 1.4306,
        "dec_degrees": 60.2353,
        "magnitude": 2.68,
    },
    {
        "name": "Segin",
        "constellation": "Cassiopeia",
        "ra_hours": 1.9067,
        "dec_degrees": 63.6701,
        "magnitude": 3.35,
    },

    # --------------------------------------------------------
    # URSA MINOR
    # --------------------------------------------------------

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
        "dec_degrees": 74.1555,
        "magnitude": 2.08,
    },
    {
        "name": "Pherkad",
        "constellation": "Ursa Minor",
        "ra_hours": 15.3455,
        "dec_degrees": 71.8339,
        "magnitude": 3.05,
    },

    # --------------------------------------------------------
    # ANDROMEDA
    # --------------------------------------------------------

    {
        "name": "Alpheratz",
        "constellation": "Andromeda",
        "ra_hours": 0.1398,
        "dec_degrees": 29.0904,
        "magnitude": 2.06,
    },
    {
        "name": "Mirach",
        "constellation": "Andromeda",
        "ra_hours": 1.1622,
        "dec_degrees": 35.6208,
        "magnitude": 2.07,
    },
    {
        "name": "Almach",
        "constellation": "Andromeda",
        "ra_hours": 2.0649,
        "dec_degrees": 42.3297,
        "magnitude": 2.10,
    },

    # --------------------------------------------------------
    # SCORPIUS
    # --------------------------------------------------------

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
        "ra_hours": 17.5601,
        "dec_degrees": -37.1038,
        "magnitude": 1.63,
    },
]


# ============================================================
# CONSTELLATION CONNECTIONS
# ============================================================

CONSTELLATION_LINES: List[Dict] = [

    # --------------------------------------------------------
    # ORION
    # --------------------------------------------------------

    {
        "constellation": "Orion",
        "from": "Betelgeuse",
        "to": "Bellatrix",
    },
    {
        "constellation": "Orion",
        "from": "Betelgeuse",
        "to": "Alnilam",
    },
    {
        "constellation": "Orion",
        "from": "Bellatrix",
        "to": "Mintaka",
    },
    {
        "constellation": "Orion",
        "from": "Alnilam",
        "to": "Alnitak",
    },
    {
        "constellation": "Orion",
        "from": "Alnilam",
        "to": "Rigel",
    },
    {
        "constellation": "Orion",
        "from": "Alnitak",
        "to": "Saiph",
    },

    # --------------------------------------------------------
    # URSA MAJOR
    # --------------------------------------------------------

    {
        "constellation": "Ursa Major",
        "from": "Dubhe",
        "to": "Merak",
    },
    {
        "constellation": "Ursa Major",
        "from": "Merak",
        "to": "Phecda",
    },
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

    # --------------------------------------------------------
    # TAURUS
    # --------------------------------------------------------

    {
        "constellation": "Taurus",
        "from": "Aldebaran",
        "to": "Elnath",
    },

    # --------------------------------------------------------
    # GEMINI
    # --------------------------------------------------------

    {
        "constellation": "Gemini",
        "from": "Castor",
        "to": "Pollux",
    },

    # --------------------------------------------------------
    # CANIS MAJOR
    # --------------------------------------------------------

    {
        "constellation": "Canis Major",
        "from": "Sirius",
        "to": "Adhara",
    },

    # --------------------------------------------------------
    # CYGNUS
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # AQUILA
    # --------------------------------------------------------

    {
        "constellation": "Aquila",
        "from": "Altair",
        "to": "Tarazed",
    },

    # --------------------------------------------------------
    # CASSIOPEIA
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # URSA MINOR
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # ANDROMEDA
    # --------------------------------------------------------

    {
        "constellation": "Andromeda",
        "from": "Alpheratz",
        "to": "Mirach",
    },
    {
        "constellation": "Andromeda",
        "from": "Mirach",
        "to": "Almach",
    },

    # --------------------------------------------------------
    # SCORPIUS
    # --------------------------------------------------------

    {
        "constellation": "Scorpius",
        "from": "Antares",
        "to": "Shaula",
    },
]


# ============================================================
# LOCAL TIME -> UTC
# ============================================================

def local_time_to_utc(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
) -> datetime:
    """
    Convert local observation date/hour to UTC.

    Default:
        UTC+5:30 (India Standard Time)

    Supports hour=24 by automatically moving to
    the next day at 00:00.
    """

    local_datetime = datetime.strptime(
        f"{date} {int(hour):02d}:00",
        "%Y-%m-%d %H:%M",
    )

    # Handle hour 24 safely.
    if int(hour) == 24:
        local_datetime = local_datetime + timedelta(days=1)

    utc_datetime = (
        local_datetime
        - timedelta(hours=float(timezone_offset_hours))
    )

    return utc_datetime


# ============================================================
# CREATE SKYFIELD TIME
# ============================================================

def create_skyfield_time(
    date: str,
    hour: int,
    timezone_offset_hours: float = 5.5,
) :
    """
    Convert local observation time to Skyfield UTC time.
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
# STAR POSITION
# ============================================================

def calculate_star_position(
    star_data: Dict,
    date: str,
    latitude: float,
    longitude: float,
    hour: int,
    timezone_offset_hours: float = 5.5,
) -> Dict:
    """
    Calculate apparent Altitude and Azimuth for a star.

    Skyfield dynamically calculates the apparent position
    based on:
        - star RA/Dec
        - date
        - local time
        - observer latitude
        - observer longitude
    """

    t = create_skyfield_time(
        date=date,
        hour=hour,
        timezone_offset_hours=timezone_offset_hours,
    )

    observer = earth + Topos(
        latitude_degrees=float(latitude),
        longitude_degrees=float(longitude),
    )

    star = Star(
        ra_hours=float(star_data["ra_hours"]),
        dec_degrees=float(star_data["dec_degrees"]),
    )

    # Calculate astrometric position.
    astrometric = observer.at(t).observe(star)

    # Convert to apparent position.
    apparent = astrometric.apparent()

    altitude, azimuth, distance = apparent.altaz()

    altitude_degrees = float(altitude.degrees)
    azimuth_degrees = float(azimuth.degrees)

    # Object is geometrically above the horizon.
    visible = altitude_degrees > 0

    return {
        "name": star_data["name"],
        "constellation": star_data["constellation"],
        "magnitude": float(star_data["magnitude"]),
        "altitude": round(altitude_degrees, 2),
        "azimuth": round(azimuth_degrees, 2),
        "visible": visible,
        "time": f"{date}T{int(hour):02d}:00",
    }


# ============================================================
# GET VISIBLE SKY-MAP STARS
# ============================================================

def get_sky_map_stars(
    date: str,
    latitude: float,
    longitude: float,
    hour: int,
    timezone_offset_hours: float = 5.5,
    min_altitude: float = 5.0,
) -> List[Dict]:
    """
    Return stars above the selected minimum altitude.

    Default minimum altitude:
        5 degrees
    """

    stars: List[Dict] = []

    for star_data in SKY_MAP_STARS:

        result = calculate_star_position(
            star_data=star_data,
            date=date,
            latitude=latitude,
            longitude=longitude,
            hour=hour,
            timezone_offset_hours=timezone_offset_hours,
        )

        if result["altitude"] >= float(min_altitude):
            stars.append(result)

    return stars


# ============================================================
# GET CONSTELLATION LINES
# ============================================================

def get_constellation_lines(
    visible_stars: List[Dict],
) -> List[Dict]:
    """
    Return constellation connections only when both
    endpoint stars are visible.
    """

    visible_names = {
        star["name"]
        for star in visible_stars
    }

    lines: List[Dict] = []

    for connection in CONSTELLATION_LINES:

        if connection["from"] not in visible_names:
            continue

        if connection["to"] not in visible_names:
            continue

        lines.append(
            {
                "constellation": connection["constellation"],
                "from": connection["from"],
                "to": connection["to"],
            }
        )

    return lines


# ============================================================
# GET CONSTELLATION NAMES
# ============================================================

def get_constellation_names(
    visible_stars: List[Dict],
) -> List[str]:
    """
    Return constellation names represented by
    currently visible stars.
    """

    names = sorted(
        {
            star["constellation"]
            for star in visible_stars
            if star.get("constellation")
        }
    )

    return names


# ============================================================
# CREATE COMPLETE SKY-MAP DATA
# ============================================================

def get_sky_map_data(
    date: str,
    latitude: float,
    longitude: float,
    hour: int,
    timezone_offset_hours: float = 5.5,
    min_altitude: float = 5.0,
    timezone_offset: Optional[float] = None,
) -> Dict:
    """
    Create the complete Sky Map dataset.

    IMPORTANT:
    `timezone_offset` is accepted as a compatibility alias
    because an existing API call may still use that name.

    Preferred parameter:
        timezone_offset_hours

    Returns:
        {
            "date": ...,
            "time": ...,
            "latitude": ...,
            "longitude": ...,
            "stars": [...],
            "constellation_lines": [...],
            "constellations": [...]
        }
    """

    # --------------------------------------------------------
    # Compatibility with older API code
    # --------------------------------------------------------

    if timezone_offset is not None:
        timezone_offset_hours = float(timezone_offset)

    # --------------------------------------------------------
    # Calculate visible stars
    # --------------------------------------------------------

    stars = get_sky_map_stars(
        date=date,
        latitude=latitude,
        longitude=longitude,
        hour=hour,
        timezone_offset_hours=timezone_offset_hours,
        min_altitude=min_altitude,
    )

    # --------------------------------------------------------
    # Calculate constellation connections
    # --------------------------------------------------------

    constellation_lines = get_constellation_lines(
        visible_stars=stars
    )

    # --------------------------------------------------------
    # Calculate constellation names
    # --------------------------------------------------------

    constellations = get_constellation_names(
        visible_stars=stars
    )

    # --------------------------------------------------------
    # Return complete dataset
    # --------------------------------------------------------

    return {
        "date": date,
        "time": f"{date}T{int(hour):02d}:00",
        "latitude": float(latitude),
        "longitude": float(longitude),
        "timezone_offset_hours": float(timezone_offset_hours),
        "stars": stars,
        "constellation_lines": constellation_lines,
        "constellations": constellations,
    }


# ============================================================
# FIND STAR BY NAME
# ============================================================

def get_star_by_name(
    name: str,
) -> Optional[Dict]:
    """
    Find a star by name from the local Sky Map catalogue.
    """

    search_name = (
        str(name)
        .strip()
        .lower()
    )

    for star in SKY_MAP_STARS:

        if (
            star["name"]
            .strip()
            .lower()
            == search_name
        ):
            return star

    return None


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    latitude = 18.5204
    longitude = 73.8567

    date = "2026-08-25"
    hour = 21

    print()
    print("AstroVerse AI - Sky Map Test")
    print("============================")

    print(f"Location: Pune, Maharashtra")
    print(f"Latitude: {latitude}")
    print(f"Longitude: {longitude}")
    print(f"Observation: {date} {hour:02d}:00")
    print("Timezone: UTC+5:30")

    print()

    sky_data = get_sky_map_data(
        date=date,
        latitude=latitude,
        longitude=longitude,
        hour=hour,
        timezone_offset_hours=5.5,
    )

    # --------------------------------------------------------
    # VISIBLE STARS
    # --------------------------------------------------------

    print("---- VISIBLE STARS ----")

    for index, star in enumerate(
        sky_data["stars"],
        start=1,
    ):

        print(f"{index}. {star['name']}")

        print(
            f"   Constellation: "
            f"{star['constellation']}"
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

        print(
            f"   Visible: "
            f"{star['visible']}"
        )

        print("----------------------------------")

    # --------------------------------------------------------
    # CONSTELLATIONS
    # --------------------------------------------------------

    print()
    print("---- CONSTELLATIONS ----")

    for constellation in sky_data["constellations"]:
        print(f"- {constellation}")

    # --------------------------------------------------------
    # CONSTELLATION LINES
    # --------------------------------------------------------

    print()
    print("---- CONSTELLATION LINES ----")

    for line in sky_data["constellation_lines"]:

        print(
            f"{line['constellation']}: "
            f"{line['from']} -> "
            f"{line['to']}"
        )

    print()
    print("Sky Map data generated successfully.")