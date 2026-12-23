"""
AstroVerse AI - Baseline Comparison Test

This file tests three baseline recommendation methods:

1. Altitude-only
2. Brightness-only
3. Fixed local catalogue

The baselines use the same real-time candidate engine
used by AstroVerse AI.

This file is for research evaluation.
It does not modify the A-MARS recommendation system.
"""

# ============================================================
# IMPORTS
# ============================================================

from app.services.realtime_objects import (
    get_realtime_visible_objects
)

from app.services.baseline import (
    rank_by_altitude,
    rank_by_brightness,
    rank_by_fixed_catalogue,
    get_best_observation_per_object
)

from app.database.database import SessionLocal
from app.database.models import CelestialObject


# ============================================================
# EXPERIMENT CONFIGURATION
# ============================================================

DATE = "2026-09-07"

LATITUDE = 18.5204
LONGITUDE = 73.8567

START_HOUR = 20
END_HOUR = 24

TOP_N = 10


# ============================================================
# 1. GET REAL-TIME CANDIDATES
# ============================================================

result = get_realtime_visible_objects(
    date=DATE,
    latitude=LATITUDE,
    longitude=LONGITUDE,
    start_hour=START_HOUR,
    end_hour=END_HOUR,
    preferred_object_type="Any"
)


visible_objects = result["objects"]


# ============================================================
# DISPLAY REAL-TIME ENGINE INFORMATION
# ============================================================

print("\n" + "=" * 70)
print("REAL-TIME CANDIDATE ENGINE")
print("=" * 70)

print(
    f"Candidates: "
    f"{result.get('candidate_count', 0)}"
)

print(
    f"Object/hour evaluations: "
    f"{result.get('evaluation_count', 0)}"
)

print(
    f"Observable unique objects: "
    f"{result.get('observable_object_count', 0)}"
)

print(
    f"Visible observations: "
    f"{result.get('visible_observation_count', 0)}"
)

print(
    f"Sources: "
    f"{result.get('sources', [])}"
)

print("=" * 70)


# ============================================================
# 2. REMOVE HOURLY DUPLICATES
# ============================================================

unique_objects = get_best_observation_per_object(
    visible_objects
)


print("\n" + "=" * 70)
print("BASELINE COMPARISON TEST")
print("=" * 70)

print(
    f"\nHourly visible observations: "
    f"{len(visible_objects)}"
)

print(
    f"Unique observable objects: "
    f"{len(unique_objects)}"
)


# ============================================================
# 3. ALTITUDE-ONLY BASELINE
# ============================================================

altitude_results = rank_by_altitude(
    unique_objects,
    top_n=TOP_N
)


print("\n" + "=" * 70)
print("TOP 10 — ALTITUDE ONLY")
print("=" * 70)


for i, obj in enumerate(
    altitude_results,
    1
):

    print(
        f"{i}. {obj['name']} | "
        f"Altitude: {obj['altitude']:.2f}° | "
        f"Magnitude: {obj['magnitude']} | "
        f"Time: {obj.get('time', 'N/A')}"
    )


# ============================================================
# 4. BRIGHTNESS-ONLY BASELINE
# ============================================================

brightness_results = rank_by_brightness(
    unique_objects,
    top_n=TOP_N
)


print("\n" + "=" * 70)
print("TOP 10 — BRIGHTNESS ONLY")
print("=" * 70)


for i, obj in enumerate(
    brightness_results,
    1
):

    print(
        f"{i}. {obj['name']} | "
        f"Magnitude: {obj['magnitude']} | "
        f"Altitude: {obj['altitude']:.2f}° | "
        f"Time: {obj.get('time', 'N/A')}"
    )


# ============================================================
# 5. LOAD FIXED LOCAL CATALOGUE
# ============================================================

db = SessionLocal()

try:

    local_catalogue = db.query(
        CelestialObject
    ).all()

    local_catalogue_objects = [
        {
            "name": obj.name,
            "object_type": obj.object_type,
            "magnitude": obj.magnitude
        }
        for obj in local_catalogue
    ]

finally:

    db.close()


# ============================================================
# 6. FIXED-CATALOGUE BASELINE
# ============================================================

fixed_catalogue_results = rank_by_fixed_catalogue(
    unique_objects,
    local_catalogue_objects,
    top_n=TOP_N
)


# Calculate how many local catalogue objects
# are observable in the current observation window.

local_names = {
    str(obj.get("name", "")).strip().lower()
    for obj in local_catalogue_objects
}


observable_fixed_objects = [
    obj
    for obj in unique_objects
    if str(obj.get("name", "")).strip().lower()
    in local_names
]


print("\n" + "=" * 70)
print("TOP 10 — FIXED CATALOGUE")
print("=" * 70)

print(
    f"Local catalogue objects: "
    f"{len(local_catalogue_objects)}"
)

print(
    f"Observable local catalogue objects: "
    f"{len(observable_fixed_objects)}"
)


for i, obj in enumerate(
    fixed_catalogue_results,
    1
):

    print(
        f"{i}. {obj['name']} | "
        f"Altitude: {obj['altitude']:.2f}° | "
        f"Magnitude: {obj['magnitude']} | "
        f"Time: {obj.get('time', 'N/A')}"
    )


# ============================================================
# 7. SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("BASELINE SUMMARY")
print("=" * 70)

print(
    f"Real-time candidates: "
    f"{result.get('candidate_count', 0)}"
)

print(
    f"Unique observable objects: "
    f"{len(unique_objects)}"
)

print(
    f"Altitude baseline recommendations: "
    f"{len(altitude_results)}"
)

print(
    f"Brightness baseline recommendations: "
    f"{len(brightness_results)}"
)

print(
    f"Fixed catalogue recommendations: "
    f"{len(fixed_catalogue_results)}"
)

print("=" * 70)


# ============================================================
# 8. TEST COMPLETED
# ============================================================

print("\nBASELINE TEST COMPLETED SUCCESSFULLY.")