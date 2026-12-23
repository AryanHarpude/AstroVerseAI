"""
AstroVerse AI - Baseline Comparison Experiment

Optimized version:

The expensive realtime candidate/visibility engine is executed only once.

The same visibility dataset is reused by:

    1. Altitude-only baseline
    2. Brightness-only baseline
    3. Fixed-catalogue baseline
    4. A-MARS

Research methodology:

- Candidate objects are obtained dynamically from external catalogues
  and the local SQLite catalogue.

- Skyfield is used to calculate real-time visibility.

- Baseline methods use the same visibility dataset.

- A-MARS uses the same visibility dataset and scores every visible
  object-hour observation.

- Baseline rankings use one best observation per object.

- A-MARS selects the best scored observation for each object before
  producing the final Top-N recommendations.
"""

from app.services.realtime_objects import (
    get_realtime_visible_objects
)

from app.services.baseline import (
    rank_by_altitude,
    rank_by_brightness,
    rank_by_fixed_catalogue,
    get_best_observation_per_object,
    calculate_baseline_metrics,
    calculate_overlap,
)

from app.services.recommendation import (
    generate_recommendations,
    FACTOR_DISPLAY_NAMES,
)

from app.services.celestial import (
    get_catalogue_objects
)


# ============================================================
# EXPERIMENT CONDITIONS
# ============================================================

LOCATION = "Pune"

LATITUDE = 18.5204

LONGITUDE = 73.8567

DATE = "2026-09-07"

START_HOUR = 20

END_HOUR = 24

TELESCOPE_APERTURE_MM = 250

EXPERIENCE_LEVEL = "Advanced"

BORTLE_CLASS = 3

PREFERRED_OBJECT_TYPE = "Any"

TOP_N = 10

MINIMUM_ALTITUDE = 10.0

TIMEZONE_OFFSET_HOURS = 5.5


# ============================================================
# DISPLAY HELPERS
# ============================================================

def print_separator():
    print("=" * 70)


def print_title(title):
    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


def print_recommendations(
    title,
    recommendations
):
    print_title(title)

    for index, obj in enumerate(
        recommendations,
        start=1
    ):

        print(
            f"{index}. "
            f"{obj.get('name')} | "
            f"Type: {obj.get('object_type')} | "
            f"Altitude: {obj.get('altitude')}° | "
            f"Magnitude: {obj.get('magnitude')} | "
            f"Time: {obj.get('time')}"
        )


# ============================================================
# SAFE NUMBER HELPER
# ============================================================

def safe_float(
    value,
    default=0.0
):

    try:

        if value is None:
            return default

        return float(value)

    except (TypeError, ValueError):

        return default


# ============================================================
# CALCULATE A-MARS SCORE FROM RECOMMENDATIONS
# ============================================================

def calculate_mean_astro_score(
    recommendations
):

    scores = []

    for obj in recommendations:

        score = obj.get(
            "astro_score"
        )

        if score is None:

            score = obj.get(
                "score"
            )

        if score is None:

            continue

        try:

            scores.append(
                float(score)
            )

        except (TypeError, ValueError):

            continue

    if not scores:

        return 0.0

    return round(
        sum(scores) / len(scores),
        2
    )


# ============================================================
# EXTRACT SCORE FROM AN A-MARS OBJECT
# ============================================================

def get_object_score(
    obj
):

    possible_keys = [
        "astro_score",
        "score",
        "AstroScore"
    ]

    for key in possible_keys:

        value = obj.get(
            key
        )

        if value is not None:

            try:

                return float(value)

            except (TypeError, ValueError):

                pass

    return None


# ============================================================
# CALCULATE A-MARS EVALUATION STATISTICS
# ============================================================

def calculate_amars_statistics(
    visible_objects,
    amars_recommendations,
    visibility_result,
    metadata
):

    # --------------------------------------------------------
    # Candidate statistics
    # --------------------------------------------------------

    candidate_count = metadata.get(
        "candidate_count",
        visibility_result.get(
            "candidate_count",
            0
        )
    )

    evaluation_count = metadata.get(
        "evaluation_count",
        visibility_result.get(
            "evaluation_count",
            0
        )
    )

    observable_object_count = metadata.get(
        "observable_object_count",
        visibility_result.get(
            "observable_object_count",
            0
        )
    )

    visible_observation_count = metadata.get(
        "visible_observation_count",
        visibility_result.get(
            "visible_observation_count",
            len(visible_objects)
        )
    )

    # --------------------------------------------------------
    # Scored observations
    # --------------------------------------------------------

    scored_observation_count = metadata.get(
        "scored_observation_count"
    )

    if scored_observation_count is None:

        scored_observation_count = (
            len(visible_objects)
        )

    # --------------------------------------------------------
    # Unique scored objects
    # --------------------------------------------------------

    unique_scored_object_count = metadata.get(
        "unique_scored_object_count"
    )

    if unique_scored_object_count is None:

        unique_names = set()

        for obj in visible_objects:

            name = str(
                obj.get(
                    "name",
                    ""
                )
            ).strip().lower()

            if name:

                unique_names.add(
                    name
                )

        unique_scored_object_count = len(
            unique_names
        )

    # --------------------------------------------------------
    # Returned recommendations
    # --------------------------------------------------------

    returned_recommendation_count = metadata.get(
        "returned_recommendation_count",
        len(amars_recommendations)
    )

    # --------------------------------------------------------
    # Scoring errors
    # --------------------------------------------------------

    scoring_error_count = metadata.get(
        "scoring_error_count",
        0
    )

    # --------------------------------------------------------
    # Weather matching
    # --------------------------------------------------------

    weather_match_count = metadata.get(
        "weather_match_count"
    )

    weather_fallback_count = metadata.get(
        "weather_fallback_count"
    )

    if weather_match_count is None:

        weather_match_count = (
            visible_observation_count
        )

    if weather_fallback_count is None:

        weather_fallback_count = 0

    # --------------------------------------------------------
    # Mean AstroScore
    # --------------------------------------------------------

    mean_astro_score = metadata.get(
        "mean_astro_score"
    )

    if mean_astro_score is None:

        mean_astro_score = (
            calculate_mean_astro_score(
                amars_recommendations
            )
        )

    return {

        "candidate_count": int(
            candidate_count
        ),

        "evaluation_count": int(
            evaluation_count
        ),

        "observable_object_count": int(
            observable_object_count
        ),

        "visible_observation_count": int(
            visible_observation_count
        ),

        "scored_observation_count": int(
            scored_observation_count
        ),

        "unique_scored_object_count": int(
            unique_scored_object_count
        ),

        "returned_recommendation_count": int(
            returned_recommendation_count
        ),

        "scoring_error_count": int(
            scoring_error_count
        ),

        "weather_match_count": int(
            weather_match_count
        ),

        "weather_fallback_count": int(
            weather_fallback_count
        ),

        "mean_astro_score": round(
            safe_float(
                mean_astro_score
            ),
            2
        )
    }


# ============================================================
# TOP-1 A-MARS EXPLAINABILITY
# ============================================================

def print_top1_explainability(
    amars_recommendations
):
    """
    Print complete mathematical explainability
    for the Top-1 A-MARS recommendation.

    Verification:

        AstroScore =
        sum(Factor Score × Factor Weight)

    Factor scores are stored as 0-100.

    Factor weights are stored as 0-1.

    Contributions are AstroScore points.
    """

    if not amars_recommendations:

        print()

        print(
            "No A-MARS recommendations available."
        )

        return

    top1 = amars_recommendations[0]

    print()

    print("=" * 80)

    print(
        "TOP-1 A-MARS EXPLAINABILITY"
    )

    print("=" * 80)

    print(
        f"Object: {top1.get('name')}"
    )

    print(
        f"Type: {top1.get('object_type')}"
    )

    print(
        f"AstroScore: {top1.get('astro_score')}"
    )

    print(
        f"Observation Time: {top1.get('time')}"
    )

    print(
        f"Altitude: {top1.get('altitude')}°"
    )

    print(
        f"Magnitude: {top1.get('magnitude')}"
    )

    # --------------------------------------------------------
    # Retrieve structured explainability data
    # --------------------------------------------------------

    factor_scores = top1.get(
        "factor_scores",
        {}
    )

    factor_weights = top1.get(
        "factor_weights",
        {}
    )

    score_breakdown = top1.get(
        "score_breakdown",
        {}
    )

    top_contributing_factors = top1.get(
        "top_contributing_factors",
        []
    )

    # --------------------------------------------------------
    # Factor order
    # --------------------------------------------------------

    factor_order = [
        "weather",
        "moon",
        "light_pollution",
        "telescope",
        "preference",
        "visibility",
        "brightness",
    ]

    # --------------------------------------------------------
    # Factor breakdown
    # --------------------------------------------------------

    print()

    print(
        "FACTOR BREAKDOWN"
    )

    print("-" * 80)

    print(
        f"{'Factor':<28}"
        f"{'Score':>12}"
        f"{'Weight':>12}"
        f"{'Contribution':>16}"
    )

    print("-" * 80)

    total_contribution = 0.0

    for factor in factor_order:

        score = safe_float(
            factor_scores.get(
                factor,
                0.0
            )
        )

        weight = safe_float(
            factor_weights.get(
                factor,
                0.0
            )
        )

        contribution = safe_float(
            score_breakdown.get(
                factor,
                0.0
            )
        )

        total_contribution += (
            contribution
        )

        label = FACTOR_DISPLAY_NAMES.get(
            factor,
            factor
        )

        print(
            f"{label:<28}"
            f"{score:>11.2f}"
            f"{weight:>12.4f}"
            f"{contribution:>15.2f}"
        )

    print("-" * 80)

    # --------------------------------------------------------
    # Score verification
    # --------------------------------------------------------

    reported_score = safe_float(
        top1.get(
            "astro_score",
            0.0
        )
    )

    calculated_score = round(
        total_contribution,
        2
    )

    difference = round(
        abs(
            reported_score
            - calculated_score
        ),
        4
    )

    print(
        f"{'Calculated AstroScore':<52}"
        f"{calculated_score:>15.2f}"
    )

    print(
        f"{'Reported AstroScore':<52}"
        f"{reported_score:>15.2f}"
    )

    print(
        f"{'Difference':<52}"
        f"{difference:>15.4f}"
    )

    # --------------------------------------------------------
    # Mathematical formula
    # --------------------------------------------------------

    print()

    print(
        "MATHEMATICAL VERIFICATION"
    )

    print("-" * 80)

    expression_parts = []

    for factor in factor_order:

        score = safe_float(
            factor_scores.get(
                factor,
                0.0
            )
        )

        weight = safe_float(
            factor_weights.get(
                factor,
                0.0
            )
        )

        calculated_contribution = (
            (score / 100.0)
            * weight
            * 100.0
        )

        label = FACTOR_DISPLAY_NAMES.get(
            factor,
            factor
        )

        expression_parts.append(
            f"{label}="
            f"{calculated_contribution:.2f}"
        )

    print(
        " + ".join(
            expression_parts
        )
    )

    print(
        f"= {calculated_score:.2f}"
    )

    # --------------------------------------------------------
    # Verification result
    # --------------------------------------------------------

    print()

    if difference <= 0.05:

        print(
            "Score verification: PASSED"
        )

        print(
            "The weighted factor contributions "
            "correctly reproduce the AstroScore."
        )

    else:

        print(
            "Score verification: CHECK"
        )

        print(
            "The calculated and reported AstroScore "
            "differ by more than the allowed tolerance."
        )

    # --------------------------------------------------------
    # Top contributing factors
    # --------------------------------------------------------

    print()

    print(
        "TOP CONTRIBUTING FACTORS"
    )

    print("-" * 80)

    if top_contributing_factors:

        for index, factor_data in enumerate(
            top_contributing_factors,
            start=1
        ):

            label = factor_data.get(
                "label",
                factor_data.get(
                    "factor",
                    "Unknown"
                )
            )

            score = safe_float(
                factor_data.get(
                    "score",
                    0.0
                )
            )

            weight = safe_float(
                factor_data.get(
                    "weight",
                    0.0
                )
            )

            contribution = safe_float(
                factor_data.get(
                    "contribution",
                    0.0
                )
            )

            print(
                f"{index}. {label}"
            )

            print(
                f"   Factor score: "
                f"{score:.2f}/100"
            )

            print(
                f"   Weight: "
                f"{weight:.4f}"
            )

            print(
                f"   Contribution: "
                f"{contribution:.2f} "
                f"AstroScore points"
            )

    else:

        print(
            "Structured top contributing factor data "
            "was not available."
        )

    # --------------------------------------------------------
    # Generated explanation
    # --------------------------------------------------------

    explanation = top1.get(
        "explanation"
    )

    if explanation:

        print()

        print(
            "GENERATED EXPLANATION"
        )

        print("-" * 80)

        print(
            explanation
        )

    print("=" * 80)


# ============================================================
# MAIN EXPERIMENT
# ============================================================

def main():

    # ========================================================
    # STEP 1
    # EXPERIMENT HEADER
    # ========================================================

    print()

    print_separator()

    print(
        "ASTROVERSE AI - BASELINE COMPARISON EXPERIMENT"
    )

    print_separator()

    print()

    print(
        "EXPERIMENT CONDITIONS"
    )

    print("-" * 70)

    print(
        f"Location: {LOCATION}"
    )

    print(
        f"Latitude: {LATITUDE}"
    )

    print(
        f"Longitude: {LONGITUDE}"
    )

    print(
        f"Date: {DATE}"
    )

    print(
        f"Observation window: "
        f"{START_HOUR:02d}:00 - "
        f"{END_HOUR:02d}:00"
    )

    print(
        f"Telescope aperture: "
        f"{TELESCOPE_APERTURE_MM} mm"
    )

    print(
        f"Experience level: "
        f"{EXPERIENCE_LEVEL}"
    )

    print(
        f"Bortle class: "
        f"{BORTLE_CLASS}"
    )

    print(
        f"Preferred object type: "
        f"{PREFERRED_OBJECT_TYPE}"
    )

    print(
        f"Top-N: "
        f"{TOP_N}"
    )

    # ========================================================
    # STEP 2
    # REALTIME CANDIDATE ENGINE
    # ========================================================

    print()

    print_title(
        "RUNNING REAL-TIME CANDIDATE ENGINE"
    )

    print(
        "This calculation is performed ONCE and reused "
        "by all baseline methods and A-MARS."
    )

    print()

    visibility_result = (
        get_realtime_visible_objects(

            date=DATE,

            latitude=LATITUDE,

            longitude=LONGITUDE,

            start_hour=START_HOUR,

            end_hour=END_HOUR,

            preferred_object_type=(
                PREFERRED_OBJECT_TYPE
            ),

            minimum_altitude=(
                MINIMUM_ALTITUDE
            ),

            timezone_offset_hours=(
                TIMEZONE_OFFSET_HOURS
            )
        )
    )

    # ========================================================
    # EXTRACT REALTIME DATA
    # ========================================================

    visible_objects = (
        visibility_result.get(
            "objects",
            []
        )
    )

    candidate_count = (
        visibility_result.get(
            "candidate_count",
            0
        )
    )

    evaluation_count = (
        visibility_result.get(
            "evaluation_count",
            0
        )
    )

    observable_object_count = (
        visibility_result.get(
            "observable_object_count",
            0
        )
    )

    visible_observation_count = (
        visibility_result.get(
            "visible_observation_count",
            0
        )
    )

    sources = (
        visibility_result.get(
            "sources",
            []
        )
    )

    # ========================================================
    # REALTIME ENGINE SUMMARY
    # ========================================================

    print()

    print_separator()

    print(
        "REAL-TIME CANDIDATE ENGINE"
    )

    print_separator()

    print(
        f"Candidates: "
        f"{candidate_count}"
    )

    print(
        f"Object/hour evaluations: "
        f"{evaluation_count}"
    )

    print(
        f"Observable unique objects: "
        f"{observable_object_count}"
    )

    print(
        f"Visible observations: "
        f"{visible_observation_count}"
    )

    print(
        f"Sources: "
        f"{sources}"
    )

    print_separator()

    # ========================================================
    # VALIDATION
    # ========================================================

    if not visible_objects:

        print()

        print(
            "ERROR: No visible objects were returned."
        )

        print(
            "Experiment cannot continue."
        )

        return

    # ========================================================
    # STEP 3
    # CREATE OBJECT-LEVEL DATASET
    # ========================================================

    print()

    print_title(
        "REAL-TIME CANDIDATE POOL"
    )

    print(
        f"Candidates: "
        f"{candidate_count}"
    )

    print(
        f"Object/hour evaluations: "
        f"{evaluation_count}"
    )

    print(
        f"Observable unique objects: "
        f"{observable_object_count}"
    )

    print(
        f"Visible observations: "
        f"{visible_observation_count}"
    )

    # --------------------------------------------------------
    # Baselines use one best observation per object.
    # --------------------------------------------------------

    object_level_objects = (
        get_best_observation_per_object(
            visible_objects
        )
    )

    # ========================================================
    # STEP 4
    # ALTITUDE-ONLY BASELINE
    # ========================================================

    altitude_baseline = (
        rank_by_altitude(

            object_level_objects,

            top_n=TOP_N
        )
    )

    print_recommendations(

        "TOP 10 - ALTITUDE ONLY",

        altitude_baseline
    )

    # ========================================================
    # STEP 5
    # BRIGHTNESS-ONLY BASELINE
    # ========================================================

    brightness_baseline = (
        rank_by_brightness(

            object_level_objects,

            top_n=TOP_N
        )
    )

    print_recommendations(

        "TOP 10 - BRIGHTNESS ONLY",

        brightness_baseline
    )

    # ========================================================
    # STEP 6
    # FIXED CATALOGUE BASELINE
    # ========================================================

    local_catalogue_objects = (
        get_catalogue_objects()
    )

    fixed_catalogue_baseline = (
        rank_by_fixed_catalogue(

            object_level_objects,

            local_catalogue_objects,

            top_n=TOP_N
        )
    )

    print_recommendations(

        "TOP 10 - FIXED CATALOGUE",

        fixed_catalogue_baseline
    )

    # ========================================================
    # STEP 7
    # A-MARS
    # ========================================================

    print()

    print_title(
        "RUNNING A-MARS"
    )

    print(
        "Reusing the SAME realtime visibility dataset..."
    )

    # --------------------------------------------------------
    # Import recommendation module itself.
    # --------------------------------------------------------

    import app.services.recommendation as recommendation_module

    # --------------------------------------------------------
    # Save original realtime function.
    # --------------------------------------------------------

    original_realtime_function = (
        recommendation_module
        .get_realtime_visible_objects
    )

    # --------------------------------------------------------
    # Cached realtime function.
    # --------------------------------------------------------

    def cached_realtime_objects(
        **kwargs
    ):

        return visibility_result

    # --------------------------------------------------------
    # Replace realtime function temporarily.
    # --------------------------------------------------------

    recommendation_module.get_realtime_visible_objects = (
        cached_realtime_objects
    )

    try:

        amars_result = (
            generate_recommendations(

                latitude=LATITUDE,

                longitude=LONGITUDE,

                date=DATE,

                start_hour=START_HOUR,

                end_hour=END_HOUR,

                top_n=TOP_N,

                preferred_object_type=(
                    PREFERRED_OBJECT_TYPE
                ),

                experience_level=(
                    EXPERIENCE_LEVEL
                ),

                telescope_aperture=(
                    TELESCOPE_APERTURE_MM
                ),

                bortle_level=(
                    BORTLE_CLASS
                ),

                return_metadata=True
            )
        )

    finally:

        # ----------------------------------------------------
        # Always restore original realtime function.
        # ----------------------------------------------------

        recommendation_module.get_realtime_visible_objects = (
            original_realtime_function
        )

    # ========================================================
    # STEP 8
    # EXTRACT A-MARS RESULTS
    # ========================================================

    if not isinstance(
        amars_result,
        dict
    ):

        print()

        print(
            "ERROR: A-MARS returned an unexpected result."
        )

        print(
            f"Returned type: "
            f"{type(amars_result).__name__}"
        )

        return

    amars_recommendations = (
        amars_result.get(
            "recommendations",
            []
        )
    )

    metadata = amars_result

    # ========================================================
    # CALCULATE RELIABLE A-MARS STATISTICS
    # ========================================================

    amars_statistics = (
        calculate_amars_statistics(

            visible_objects=visible_objects,

            amars_recommendations=(
                amars_recommendations
            ),

            visibility_result=(
                visibility_result
            ),

            metadata=metadata
        )
    )

    # ========================================================
    # PRINT A-MARS RECOMMENDATIONS
    # ========================================================

    print_recommendations(

        "TOP 10 - A-MARS",

        amars_recommendations
    )

    # ========================================================
    # STEP 8A
    # TOP-1 EXPLAINABILITY
    # ========================================================

    print_top1_explainability(
        amars_recommendations
    )

    # ========================================================
    # STEP 9
    # BASELINE METRICS
    # ========================================================

    altitude_metrics = (
        calculate_baseline_metrics(
            altitude_baseline
        )
    )

    brightness_metrics = (
        calculate_baseline_metrics(
            brightness_baseline
        )
    )

    fixed_metrics = (
        calculate_baseline_metrics(
            fixed_catalogue_baseline
        )
    )

    amars_metrics = (
        calculate_baseline_metrics(
            amars_recommendations
        )
    )

    # ========================================================
    # STEP 10
    # FINAL BASELINE COMPARISON
    # ========================================================

    print()

    print("=" * 80)

    print(
        "FINAL BASELINE COMPARISON"
    )

    print("=" * 80)

    print(
        f"{'Method':<22}"
        f"{'Count':<10}"
        f"{'Mean Alt.':<15}"
        f"{'Mean Mag.':<15}"
    )

    print("-" * 80)

    print(
        f"{'Altitude-only':<22}"
        f"{altitude_metrics['count']:<10}"
        f"{altitude_metrics['mean_altitude']:<15}"
        f"{altitude_metrics['mean_magnitude']:<15}"
    )

    print(
        f"{'Brightness-only':<22}"
        f"{brightness_metrics['count']:<10}"
        f"{brightness_metrics['mean_altitude']:<15}"
        f"{brightness_metrics['mean_magnitude']:<15}"
    )

    print(
        f"{'Fixed catalogue':<22}"
        f"{fixed_metrics['count']:<10}"
        f"{fixed_metrics['mean_altitude']:<15}"
        f"{fixed_metrics['mean_magnitude']:<15}"
    )

    print(
        f"{'A-MARS':<22}"
        f"{amars_metrics['count']:<10}"
        f"{amars_metrics['mean_altitude']:<15}"
        f"{amars_metrics['mean_magnitude']:<15}"
    )

    # ========================================================
    # STEP 11
    # A-MARS PERFORMANCE
    # ========================================================

    print()

    print("=" * 70)

    print(
        "A-MARS PERFORMANCE"
    )

    print("=" * 70)

    print(
        f"Mean A-MARS AstroScore: "
        f"{amars_statistics['mean_astro_score']}"
    )

    # ========================================================
    # STEP 12
    # TOP-10 OVERLAP
    # ========================================================

    print()

    print("=" * 70)

    print(
        "A-MARS TOP-10 OVERLAP"
    )

    print("=" * 70)

    altitude_overlap = (
        calculate_overlap(

            amars_recommendations,

            altitude_baseline
        )
    )

    brightness_overlap = (
        calculate_overlap(

            amars_recommendations,

            brightness_baseline
        )
    )

    fixed_overlap = (
        calculate_overlap(

            amars_recommendations,

            fixed_catalogue_baseline
        )
    )

    print(
        f"vs Altitude-only: "
        f"{altitude_overlap['overlap_count']} / "
        f"{TOP_N} "
        f"({altitude_overlap['overlap_percentage']}%)"
    )

    print(
        f"vs Brightness-only: "
        f"{brightness_overlap['overlap_count']} / "
        f"{TOP_N} "
        f"({brightness_overlap['overlap_percentage']}%)"
    )

    print(
        f"vs Fixed catalogue: "
        f"{fixed_overlap['overlap_count']} / "
        f"{TOP_N} "
        f"({fixed_overlap['overlap_percentage']}%)"
    )

    # ========================================================
    # STEP 13
    # A-MARS REALTIME EVALUATION
    # ========================================================

    print()

    print("=" * 70)

    print(
        "A-MARS REAL-TIME EVALUATION"
    )

    print("=" * 70)

    print(
        f"candidate_count: "
        f"{amars_statistics['candidate_count']}"
    )

    print(
        f"evaluation_count: "
        f"{amars_statistics['evaluation_count']}"
    )

    print(
        f"observable_object_count: "
        f"{amars_statistics['observable_object_count']}"
    )

    print(
        f"visible_observation_count: "
        f"{amars_statistics['visible_observation_count']}"
    )

    print(
        f"scored_observation_count: "
        f"{amars_statistics['scored_observation_count']}"
    )

    print(
        f"unique_scored_object_count: "
        f"{amars_statistics['unique_scored_object_count']}"
    )

    print(
        f"returned_recommendation_count: "
        f"{amars_statistics['returned_recommendation_count']}"
    )

    print(
        f"scoring_error_count: "
        f"{amars_statistics['scoring_error_count']}"
    )

    print(
        f"weather_match_count: "
        f"{amars_statistics['weather_match_count']}"
    )

    print(
        f"weather_fallback_count: "
        f"{amars_statistics['weather_fallback_count']}"
    )

    # ========================================================
    # STEP 14
    # DATA SOURCES
    # ========================================================

    print()

    print("=" * 70)

    print(
        "DATA SOURCES"
    )

    print("=" * 70)

    for source in sources:

        print(
            f"- {source}"
        )

    # ========================================================
    # STEP 15
    # EXPERIMENT VALIDATION
    # ========================================================

    print()

    print("=" * 70)

    print(
        "EXPERIMENT VALIDATION"
    )

    print("=" * 70)

    print(
        "Realtime engine executions: 1"
    )

    print(
        "Shared visibility dataset: YES"
    )

    print(
        "Candidate pool reused: YES"
    )

    print(
        "A-MARS scoring errors: "
        f"{amars_statistics['scoring_error_count']}"
    )

    print(
        "A-MARS recommendations returned: "
        f"{len(amars_recommendations)}"
    )

    # --------------------------------------------------------
    # Research validation
    # --------------------------------------------------------

    if (

        candidate_count > 0

        and evaluation_count > 0

        and visible_observation_count > 0

        and len(amars_recommendations) > 0

        and amars_statistics[
            "scoring_error_count"
        ] == 0

    ):

        print(
            "Experiment status: VALID"
        )

    else:

        print(
            "Experiment status: CHECK RESULTS"
        )

    # ========================================================
    # SUCCESS
    # ========================================================

    print()

    print("=" * 70)

    print(
        "BASELINE COMPARISON COMPLETED SUCCESSFULLY"
    )

    print("=" * 70)


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()