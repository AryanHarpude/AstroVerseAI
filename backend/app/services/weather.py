import time
import requests

from datetime import datetime, timedelta


# ============================================================
# OPEN-METEO API
# ============================================================

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


# ============================================================
# FETCH WEATHER DATA FOR A SPECIFIC DATE
# ============================================================

def get_weather_data(
    latitude: float,
    longitude: float,
    date: str,
    start_hour: int = 20,
    end_hour: int = 24
):
    """
    Fetch hourly weather data for a specific date
    and observation window.

    Used by the A-MARS recommendation engine.

    Includes retry handling for temporary
    Open-Meteo API failures.
    """

    url = OPEN_METEO_URL

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": (
            "cloud_cover,"
            "relative_humidity_2m,"
            "visibility"
        ),
        "start_date": date,
        "end_date": date,
        "timezone": "auto"
    }

    # ========================================================
    # API REQUEST WITH RETRY
    # ========================================================

    data = None
    last_error = None

    for attempt in range(3):

        try:

            response = requests.get(
                url,
                params=params,
                timeout=20
            )

            response.raise_for_status()

            data = response.json()

            break

        except requests.RequestException as error:

            last_error = error

            print(
                f"[Open-Meteo] Request failed "
                f"(attempt {attempt + 1}/3): "
                f"{error}"
            )

            if attempt < 2:

                wait_seconds = 2 ** attempt

                print(
                    f"[Open-Meteo] Retrying in "
                    f"{wait_seconds} second(s)..."
                )

                time.sleep(
                    wait_seconds
                )

            else:

                raise last_error

    # ========================================================
    # EXTRACT HOURLY DATA
    # ========================================================

    hourly = data["hourly"]

    selected_data = []

    for i, time_value in enumerate(
        hourly["time"]
    ):

        # ----------------------------------------------------
        # Example:
        # 2026-09-07T20:00
        # ----------------------------------------------------

        hour = int(
            time_value
            .split("T")[1]
            .split(":")[0]
        )

        if (
            start_hour
            <= hour
            < end_hour
        ):

            visibility_m = (
                hourly["visibility"][i]
            )

            selected_data.append({

                "time": time_value,

                "cloud_cover": (
                    hourly[
                        "cloud_cover"
                    ][i]
                ),

                "humidity": (
                    hourly[
                        "relative_humidity_2m"
                    ][i]
                ),

                "visibility_km": round(
                    visibility_m / 1000,
                    2
                )
            })

    # ========================================================
    # RETURN WEATHER DATA
    # ========================================================

    return {

        "date": date,

        "latitude": latitude,

        "longitude": longitude,

        "observation_hours": selected_data
    }


# ============================================================
# FETCH CURRENT WEATHER
# ============================================================

def get_current_weather_data(
    latitude: float,
    longitude: float,
    observation_hours: int = 4
):
    """
    Fetch fresh weather data starting from
    the current local hour.

    Used by the live A-MARS application.

    If the observation window crosses midnight,
    data from the next day is also fetched.
    """

    now = datetime.now()

    current_date = now.strftime(
        "%Y-%m-%d"
    )

    current_hour = now.hour

    # ========================================================
    # CASE 1: ENOUGH HOURS REMAIN TODAY
    # ========================================================

    if (
        current_hour
        + observation_hours
        <= 24
    ):

        return get_weather_data(

            latitude=latitude,

            longitude=longitude,

            date=current_date,

            start_hour=current_hour,

            end_hour=(
                current_hour
                + observation_hours
            )
        )

    # ========================================================
    # CASE 2: OBSERVATION WINDOW CROSSES MIDNIGHT
    # ========================================================

    tomorrow = (
        now
        + timedelta(days=1)
    ).strftime(
        "%Y-%m-%d"
    )

    today_data = get_weather_data(

        latitude=latitude,

        longitude=longitude,

        date=current_date,

        start_hour=current_hour,

        end_hour=24
    )

    remaining_hours = (
        observation_hours
        - len(
            today_data[
                "observation_hours"
            ]
        )
    )

    tomorrow_data = get_weather_data(

        latitude=latitude,

        longitude=longitude,

        date=tomorrow,

        start_hour=0,

        end_hour=remaining_hours
    )

    combined_hours = (

        today_data[
            "observation_hours"
        ]

        +

        tomorrow_data[
            "observation_hours"
        ]
    )

    # ========================================================
    # RETURN COMBINED DATA
    # ========================================================

    return {

        "date": current_date,

        "latitude": latitude,

        "longitude": longitude,

        "observation_hours": combined_hours
    }


# ============================================================
# TEST LIVE WEATHER
# ============================================================

if __name__ == "__main__":

    latitude = 18.5204

    longitude = 73.8567

    print(
        "A-MARS Live Weather Test"
    )

    print(
        "--------------------------------"
    )

    data = get_current_weather_data(

        latitude=latitude,

        longitude=longitude,

        observation_hours=4
    )

    print(
        "Date:",
        data["date"]
    )

    print(
        "Observation Hours:",
        len(
            data[
                "observation_hours"
            ]
        )
    )

    print(
        "--------------------------------"
    )

    for hour in data[
        "observation_hours"
    ]:

        print(

            hour["time"],

            "→ Cloud:",

            hour["cloud_cover"],

            "%",

            "| Humidity:",

            hour["humidity"],

            "%",

            "| Visibility:",

            hour["visibility_km"],

            "km"
        )