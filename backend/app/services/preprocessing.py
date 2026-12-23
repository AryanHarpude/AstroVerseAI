# ============================================================
# A-MARS PREPROCESSING AND NORMALIZATION MODULE
# ============================================================


def normalize_higher_better(
    value: float,
    minimum: float,
    maximum: float
):
    """
    Normalize a value where a higher value is better.

    Formula:
        X' = (X - Xmin) / (Xmax - Xmin)

    Returns:
        Value between 0.0 and 1.0
    """

    if maximum == minimum:
        return 0.0

    score = (
        value - minimum
    ) / (
        maximum - minimum
    )

    return max(
        0.0,
        min(1.0, score)
    )


def normalize_lower_better(
    value: float,
    minimum: float,
    maximum: float
):
    """
    Normalize a value where a lower value is better.

    Formula:
        X' = (Xmax - X) / (Xmax - Xmin)

    Returns:
        Value between 0.0 and 1.0
    """

    if maximum == minimum:
        return 0.0

    score = (
        maximum - value
    ) / (
        maximum - minimum
    )

    return max(
        0.0,
        min(1.0, score)
    )


# ============================================================
# WEATHER / ATMOSPHERIC SCORING
# ============================================================


def calculate_cloud_score(
    cloud_cover: float
):
    """
    Calculate cloud-cover suitability.

    Lower cloud cover = better observation condition.

    Range:
        0%   → 1.0
        100% → 0.0
    """

    return normalize_lower_better(
        value=cloud_cover,
        minimum=0,
        maximum=100
    )


def calculate_visibility_score(
    visibility_km: float
):
    """
    Calculate atmospheric visibility score.

    Higher atmospheric visibility = better
    observation condition.

    Current prototype normalization range:
        0 km  → 0.0
        20 km → 1.0

    Values above 20 km are capped at 1.0.
    """

    return normalize_higher_better(
        value=visibility_km,
        minimum=0,
        maximum=20
    )


def calculate_humidity_score(
    humidity: float
):
    """
    Calculate humidity suitability.

    Lower humidity is considered preferable
    for the current A-MARS prototype.

    Range:
        0%   → 1.0
        100% → 0.0
    """

    return normalize_lower_better(
        value=humidity,
        minimum=0,
        maximum=100
    )


# ============================================================
# CELESTIAL OBJECT ALTITUDE SCORING
# ============================================================

def calculate_altitude_score(
    altitude_degrees: float,
    minimum_altitude: float = 10.0,
    maximum_altitude: float = 90.0
):
    """
    Calculate celestial-object altitude suitability.

    This is DIFFERENT from atmospheric visibility.

    Higher object altitude generally means:
    - Less atmosphere to look through
    - Lower atmospheric extinction
    - Better observing conditions

    Parameters:
        altitude_degrees:
            Altitude of the celestial object above
            the horizon.

        minimum_altitude:
            Minimum acceptable altitude.

        maximum_altitude:
            Maximum altitude, normally 90 degrees.

    Returns:
        Score between 0.0 and 1.0.
    """

    if altitude_degrees < minimum_altitude:
        return 0.0

    return normalize_higher_better(
        value=altitude_degrees,
        minimum=minimum_altitude,
        maximum=maximum_altitude
    )


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    weather_data = [
        {
            "time": "2026-08-10T20:00",
            "cloud_cover": 72,
            "humidity": 89,
            "visibility_km": 15.14
        },
        {
            "time": "2026-08-10T21:00",
            "cloud_cover": 98,
            "humidity": 89,
            "visibility_km": 18.12
        },
        {
            "time": "2026-08-10T22:00",
            "cloud_cover": 72,
            "humidity": 90,
            "visibility_km": 17.40
        },
        {
            "time": "2026-08-10T23:00",
            "cloud_cover": 100,
            "humidity": 91,
            "visibility_km": 13.86
        }
    ]

    print("A-MARS Preprocessing Test")
    print("--------------------------------")

    for hour in weather_data:

        cloud_score = calculate_cloud_score(
            hour["cloud_cover"]
        )

        visibility_score = calculate_visibility_score(
            hour["visibility_km"]
        )

        humidity_score = calculate_humidity_score(
            hour["humidity"]
        )

        print(
            "\nTime:",
            hour["time"]
        )

        print(
            "Cloud Score:",
            round(cloud_score, 3)
        )

        print(
            "Visibility Score:",
            round(visibility_score, 3)
        )

        print(
            "Humidity Score:",
            round(humidity_score, 3)
        )

    # --------------------------------------------------------
    # Test celestial altitude
    # --------------------------------------------------------

    print("\n--------------------------------")
    print("Altitude Score Test")

    for altitude in [10, 20, 30, 45, 60, 90]:

        score = calculate_altitude_score(
            altitude
        )

        print(
            f"Altitude {altitude}° "
            f"→ Score: {round(score, 3)}"
        )