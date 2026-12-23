
import time
import requests

from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional


# ============================================================
# OPEN-METEO API
# ============================================================

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

REQUEST_TIMEOUT = 20

# Weather cache duration: 15 minutes
WEATHER_CACHE_TTL_SECONDS = 15 * 60

# In-memory weather cache
_weather_cache: Dict[
    Tuple,
    Tuple[float, Dict]
] = {}


# ============================================================
# WEATHER CACHE FUNCTIONS
# ============================================================

def _get_weather_cache_key(
    latitude: float,
    longitude: float,
    date: str,
    start_hour: int,
    end_hour: int
) -> Tuple:

    return (
        round(float(latitude), 4),
        round(float(longitude), 4),
        date,
        start_hour,
        end_hour,
    )


def _get_cached_weather(
    cache_key: Tuple
) -> Optional[Dict]:

    cached = _weather_cache.get(cache_key)

    if cached is None:
        return None

    created_at, data = cached

    if time.time() - created_at >= WEATHER_CACHE_TTL_SECONDS:
        _weather_cache.pop(cache_key, None)
        return None

    print("[Open-Meteo] Using cached weather data.")

    return data


def _set_cached_weather(
    cache_key: Tuple,
    data: Dict
) -> None:

    _weather_cache[cache_key] = (
        time.time(),
        data,
    )


def clear_weather_cache() -> None:
    """Clear the in-memory weather cache."""

    _weather_cache.clear()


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

    Uses in-memory caching and retry handling.

    The A-MARS response structure remains unchanged.
    """

    cache_key = _get_weather_cache_key(
        latitude,
        longitude,
        date,
        start_hour,
        end_hour
    )

    # Check cache first
    cached_data = _get_cached_weather(cache_key)

    if cached_data is not None:
        return cached_data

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

    last_error = None

    for attempt in range(3):

        try:

            response = requests.get(
                OPEN_METEO_URL,
                params=params,
                timeout=REQUEST_TIMEOUT
            )

            response.raise_for_status()

            data = response.json()

            # Cache only successful responses
            _set_cached_weather(
                cache_key,
                data
            )

            break

        except requests.RequestException as error:

            last_error = error

            status_code = (
                error.response.status_code
                if error.response is not None
                else None
            )

            print(
                f"[Open-Meteo] Request failed "
                f"(attempt {attempt + 1}/3): "
                f"{error}"
            )

            if attempt == 2:
                raise last_error

            # Respect Retry-After for HTTP 429
            if status_code == 429:

                retry_after = (
                    error.response.headers.get(
                        "Retry-After"
                    )
                )

                try:
                    wait_seconds = float(
                        retry_after
                    ) if retry_after else 30 * (attempt + 1)

                except (TypeError, ValueError):
                    wait_seconds = 30 * (attempt + 1)

            else:

                wait_seconds = 2 ** attempt

            wait_seconds = min(
                max(wait_seconds, 1),
                60
            )

            print(
                f"[Open-Meteo] Retrying in "
                f"{wait_seconds} second(s)..."
            )

            time.sleep(wait_seconds)

    # ========================================================
    # EXTRACT HOURLY DATA
    # ========================================================

    hourly = data["hourly"]

    selected_data = []

    for i, time_value in enumerate(hourly["time"]):

        hour = int(
            time_value.split("T")[1].split(":")[0]
        )

        if start_hour <= hour < end_hour:

            visibility_m = hourly["visibility"][i]

            selected_data.append({

                "time": time_value,

                "cloud_cover": (
                    hourly["cloud_cover"][i]
                ),

                "humidity": (
                    hourly["relative_humidity_2m"][i]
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
    Fetch weather data starting from the current local hour.

    If the observation window crosses midnight,
    data from the next day is also fetched.
    """

    now = datetime.now()

    current_date = now.strftime("%Y-%m-%d")

    current_hour = now.hour

    # ========================================================
    # CASE 1: ENOUGH HOURS REMAIN TODAY
    # ========================================================

    if current_hour + observation_hours <= 24:

        return get_weather_data(

            latitude=latitude,

            longitude=longitude,

            date=current_date,

            start_hour=current_hour,

            end_hour=current_hour + observation_hours
        )

    # ========================================================
    # CASE 2: OBSERVATION WINDOW CROSSES MIDNIGHT
    # ========================================================

    tomorrow = (
        now + timedelta(days=1)
    ).strftime("%Y-%m-%d")

    today_data = get_weather_data(

        latitude=latitude,

        longitude=longitude,

        date=current_date,

        start_hour=current_hour,

        end_hour=24
    )

    remaining_hours = (
        observation_hours
        - len(today_data["observation_hours"])
    )

    tomorrow_data = get_weather_data(

        latitude=latitude,

        longitude=longitude,

        date=tomorrow,

        start_hour=0,

        end_hour=remaining_hours
    )

    combined_hours = (
        today_data["observation_hours"]
        + tomorrow_data["observation_hours"]
    )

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

    print("A-MARS Live Weather Test")

    print("--------------------------------")

    data = get_current_weather_data(

        latitude=latitude,

        longitude=longitude,

        observation_hours=4
    )

    print("Date:", data["date"])

    print(
        "Observation Hours:",
        len(data["observation_hours"])
    )

    print("--------------------------------")

    for hour in data["observation_hours"]:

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
