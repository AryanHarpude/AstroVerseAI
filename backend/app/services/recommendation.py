"""
AstroVerse AI - A-MARS Recommendation Engine

A-MARS
------
Adaptive Multi-Factor Astronomy Recommendation System

Pipeline
--------
1. Retrieve real-time astronomical candidates.
2. Determine observable objects using Skyfield.
3. Retrieve environmental conditions.
4. Calculate independent scoring factors.
5. Apply adaptive weights.
6. Support controlled ablation experiments.
7. Score every visible object-hour observation.
8. Select the best observation for each object.
9. Rank the final recommendations.
10. Generate explanations.

Scoring factors
---------------
1. Weather
2. Moon
3. Light Pollution
4. Telescope
5. Preference
6. Astronomical Visibility
7. Brightness

Important methodological rule
-----------------------------
Cloud cover, humidity and atmospheric visibility are combined
inside ONE Weather factor. They are NOT independently weighted
again in the final AstroScore.

Candidate-generation rule
--------------------------
Candidate generation and astronomical visibility are independent
of user preference.

User preference is applied ONLY as an A-MARS scoring factor.

This guarantees that controlled ablation experiments such as:

    Full A-MARS

    vs.

    A-MARS without Preference

use the SAME candidate and astronomical visibility set.
"""

from typing import Any, Dict, List, Optional, Union

from app.services.preprocessing import (
    calculate_cloud_score,
    calculate_humidity_score,
    calculate_visibility_score,
)

from app.services.weather import get_weather_data
from app.services.moon import get_moon_data

from app.services.light_pollution import (
    calculate_light_pollution_score,
)

from app.services.telescope import (
    calculate_telescope_score,
)

from app.services.preferences import (
    calculate_preference_score,
)

from app.services.realtime_objects import (
    get_realtime_visible_objects,
)


# ============================================================
# CONSTANTS
# ============================================================

SUPPORTED_ABLATION_FACTORS = {
    "weather",
    "moon",
    "light_pollution",
    "telescope",
    "preference",
    "visibility",
    "brightness",
}


# Base weights
# Total = 1.0

BASE_WEIGHTS = {
    "weather": 0.20,
    "moon": 0.15,
    "light_pollution": 0.15,
    "telescope": 0.15,
    "preference": 0.10,
    "visibility": 0.15,
    "brightness": 0.10,
}


# Human-readable factor names

FACTOR_DISPLAY_NAMES = {
    "weather": "Weather",
    "moon": "Moon Conditions",
    "light_pollution": "Light Pollution",
    "telescope": "Telescope Suitability",
    "preference": "User Preference",
    "visibility": "Astronomical Visibility",
    "brightness": "Brightness",
}


# ============================================================
# BASIC HELPERS
# ============================================================

def clamp(
    value: float,
    minimum: float = 0.0,
    maximum: float = 1.0,
) -> float:
    """
    Restrict a value to a specified range.
    """

    return max(
        minimum,
        min(maximum, value),
    )


def normalize_magnitude(
    magnitude: Optional[float],
    minimum: float = -2.0,
    maximum: float = 15.0,
) -> float:
    """
    Convert astronomical magnitude into a normalized
    brightness suitability score.

    Lower astronomical magnitude = brighter object.

    Returns
    -------
    float
        Score from 0.0 to 1.0.
    """

    if magnitude is None:
        return 0.0

    try:
        magnitude = float(magnitude)
    except (TypeError, ValueError):
        return 0.0

    if maximum == minimum:
        return 0.0

    score = (
        maximum - magnitude
    ) / (
        maximum - minimum
    )

    return clamp(score)


def normalize_bortle_pollution_level(
    bortle_class: int,
) -> float:
    """
    Convert Bortle class into an observing-quality score.

    Bortle:
        1 = darkest
        9 = brightest

    Returns
    -------
    float
        Score from 0.0 to 1.0.
    """

    try:
        bortle_class = int(bortle_class)
    except (TypeError, ValueError):
        return 0.0

    return clamp(
        (9.0 - float(bortle_class)) / 8.0
    )


def normalize_moon_illumination(
    illumination: Optional[float],
) -> float:
    """
    Convert moon illumination percentage into a score.

    Less illumination is generally better for deep-sky
    observation.

    Returns
    -------
    float
        Score from 0.0 to 1.0.
    """

    if illumination is None:
        return 0.0

    try:
        illumination = float(illumination)
    except (TypeError, ValueError):
        return 0.0

    illumination = clamp(
        illumination,
        0.0,
        100.0,
    )

    return (
        100.0 - illumination
    ) / 100.0


# ============================================================
# WEATHER
# ============================================================

def calculate_weather_score(
    cloud_cover: Optional[float],
    humidity: Optional[float],
    visibility_km: Optional[float],
) -> float:
    """
    Calculate ONE combined environmental/weather score.

    Components:
        Cloud cover             = 60%
        Humidity                = 25%
        Atmospheric visibility  = 15%

    Returns
    -------
    float
        Weather score from 0.0 to 1.0.
    """

    if cloud_cover is None:
        cloud_score = 0.0
    else:
        cloud_score = calculate_cloud_score(
            float(cloud_cover)
        )

    if humidity is None:
        humidity_score = 0.0
    else:
        humidity_score = calculate_humidity_score(
            float(humidity)
        )

    if visibility_km is None:
        atmospheric_visibility_score = 0.0
    else:
        atmospheric_visibility_score = (
            calculate_visibility_score(
                float(visibility_km)
            )
        )

    score = (
        cloud_score * 0.60
        + humidity_score * 0.25
        + atmospheric_visibility_score * 0.15
    )

    return round(
        clamp(score),
        4,
    )


# ============================================================
# WEATHER TIME MATCHING
# ============================================================

def get_hour_key(
    time_value: str,
) -> str:
    """
    Normalize different time formats to:

        YYYY-MM-DD HH

    Examples:
        2026-09-07T20:00
        2026-09-07T20:00:00
        2026-09-07 20:00
        2026-09-07 20:00:00
        2026-09-07T20:00+05:30
        2026-09-07T20:00Z
    """

    if not time_value:
        return ""

    value = str(time_value).strip()

    value = value.replace(
        "T",
        " ",
    )

    # Remove UTC timezone information
    if "+" in value:
        value = value.split(
            "+",
            1,
        )[0]

    if value.endswith("Z"):
        value = value[:-1]

    parts = value.split()

    if len(parts) < 2:
        return value[:13]

    date_part = parts[0]
    time_part = parts[1]

    hour = time_part.split(":")[0]

    return f"{date_part} {hour}"


def get_weather_for_observation_time(
    weather_data: Dict[str, Any],
    observation_time: str,
) -> Dict[str, Any]:
    """
    Find weather data corresponding to a specific
    astronomical observation time.
    """

    observation_key = get_hour_key(
        observation_time
    )

    hours = weather_data.get(
        "observation_hours",
        [],
    )

    for hour_data in hours:

        weather_time = hour_data.get(
            "time"
        )

        if weather_time is None:
            continue

        weather_key = get_hour_key(
            weather_time
        )

        if weather_key == observation_key:

            return {
                "cloud_cover": hour_data.get(
                    "cloud_cover"
                ),
                "humidity": hour_data.get(
                    "humidity"
                ),
                "visibility_km": hour_data.get(
                    "visibility_km"
                ),
                "weather_match": True,
                "weather_data_available": True,
            }

    return {
        "cloud_cover": None,
        "humidity": None,
        "visibility_km": None,
        "weather_match": False,
        "weather_data_available": False,
    }


# ============================================================
# ASTRONOMICAL VISIBILITY
# ============================================================

def calculate_altitude_score(
    altitude: Optional[float],
) -> float:
    """
    Convert altitude into an astronomical visibility score.

    10 degrees = minimum useful altitude.
    90 degrees = ideal altitude.

    Returns
    -------
    float
        Score from 0.0 to 1.0.
    """

    if altitude is None:
        return 0.0

    try:
        altitude = float(altitude)
    except (TypeError, ValueError):
        return 0.0

    if altitude <= 10.0:
        return 0.0

    score = (
        altitude - 10.0
    ) / 80.0

    return clamp(score)


def calculate_object_visibility_component(
    altitude: Optional[float],
) -> float:
    """
    Alias for astronomical visibility score.
    """

    return calculate_altitude_score(
        altitude
    )


# ============================================================
# BRIGHTNESS
# ============================================================

def calculate_brightness_component(
    magnitude: Optional[float],
) -> float:
    """
    Calculate normalized object brightness.

    Lower astronomical magnitude means brighter object.
    """

    if magnitude is None:
        return 0.0

    return normalize_magnitude(
        magnitude
    )


# ============================================================
# ADAPTIVE WEIGHTS
# ============================================================

def get_adaptive_weights(
    experience_level: str = "Beginner",
    telescope_aperture: float = 200.0,
    bortle_level: int = 5,
    preferred_object_type: str = "Any",
) -> Dict[str, float]:
    """
    Generate adaptive A-MARS weights.

    Starting point:
        BASE_WEIGHTS

    Adaptation:
        - Experience
        - Telescope aperture
        - Bortle class
        - User preference

    Final weights are normalized to sum to 1.0.
    """

    weights = dict(
        BASE_WEIGHTS
    )

    experience = str(
        experience_level
    ).lower()

    preferred = str(
        preferred_object_type
    ).lower()

    # --------------------------------------------------------
    # Experience adaptation
    # --------------------------------------------------------

    if experience == "beginner":

        weights["visibility"] += 0.03
        weights["brightness"] += 0.03
        weights["preference"] += 0.02

    elif experience == "intermediate":

        weights["telescope"] += 0.02
        weights["visibility"] += 0.01

    elif experience == "advanced":

        weights["light_pollution"] += 0.04
        weights["moon"] += 0.03
        weights["telescope"] += 0.02

    # --------------------------------------------------------
    # Telescope adaptation
    # --------------------------------------------------------

    try:
        aperture = float(
            telescope_aperture
        )
    except (TypeError, ValueError):

        aperture = 200.0

    if aperture < 100:

        weights["brightness"] += 0.03
        weights["telescope"] += 0.03

    elif aperture >= 250:

        weights["telescope"] += 0.04
        weights["light_pollution"] += 0.02

    # --------------------------------------------------------
    # Bortle adaptation
    # --------------------------------------------------------

    try:
        bortle = int(
            bortle_level
        )
    except (TypeError, ValueError):

        bortle = 5

    if bortle >= 7:

        weights["light_pollution"] += 0.04
        weights["brightness"] += 0.02

    elif bortle <= 3:

        weights["moon"] += 0.03
        weights["visibility"] += 0.02

    # --------------------------------------------------------
    # Preference adaptation
    # --------------------------------------------------------

    if preferred != "any":

        weights["preference"] += 0.05

    # --------------------------------------------------------
    # Normalize
    # --------------------------------------------------------

    total = sum(
        weights.values()
    )

    if total <= 0:

        return dict(
            BASE_WEIGHTS
        )

    weights = {
        key: value / total
        for key, value in weights.items()
    }

    return {
        key: round(
            value,
            4,
        )
        for key, value in weights.items()
    }


# ============================================================
# ABLATION
# ============================================================

def apply_ablation(
    weights: Dict[str, float],
    disabled_factor: Optional[str] = None,
) -> Dict[str, float]:
    """
    Disable one factor and renormalize the remaining weights.

    Example:
        Without telescope

    means:
        telescope = 0

    and all remaining active weights are proportionally
    renormalized.
    """

    updated_weights = dict(
        weights
    )

    if disabled_factor is None:

        return updated_weights

    factor = str(
        disabled_factor
    ).lower()

    if factor not in SUPPORTED_ABLATION_FACTORS:

        raise ValueError(
            f"Unsupported ablation factor: "
            f"{disabled_factor}. "
            f"Supported factors: "
            f"{sorted(SUPPORTED_ABLATION_FACTORS)}"
        )

    updated_weights[factor] = 0.0

    total = sum(
        updated_weights.values()
    )

    if total <= 0:

        raise ValueError(
            "Cannot renormalize weights. "
            "All factors were disabled."
        )

    updated_weights = {
        key: (
            value / total
            if value > 0
            else 0.0
        )
        for key, value in updated_weights.items()
    }

    return {
        key: round(
            value,
            4,
        )
        for key, value in updated_weights.items()
    }


# ============================================================
# ASTROSCORE
# ============================================================

def calculate_adaptive_astro_score(
    weather_score: float,
    moon_score: float,
    light_pollution_score: float,
    telescope_score: float,
    preference_score: float,
    visibility_score: float,
    brightness_score: float,
    weights: Dict[str, float],
) -> float:
    """
    Calculate final Adaptive AstroScore.

    All factor values:
        0.0 to 1.0

    Final score:
        weighted factor sum × 100
    """

    factor_scores = {

        "weather": clamp(
            weather_score
        ),

        "moon": clamp(
            moon_score
        ),

        "light_pollution": clamp(
            light_pollution_score
        ),

        "telescope": clamp(
            telescope_score
        ),

        "preference": clamp(
            preference_score
        ),

        "visibility": clamp(
            visibility_score
        ),

        "brightness": clamp(
            brightness_score
        ),
    }

    weighted_score = 0.0

    for factor, score in factor_scores.items():

        weighted_score += (
            weights.get(
                factor,
                0.0,
            )
            * score
        )

    return round(
        clamp(
            weighted_score
        ) * 100.0,
        2,
    )


# ============================================================
# SCORE BREAKDOWN
# ============================================================

def calculate_score_breakdown(
    weather_score: float,
    moon_score: float,
    light_pollution_score: float,
    telescope_score: float,
    preference_score: float,
    visibility_score: float,
    brightness_score: float,
    weights: Dict[str, float],
) -> Dict[str, float]:
    """
    Return contribution of every factor to final AstroScore.

    Contributions are expressed in AstroScore points.
    """

    scores = {

        "weather": clamp(
            weather_score
        ),

        "moon": clamp(
            moon_score
        ),

        "light_pollution": clamp(
            light_pollution_score
        ),

        "telescope": clamp(
            telescope_score
        ),

        "preference": clamp(
            preference_score
        ),

        "visibility": clamp(
            visibility_score
        ),

        "brightness": clamp(
            brightness_score
        ),
    }

    breakdown = {}

    for factor, score in scores.items():

        contribution = (
            weights.get(
                factor,
                0.0,
            )
            * score
            * 100.0
        )

        breakdown[factor] = round(
            contribution,
            2,
        )

    return breakdown


# ============================================================
# TOP CONTRIBUTING FACTORS
# ============================================================

def build_top_contributing_factors(
    factor_scores: Dict[str, float],
    weights: Dict[str, float],
    breakdown: Dict[str, float],
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """
    Identify the factors that contributed the most
    weighted points to the final AstroScore.
    """

    ranked_factors = sorted(
        breakdown.items(),
        key=lambda item: float(item[1]),
        reverse=True,
    )

    top_factors = []

    for factor, contribution in ranked_factors[:top_k]:

        try:

            contribution_value = float(
                contribution
            )

        except (TypeError, ValueError):

            continue

        top_factors.append({

            "factor": factor,

            "label": FACTOR_DISPLAY_NAMES.get(
                factor,
                factor,
            ),

            "score": round(
                float(
                    factor_scores.get(
                        factor,
                        0.0,
                    )
                ),
                2,
            ),

            "weight": round(
                float(
                    weights.get(
                        factor,
                        0.0,
                    )
                ),
                4,
            ),

            "contribution": round(
                contribution_value,
                2,
            ),
        })

    return top_factors


# ============================================================
# CATEGORY
# ============================================================

def get_score_category(
    score: float,
) -> str:
    """
    Convert AstroScore into a human-readable category.
    """

    if score >= 80:
        return "Excellent"

    if score >= 65:
        return "Very Good"

    if score >= 50:
        return "Good"

    if score >= 35:
        return "Fair"

    return "Poor"


# ============================================================
# EXPLANATION
# ============================================================

def generate_explanation(
    object_data: Dict[str, Any],
) -> str:
    """
    Generate a human-readable explanation for an
    A-MARS recommendation.
    """

    score = float(
        object_data.get(
            "astro_score",
            0.0,
        )
    )

    category = object_data.get(
        "category",
        "Unknown",
    )

    object_name = object_data.get(
        "name",
        "This object",
    )

    altitude = object_data.get(
        "altitude"
    )

    magnitude = object_data.get(
        "magnitude"
    )

    breakdown = object_data.get(
        "score_breakdown",
        {},
    )

    reasons = []

    # --------------------------------------------------------
    # Weather
    # --------------------------------------------------------

    weather_score = float(
        object_data.get(
            "weather_score",
            0.0,
        )
    )

    if weather_score >= 75:

        reasons.append(
            "favourable weather conditions"
        )

    elif weather_score >= 50:

        reasons.append(
            "moderate weather conditions"
        )

    else:

        reasons.append(
            "less favourable weather conditions"
        )

    # --------------------------------------------------------
    # Moon
    # --------------------------------------------------------

    moon_score = float(
        object_data.get(
            "moon_score",
            0.0,
        )
    )

    if moon_score >= 75:

        reasons.append(
            "low moon interference"
        )

    elif moon_score < 40:

        reasons.append(
            "higher moon interference"
        )

    # --------------------------------------------------------
    # Light pollution
    # --------------------------------------------------------

    light_score = float(
        object_data.get(
            "light_pollution_score",
            0.0,
        )
    )

    if light_score >= 75:

        reasons.append(
            "dark-sky conditions"
        )

    elif light_score < 40:

        reasons.append(
            "significant light-pollution effects"
        )

    # --------------------------------------------------------
    # Telescope
    # --------------------------------------------------------

    telescope_score = float(
        object_data.get(
            "telescope_score",
            0.0,
        )
    )

    if telescope_score >= 75:

        reasons.append(
            "good telescope suitability"
        )

    elif telescope_score < 40:

        reasons.append(
            "limited telescope suitability"
        )

    # --------------------------------------------------------
    # Preference
    # --------------------------------------------------------

    preference_score = float(
        object_data.get(
            "preference_score",
            0.0,
        )
    )

    if preference_score >= 75:

        reasons.append(
            "strong preference and experience suitability"
        )

    # --------------------------------------------------------
    # Astronomical visibility
    # --------------------------------------------------------

    visibility_score = float(
        object_data.get(
            "visibility_score",
            0.0,
        )
    )

    if visibility_score >= 75:

        reasons.append(
            "excellent altitude"
        )

    elif visibility_score >= 50:

        reasons.append(
            "good altitude"
        )

    else:

        reasons.append(
            "lower altitude"
        )

    # --------------------------------------------------------
    # Brightness
    # --------------------------------------------------------

    brightness_score = float(
        object_data.get(
            "brightness_score",
            0.0,
        )
    )

    if brightness_score >= 75:

        reasons.append(
            "high apparent brightness"
        )

    elif brightness_score >= 50:

        reasons.append(
            "reasonable apparent brightness"
        )

    # --------------------------------------------------------
    # Object details
    # --------------------------------------------------------

    object_details = []

    if altitude is not None:

        try:

            object_details.append(
                f"altitude {float(altitude):.2f}°"
            )

        except (TypeError, ValueError):

            pass

    if magnitude is not None:

        try:

            object_details.append(
                f"magnitude {float(magnitude):.2f}"
            )

        except (TypeError, ValueError):

            pass

    details_text = ""

    if object_details:

        details_text = (
            " It has "
            + " and ".join(object_details)
            + "."
        )

    # --------------------------------------------------------
    # Top contributing factors
    # --------------------------------------------------------

    top_factors = []

    if breakdown:

        sorted_factors = sorted(
            breakdown.items(),
            key=lambda item: float(item[1]),
            reverse=True,
        )

        for factor, contribution in sorted_factors[:3]:

            try:

                contribution = float(
                    contribution
                )

            except (TypeError, ValueError):

                continue

            if contribution > 0:

                factor_label = FACTOR_DISPLAY_NAMES.get(
                    factor,
                    factor,
                )

                top_factors.append(
                    f"{factor_label} "
                    f"({contribution:.2f} points)"
                )

    contribution_sentence = ""

    if top_factors:

        contribution_sentence = (
            " The strongest score contributions came from "
            + ", ".join(top_factors)
            + "."
        )

    # --------------------------------------------------------
    # Reasons
    # --------------------------------------------------------

    if reasons:

        reason_text = (
            " The recommendation considers "
            + ", ".join(reasons)
            + "."
        )

    else:

        reason_text = (
            " The recommendation is based on balanced "
            "observing conditions."
        )

    # --------------------------------------------------------
    # Final explanation
    # --------------------------------------------------------

    return (
        f"{object_name} is a "
        f"{str(category).lower()} recommendation "
        f"with an AstroScore of {score:.2f}."
        f"{details_text}"
        f"{reason_text}"
        f"{contribution_sentence}"
    )


# ============================================================
# BEST OBSERVATION
# ============================================================

def get_best_observation_per_object(
    visible_objects: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Select the highest AstroScore observation for each
    unique astronomical object.

    The same object may be visible during several hours.

    A-MARS chooses the best observation based on AstroScore,
    not merely altitude.
    """

    best_observations = {}

    for obj in visible_objects:

        name = str(
            obj.get(
                "name",
                "",
            )
        ).strip().lower()

        if not name:
            continue

        score = obj.get(
            "astro_score"
        )

        if score is None:
            continue

        try:

            score = float(
                score
            )

        except (TypeError, ValueError):

            continue

        if (
            name not in best_observations
            or score
            > best_observations[name].get(
                "astro_score",
                -1,
            )
        ):

            best_observations[name] = obj

    return list(
        best_observations.values()
    )


# ============================================================
# MAIN RECOMMENDATION ENGINE
# ============================================================

def generate_recommendations(
    latitude: float,
    longitude: float,
    date: str,
    start_hour: int = 20,
    end_hour: int = 24,
    top_n: int = 10,
    preferred_object_type: str = "Any",
    experience_level: str = "Beginner",
    telescope_aperture: Optional[float] = None,
    bortle_level: Optional[int] = None,

    # Compatibility aliases
    telescope_aperture_mm: Optional[float] = None,
    bortle_class: Optional[int] = None,

    # Real-time candidate configuration
    minimum_altitude: float = 10.0,
    timezone_offset_hours: float = 5.5,
    include_stars: bool = True,
    include_deep_sky: bool = True,
    ngc_limit: int = 20000,
    star_limit: int = 5000,
    max_star_magnitude: float = 6.5,

    # Ablation
    disabled_factor: Optional[str] = None,

    # Metadata
    return_metadata: bool = False,
) -> Union[
    List[Dict[str, Any]],
    Dict[str, Any],
]:
    """
    Generate personalized real-time stargazing recommendations.

    Pipeline
    --------
    Weather
        ↓
    Moon
        ↓
    Light Pollution
        ↓
    Dynamic Astronomical Candidates
        ↓
    Skyfield Visibility
        ↓
    Adaptive Weights
        ↓
    Optional Ablation
        ↓
    Score Every Visible Object-Hour
        ↓
    Best Observation Per Object
        ↓
    Global Ranking
        ↓
    Top-N Recommendations
        ↓
    Explainable Results
    """

    # ========================================================
    # ALIASES
    # ========================================================

    if telescope_aperture is None:

        telescope_aperture = (
            telescope_aperture_mm
        )

    if bortle_level is None:

        bortle_level = (
            bortle_class
        )

    if telescope_aperture is None:

        telescope_aperture = 200.0

    if bortle_level is None:

        bortle_level = 5

    # ========================================================
    # VALIDATION
    # ========================================================

    latitude = float(
        latitude
    )

    longitude = float(
        longitude
    )

    if not (
        -90.0 <= latitude <= 90.0
    ):

        raise ValueError(
            "Latitude must be between -90 and 90."
        )

    if not (
        -180.0 <= longitude <= 180.0
    ):

        raise ValueError(
            "Longitude must be between -180 and 180."
        )

    if start_hour < 0 or start_hour > 24:

        raise ValueError(
            "start_hour must be between 0 and 24."
        )

    if end_hour < 0 or end_hour > 24:

        raise ValueError(
            "end_hour must be between 0 and 24."
        )

    if end_hour <= start_hour:

        raise ValueError(
            "end_hour must be greater than start_hour."
        )

    if top_n <= 0:

        raise ValueError(
            "top_n must be greater than zero."
        )

    bortle_level = int(
        bortle_level
    )

    if not (
        1 <= bortle_level <= 9
    ):

        raise ValueError(
            "Bortle class must be between 1 and 9."
        )

    telescope_aperture = float(
        telescope_aperture
    )

    if telescope_aperture <= 0:

        raise ValueError(
            "Telescope aperture must be greater than zero."
        )

    # ========================================================
    # WEATHER
    # ========================================================

    weather_data = get_weather_data(
        latitude=latitude,
        longitude=longitude,
        date=date,
        start_hour=start_hour,
        end_hour=end_hour,
    )

    # ========================================================
    # MOON
    # ========================================================

    moon_by_hour = {}

    for hour in range(
        start_hour,
        end_hour,
    ):

        moon_by_hour[hour] = get_moon_data(
            date=date,
            hour=hour,
            minute=0,
            timezone_offset_hours=timezone_offset_hours,
        )

    moon_data = moon_by_hour.get(
        start_hour
    )

    if moon_data is None:

        moon_data = get_moon_data(
            date=date,
            hour=0,
            minute=0,
            timezone_offset_hours=timezone_offset_hours,
        )

    # ========================================================
    # LIGHT POLLUTION
    # ========================================================

    light_pollution_score = (
        calculate_light_pollution_score(
            bortle_level
        )
    )

    light_pollution_score = clamp(
        float(
            light_pollution_score
        )
    )

    # ========================================================
    # REAL-TIME CANDIDATE ENGINE
    # ========================================================

    """
    IMPORTANT:

    Candidate generation MUST be independent of
    user preference.

    Therefore:

        preferred_object_type="Any"

    is intentionally used here.

    The actual user preference is applied later through:

        calculate_preference_score()

    This guarantees:

        Full A-MARS

        vs.

        Without Preference

    uses the SAME candidate and visibility set.
    """

    realtime_data = get_realtime_visible_objects(

        date=date,

        latitude=latitude,

        longitude=longitude,

        start_hour=start_hour,

        end_hour=end_hour,

        preferred_object_type="Any",

        minimum_altitude=minimum_altitude,

        timezone_offset_hours=timezone_offset_hours,

        include_stars=include_stars,

        include_deep_sky=include_deep_sky,

        ngc_limit=ngc_limit,

        star_limit=star_limit,

        max_star_magnitude=max_star_magnitude,
    )

    visible_observations = realtime_data.get(
        "objects",
        [],
    )

    # ========================================================
    # ADAPTIVE WEIGHTS
    # ========================================================

    base_weights = get_adaptive_weights(

        experience_level=experience_level,

        telescope_aperture=telescope_aperture,

        bortle_level=bortle_level,

        preferred_object_type=preferred_object_type,
    )

    active_weights = apply_ablation(
        base_weights,
        disabled_factor,
    )

    # ========================================================
    # SCORE EVERY OBJECT-HOUR
    # ========================================================

    scored_observations = []

    scoring_error_count = 0

    weather_match_count = 0

    weather_fallback_count = 0

    for observation in visible_observations:

        try:

            # ------------------------------------------------
            # Weather matching
            # ------------------------------------------------

            observation_time = observation.get(
                "time",
                "",
            )

            observation_hour = None

            try:

                observation_key = get_hour_key(
                    observation_time
                )

                if observation_key:

                    observation_hour = int(
                        observation_key.split(
                            " ",
                            1,
                        )[1]
                    )

            except (
                TypeError,
                ValueError,
                IndexError,
            ):

                observation_hour = None

            # ------------------------------------------------
            # Moon condition for same observation hour
            # ------------------------------------------------

            observation_moon = moon_by_hour.get(
                observation_hour,
                moon_data,
            )

            moon_illumination = float(
                observation_moon.get(
                    "moon_illumination",
                    100.0,
                )
            )

            moon_score = normalize_moon_illumination(
                moon_illumination
            )

            # ------------------------------------------------
            # Weather for same observation hour
            # ------------------------------------------------

            observation_weather = (
                get_weather_for_observation_time(
                    weather_data,
                    observation_time,
                )
            )

            if observation_weather[
                "weather_data_available"
            ]:

                weather_match_count += 1

            else:

                weather_fallback_count += 1

            cloud_cover = observation_weather[
                "cloud_cover"
            ]

            humidity = observation_weather[
                "humidity"
            ]

            atmospheric_visibility = observation_weather[
                "visibility_km"
            ]

            # ------------------------------------------------
            # Weather
            # ------------------------------------------------

            weather_score = calculate_weather_score(

                cloud_cover=cloud_cover,

                humidity=humidity,

                visibility_km=atmospheric_visibility,
            )

            # ------------------------------------------------
            # Astronomical visibility
            # ------------------------------------------------

            altitude = observation.get(
                "altitude"
            )

            visibility_score = (
                calculate_object_visibility_component(
                    altitude
                )
            )

            # ------------------------------------------------
            # Brightness
            # ------------------------------------------------

            magnitude = observation.get(
                "magnitude"
            )

            brightness_score = (
                calculate_brightness_component(
                    magnitude
                )
            )

            # ------------------------------------------------
            # Telescope
            # ------------------------------------------------

            object_type = observation.get(
                "object_type",
                "Unknown",
            )

            telescope_score_raw = (
                calculate_telescope_score(

                    object_magnitude=(
                        float(magnitude)
                        if magnitude is not None
                        else 99.0
                    ),

                    telescope_aperture_mm=(
                        telescope_aperture
                    ),

                    object_type=object_type,
                )
            )

            telescope_score = clamp(
                float(
                    telescope_score_raw
                ) / 100.0
            )

            # ------------------------------------------------
            # Preference
            # ------------------------------------------------

            preference_score_raw = (
                calculate_preference_score(

                    object_type=object_type,

                    preferred_object_type=(
                        preferred_object_type
                    ),

                    experience_level=(
                        experience_level
                    ),
                )
            )

            preference_score = clamp(
                float(
                    preference_score_raw
                ) / 100.0
            )

            # ------------------------------------------------
            # Final AstroScore
            # ------------------------------------------------

            astro_score = (
                calculate_adaptive_astro_score(

                    weather_score=weather_score,

                    moon_score=moon_score,

                    light_pollution_score=(
                        light_pollution_score
                    ),

                    telescope_score=telescope_score,

                    preference_score=preference_score,

                    visibility_score=visibility_score,

                    brightness_score=brightness_score,

                    weights=active_weights,
                )
            )

            # ------------------------------------------------
            # Score breakdown
            # ------------------------------------------------

            breakdown = (
                calculate_score_breakdown(

                    weather_score=weather_score,

                    moon_score=moon_score,

                    light_pollution_score=(
                        light_pollution_score
                    ),

                    telescope_score=telescope_score,

                    preference_score=preference_score,

                    visibility_score=visibility_score,

                    brightness_score=brightness_score,

                    weights=active_weights,
                )
            )

            # ------------------------------------------------
            # Factor scores
            # ------------------------------------------------

            factor_scores = {

                "weather": round(
                    weather_score * 100,
                    2,
                ),

                "moon": round(
                    moon_score * 100,
                    2,
                ),

                "light_pollution": round(
                    light_pollution_score * 100,
                    2,
                ),

                "telescope": round(
                    telescope_score * 100,
                    2,
                ),

                "preference": round(
                    preference_score * 100,
                    2,
                ),

                "visibility": round(
                    visibility_score * 100,
                    2,
                ),

                "brightness": round(
                    brightness_score * 100,
                    2,
                ),
            }

            # ------------------------------------------------
            # Factor weights
            # ------------------------------------------------

            factor_weights = {

                factor: round(
                    weight,
                    4,
                )

                for factor, weight
                in active_weights.items()
            }

            # ------------------------------------------------
            # Top contributing factors
            # ------------------------------------------------

            top_contributing_factors = (
                build_top_contributing_factors(

                    factor_scores=factor_scores,

                    weights=factor_weights,

                    breakdown=breakdown,

                    top_k=3,
                )
            )

            # ------------------------------------------------
            # Result
            # ------------------------------------------------

            result = dict(
                observation
            )

            result.update({

                # --------------------------------------------
                # Final score
                # --------------------------------------------

                "astro_score": astro_score,

                "category": (
                    get_score_category(
                        astro_score
                    )
                ),

                # --------------------------------------------
                # Individual factor scores
                # --------------------------------------------

                "weather_score": round(
                    weather_score * 100,
                    2,
                ),

                "moon_score": round(
                    moon_score * 100,
                    2,
                ),

                "light_pollution_score": round(
                    light_pollution_score * 100,
                    2,
                ),

                "telescope_score": round(
                    telescope_score * 100,
                    2,
                ),

                "preference_score": round(
                    preference_score * 100,
                    2,
                ),

                "visibility_score": round(
                    visibility_score * 100,
                    2,
                ),

                "brightness_score": round(
                    brightness_score * 100,
                    2,
                ),

                # --------------------------------------------
                # Structured explainability
                # --------------------------------------------

                "factor_scores": factor_scores,

                "factor_weights": factor_weights,

                "score_breakdown": breakdown,

                "top_contributing_factors": (
                    top_contributing_factors
                ),

                # --------------------------------------------
                # Weather information
                # --------------------------------------------

                "weather_data_available": (
                    observation_weather[
                        "weather_data_available"
                    ]
                ),

                "weather_match": (
                    observation_weather[
                        "weather_match"
                    ]
                ),
            })

            # ------------------------------------------------
            # Explanation
            # ------------------------------------------------

            result["explanation"] = (
                generate_explanation(
                    result
                )
            )

            scored_observations.append(
                result
            )

        except Exception:

            scoring_error_count += 1

    # ========================================================
    # BEST OBSERVATION FOR EACH OBJECT
    # ========================================================

    best_observations = (
        get_best_observation_per_object(
            scored_observations
        )
    )

    # ========================================================
    # GLOBAL RANKING
    # ========================================================

    best_observations.sort(

        key=lambda obj: (

            obj.get(
                "astro_score",
                0.0,
            ),

            obj.get(
                "altitude",
                -999.0,
            ),
        ),

        reverse=True,
    )

    recommendations = (
        best_observations[:top_n]
    )

    # ========================================================
    # REAL-TIME STATISTICS
    # ========================================================

    realtime_stats = {

        **{
            key: value

            for key, value
            in realtime_data.items()

            if key != "objects"
        },

        "scored_observation_count": (
            len(scored_observations)
        ),

        "unique_scored_object_count": (
            len(best_observations)
        ),

        "returned_recommendation_count": (
            len(recommendations)
        ),

        "scoring_error_count": (
            scoring_error_count
        ),

        "weather_match_count": (
            weather_match_count
        ),

        "weather_fallback_count": (
            weather_fallback_count
        ),
    }

    # ========================================================
    # SCORE STATISTICS
    # ========================================================

    scores = [

        float(
            obj.get(
                "astro_score",
                0.0,
            )
        )

        for obj in scored_observations

        if obj.get(
            "astro_score"
        ) is not None
    ]

    recommendation_scores = [

        float(
            obj.get(
                "astro_score",
                0.0,
            )
        )

        for obj in recommendations

        if obj.get(
            "astro_score"
        ) is not None
    ]

    mean_astro_score = (

        sum(scores) / len(scores)

        if scores

        else 0.0
    )

    mean_recommendation_score = (

        sum(recommendation_scores)
        / len(recommendation_scores)

        if recommendation_scores

        else 0.0
    )

    # ========================================================
    # METADATA
    # ========================================================

    metadata = {

        # ----------------------------------------------------
        # Main output
        # ----------------------------------------------------

        "recommendations": recommendations,

        # ----------------------------------------------------
        # Statistics
        # ----------------------------------------------------

        "realtime_stats": realtime_stats,

        # ----------------------------------------------------
        # Important statistics directly exposed
        # ----------------------------------------------------

        "candidate_count": (
            realtime_stats.get(
                "candidate_count",
                0,
            )
        ),

        "evaluation_count": (
            realtime_stats.get(
                "evaluation_count",
                0,
            )
        ),

        "observable_object_count": (
            realtime_stats.get(
                "observable_object_count",
                0,
            )
        ),

        "visible_observation_count": (
            realtime_stats.get(
                "visible_observation_count",
                0,
            )
        ),

        "scored_observation_count": (
            len(scored_observations)
        ),

        "unique_scored_object_count": (
            len(best_observations)
        ),

        "returned_recommendation_count": (
            len(recommendations)
        ),

        "scoring_error_count": (
            scoring_error_count
        ),

        "weather_match_count": (
            weather_match_count
        ),

        "weather_fallback_count": (
            weather_fallback_count
        ),

        # ----------------------------------------------------
        # Score statistics
        # ----------------------------------------------------

        "mean_astro_score": round(
            mean_astro_score,
            2,
        ),

        "mean_recommendation_score": round(
            mean_recommendation_score,
            2,
        ),

        # ----------------------------------------------------
        # Weights
        # ----------------------------------------------------

        "weights": active_weights,

        "base_weights": base_weights,

        "disabled_factor": disabled_factor,

        # ----------------------------------------------------
        # Environmental information
        # ----------------------------------------------------

        "weather": weather_data,

        "moon": moon_data,

        "light_pollution": {

            "bortle_class": bortle_level,

            "score": round(
                light_pollution_score,
                4,
            ),
        },

        # ----------------------------------------------------
        # Methodology
        # ----------------------------------------------------

        "scoring_method": (
            "A-MARS Adaptive Multi-Factor "
            "Scoring"
        ),

        "scoring_factors": [

            "weather",
            "moon",
            "light_pollution",
            "telescope",
            "preference",
            "visibility",
            "brightness",
        ],

        "weather_components": [

            "cloud_cover",
            "humidity",
            "atmospheric_visibility",
        ],

        "weather_double_counting": False,

        # ----------------------------------------------------
        # Explainability methodology
        # ----------------------------------------------------

        "explainability": {

            "factor_scores":
                "Normalized quality of each factor "
                "expressed from 0 to 100.",

            "factor_weights":
                "Adaptive importance assigned to each "
                "factor. Active weights sum to approximately 1.",

            "score_breakdown":
                "Weighted contribution of each factor "
                "to the final AstroScore.",

            "top_contributing_factors":
                "The factors with the largest weighted "
                "contribution to the final AstroScore.",

            "ranking_method":
                "All visible object-hour observations "
                "are scored. The highest-scoring "
                "observation is retained for each "
                "unique object, followed by global "
                "AstroScore ranking.",

            "explanation_method":
                "Human-readable explanation based on "
                "factor scores, observing conditions, "
                "object properties, and strongest "
                "weighted contributors.",
        },

        # ----------------------------------------------------
        # Experiment information
        # ----------------------------------------------------

        "experiment": {

            "date": date,

            "latitude": latitude,

            "longitude": longitude,

            "start_hour": start_hour,

            "end_hour": end_hour,

            "top_n": top_n,

            "preferred_object_type": (
                preferred_object_type
            ),

            "experience_level": (
                experience_level
            ),

            "telescope_aperture_mm": (
                telescope_aperture
            ),

            "bortle_class": (
                bortle_level
            ),

            "minimum_altitude": (
                minimum_altitude
            ),

            "timezone_offset_hours": (
                timezone_offset_hours
            ),
        },
    }

    # ========================================================
    # RETURN
    # ========================================================

    if return_metadata:

        return metadata

    return recommendations