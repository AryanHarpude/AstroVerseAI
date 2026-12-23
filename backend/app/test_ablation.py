"""
AstroVerse AI - Multi-Scenario A-MARS Ablation Study

Purpose
-------
Evaluate the contribution of individual A-MARS factors across
multiple observing scenarios.

For each scenario:

    1. Build the real-time candidate/visibility dataset ONCE.
    2. Reuse the SAME visibility dataset for all ablation experiments.
    3. Run:
        - Full A-MARS
        - Without Weather
        - Without Moon
        - Without Light Pollution
        - Without Telescope
        - Without Preference
    4. Compare:
        - Mean AstroScore
        - Top AstroScore
        - Top-1 object
        - Top-10 overlap
        - Score difference
        - Top-1 changes

IMPORTANT EXPERIMENTAL DESIGN
-----------------------------
User preference is an A-MARS scoring factor.

Therefore, preference is NOT used to filter the
real-time candidate/visibility dataset.

The visibility engine uses preferred_object_type="Any"
so that every ablation experiment receives the same
candidate and visibility dataset.

This is an evaluation script only.

Production recommendation code is not modified.
"""

from copy import deepcopy
from typing import Dict, List, Tuple

import app.services.recommendation as recommendation_module

from app.services.recommendation import generate_recommendations
from app.services.realtime_objects import get_realtime_visible_objects


# ============================================================
# CONFIGURATION
# ============================================================

TOP_N = 10


# ============================================================
# EXPERIMENTS
# ============================================================

EXPERIMENTS = [
    {
        "name": "Full A-MARS",
        "disabled_factor": None,
    },
    {
        "name": "Without Weather",
        "disabled_factor": "weather",
    },
    {
        "name": "Without Moon",
        "disabled_factor": "moon",
    },
    {
        "name": "Without Light Pollution",
        "disabled_factor": "light_pollution",
    },
    {
        "name": "Without Telescope",
        "disabled_factor": "telescope",
    },
    {
        "name": "Without Preference",
        "disabled_factor": "preference",
    },
]


# ============================================================
# MULTI-SCENARIO CONDITIONS
# ============================================================

SCENARIOS = [
    {
        "name": "Scenario 1 - Beginner City",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "date": "2026-09-07",
        "start_hour": 20,
        "end_hour": 24,
        "telescope_aperture": 70,
        "experience_level": "Beginner",
        "bortle_level": 8,
        "preferred_object_type": "Any",
    },
    {
        "name": "Scenario 2 - Beginner Suburban",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "date": "2026-09-08",
        "start_hour": 20,
        "end_hour": 24,
        "telescope_aperture": 114,
        "experience_level": "Beginner",
        "bortle_level": 6,
        "preferred_object_type": "Planet",
    },
    {
        "name": "Scenario 3 - Intermediate",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "date": "2026-09-09",
        "start_hour": 20,
        "end_hour": 24,
        "telescope_aperture": 150,
        "experience_level": "Intermediate",
        "bortle_level": 5,
        "preferred_object_type": "Nebula",
    },
    {
        "name": "Scenario 4 - Advanced Dark Sky",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "date": "2026-09-10",
        "start_hour": 20,
        "end_hour": 24,
        "telescope_aperture": 250,
        "experience_level": "Advanced",
        "bortle_level": 3,
        "preferred_object_type": "Any",
    },
    {
        "name": "Scenario 5 - Advanced Galaxy",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "date": "2026-09-11",
        "start_hour": 20,
        "end_hour": 24,
        "telescope_aperture": 300,
        "experience_level": "Advanced",
        "bortle_level": 2,
        "preferred_object_type": "Galaxy",
    },
]


# ============================================================
# REAL-TIME VISIBILITY CACHE
# ============================================================

"""
Cache structure:

    scenario conditions
            ↓
    real-time visibility result

The expensive Skyfield visibility calculation is performed
ONLY ONCE per scenario.

IMPORTANT:
preferred_object_type is intentionally NOT part of the
cache key.

This guarantees that user preference cannot change the
candidate/visibility dataset.
"""

REALTIME_CACHE: Dict[Tuple, Dict] = {}


def make_cache_key(scenario: Dict) -> Tuple:
    """
    Create a unique cache key for a scenario.

    User preference is deliberately excluded because
    preference is an A-MARS scoring factor, not a
    visibility/candidate filtering condition.
    """

    return (
        scenario["date"],
        scenario["latitude"],
        scenario["longitude"],
        scenario["start_hour"],
        scenario["end_hour"],
    )


def get_cached_visibility(scenario: Dict) -> Dict:
    """
    Get real-time visibility data for a scenario.

    If it has already been calculated, return the cached result.

    IMPORTANT:
    The visibility engine always receives
    preferred_object_type="Any".
    """

    cache_key = make_cache_key(scenario)

    if cache_key in REALTIME_CACHE:
        return deepcopy(REALTIME_CACHE[cache_key])

    print()
    print("[REAL-TIME ENGINE]")
    print("Calculating visibility dataset for scenario...")
    print("Candidate filtering preference: DISABLED")
    print("Visibility dataset preference: Any")

    visibility_result = get_realtime_visible_objects(
        date=scenario["date"],
        latitude=scenario["latitude"],
        longitude=scenario["longitude"],
        start_hour=scenario["start_hour"],
        end_hour=scenario["end_hour"],
        preferred_object_type="Any",
    )

    REALTIME_CACHE[cache_key] = deepcopy(
        visibility_result
    )

    return deepcopy(visibility_result)


# ============================================================
# MONKEY PATCH
# ============================================================

def create_cached_visibility_function(
    scenario: Dict,
):
    """
    Create a cached function compatible with
    recommendation.py.

    generate_recommendations() calls:

        recommendation_module.get_realtime_visible_objects()

    Therefore we temporarily replace that function during
    each scenario experiment.

    The cached visibility dataset is identical for every
    ablation experiment within the scenario.
    """

    cached_visibility = get_cached_visibility(
        scenario
    )

    def cached_function(
        date: str,
        latitude: float,
        longitude: float,
        start_hour: int = 20,
        end_hour: int = 24,
        preferred_object_type: str = "Any",
        **kwargs,
    ):
        """
        Return the same cached visibility dataset.

        preferred_object_type is intentionally ignored.

        Preference belongs to the A-MARS scoring layer.
        """

        return deepcopy(cached_visibility)

    return cached_function


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_object_name(
    obj: Dict,
) -> str:
    """
    Safely extract object name.
    """

    return str(
        obj.get(
            "name",
            "Unknown",
        )
    ).strip()


def get_top_names(
    recommendations: List[Dict],
    top_n: int = TOP_N,
) -> List[str]:
    """
    Return normalized names of Top-N recommendations.
    """

    names = []

    for obj in recommendations[:top_n]:

        name = get_object_name(obj)

        if name:
            names.append(
                name.lower()
            )

    return names


def calculate_top10_overlap(
    full_recommendations: List[Dict],
    ablation_recommendations: List[Dict],
) -> float:
    """
    Calculate Top-N overlap with respect to the
    Full A-MARS Top-N set.

    Formula:

        overlap =
            common objects /
            full model objects
            * 100
    """

    full_names = set(
        get_top_names(
            full_recommendations
        )
    )

    ablation_names = set(
        get_top_names(
            ablation_recommendations
        )
    )

    if not full_names:
        return 0.0

    common_objects = (
        full_names.intersection(
            ablation_names
        )
    )

    return round(
        len(common_objects)
        / len(full_names)
        * 100,
        2,
    )


def calculate_mean_score(
    recommendations: List[Dict],
) -> float:
    """
    Calculate mean AstroScore.
    """

    scores = []

    for obj in recommendations:

        score = obj.get(
            "astro_score"
        )

        if score is None:
            score = obj.get(
                "AstroScore"
            )

        if score is not None:

            try:
                scores.append(
                    float(score)
                )

            except (
                ValueError,
                TypeError,
            ):
                pass

    if not scores:
        return 0.0

    return round(
        sum(scores)
        / len(scores),
        2,
    )


def get_top_score(
    recommendations: List[Dict],
) -> float:
    """
    Get highest AstroScore.
    """

    if not recommendations:
        return 0.0

    obj = recommendations[0]

    score = obj.get(
        "astro_score"
    )

    if score is None:
        score = obj.get(
            "AstroScore"
        )

    if score is None:
        return 0.0

    try:
        return round(
            float(score),
            2,
        )

    except (
        ValueError,
        TypeError,
    ):
        return 0.0


def get_top_object(
    recommendations: List[Dict],
) -> str:
    """
    Get Top-1 object name.
    """

    if not recommendations:
        return "None"

    return get_object_name(
        recommendations[0]
    )


def calculate_score_change(
    full_score: float,
    ablation_score: float,
) -> Tuple[float, float]:
    """
    Calculate absolute and percentage score change.

    Returns:

        absolute_change
        percentage_change
    """

    absolute_change = round(
        ablation_score
        - full_score,
        2,
    )

    if full_score == 0:

        percentage_change = 0.0

    else:

        percentage_change = round(
            (
                absolute_change
                / full_score
            )
            * 100,
            2,
        )

    return (
        absolute_change,
        percentage_change,
    )


# ============================================================
# WEIGHT VALIDATION
# ============================================================

def get_actual_weights(
    metadata: Dict,
) -> Dict:
    """
    Extract the actual adaptive weights used by A-MARS.

    recommendation.py may expose the actual weights as
    factor_weights or weights.

    factor_weights is preferred because it represents
    the scoring weights explicitly.
    """

    factor_weights = metadata.get(
        "factor_weights"
    )

    if isinstance(
        factor_weights,
        dict,
    ):
        return factor_weights

    weights = metadata.get(
        "weights"
    )

    if isinstance(
        weights,
        dict,
    ):
        return weights

    return {}


def validate_weights(
    metadata: Dict,
) -> Tuple[bool, bool, float]:
    """
    Validate:

    1. Actual active weights sum to approximately 1.
    2. Disabled factor has zero weight.
    3. Return calculated total for diagnostics.
    """

    weights = get_actual_weights(
        metadata
    )

    if not weights:
        return (
            False,
            False,
            0.0,
        )

    numeric_weights = {}

    for key, value in weights.items():

        try:
            numeric_weights[key] = float(
                value
            )

        except (
            ValueError,
            TypeError,
        ):
            continue

    if not numeric_weights:
        return (
            False,
            False,
            0.0,
        )

    total = sum(
        numeric_weights.values()
    )

    weights_sum_valid = (
        abs(total - 1.0)
        < 0.001
    )

    disabled_factor = metadata.get(
        "disabled_factor"
    )

    disabled_factor_valid = True

    if disabled_factor:

        disabled_weight = numeric_weights.get(
            disabled_factor,
            0.0,
        )

        disabled_factor_valid = (
            abs(disabled_weight)
            < 0.001
        )

    return (
        weights_sum_valid,
        disabled_factor_valid,
        round(total, 6),
    )


# ============================================================
# RUN ONE EXPERIMENT
# ============================================================

def run_experiment(
    scenario: Dict,
    experiment: Dict,
) -> Dict:
    """
    Run one A-MARS experiment.
    """

    disabled_factor = experiment[
        "disabled_factor"
    ]

    result = generate_recommendations(

        latitude=scenario["latitude"],

        longitude=scenario["longitude"],

        date=scenario["date"],

        start_hour=scenario["start_hour"],

        end_hour=scenario["end_hour"],

        top_n=TOP_N,

        # Preference belongs here.
        preferred_object_type=scenario[
            "preferred_object_type"
        ],

        experience_level=scenario[
            "experience_level"
        ],

        telescope_aperture=scenario[
            "telescope_aperture"
        ],

        bortle_level=scenario[
            "bortle_level"
        ],

        disabled_factor=disabled_factor,

        return_metadata=True,
    )

    if not isinstance(
        result,
        dict,
    ):
        raise RuntimeError(
            "generate_recommendations() "
            "did not return metadata."
        )

    recommendations = result.get(
        "recommendations",
        [],
    )

    realtime_stats = result.get(
        "realtime_stats",
        {},
    )

    metadata = result

    mean_score = calculate_mean_score(
        recommendations
    )

    top_score = get_top_score(
        recommendations
    )

    top_object = get_top_object(
        recommendations
    )

    (
        weights_sum_valid,
        disabled_factor_valid,
        weight_total,
    ) = validate_weights(
        metadata
    )

    return {
        "scenario": scenario["name"],

        "experiment": experiment["name"],

        "disabled_factor": disabled_factor,

        "recommendations": recommendations,

        "mean_score": mean_score,

        "top_score": top_score,

        "top_object": top_object,

        "top_names": get_top_names(
            recommendations
        ),

        "realtime_stats": realtime_stats,

        "weights": get_actual_weights(
            metadata
        ),

        "weight_total": weight_total,

        "weights_sum_valid": (
            weights_sum_valid
        ),

        "disabled_factor_valid": (
            disabled_factor_valid
        ),

        "scoring_error_count": realtime_stats.get(
            "scoring_error_count",
            0,
        ),
    }


# ============================================================
# RUN ONE SCENARIO
# ============================================================

def run_scenario(
    scenario: Dict,
) -> List[Dict]:
    """
    Run all ablation experiments for one scenario.

    The real-time visibility dataset is calculated once
    and reused by every experiment.
    """

    print()

    print("=" * 75)

    print(
        f"SCENARIO: {scenario['name']}"
    )

    print("=" * 75)

    print(
        f"Location: "
        f"{scenario['latitude']}, "
        f"{scenario['longitude']}"
    )

    print(
        f"Date: {scenario['date']}"
    )

    print(
        f"Observation window: "
        f"{scenario['start_hour']:02d}:00 - "
        f"{scenario['end_hour']:02d}:00"
    )

    print(
        f"Telescope: "
        f"{scenario['telescope_aperture']} mm"
    )

    print(
        f"Experience: "
        f"{scenario['experience_level']}"
    )

    print(
        f"Bortle class: "
        f"{scenario['bortle_level']}"
    )

    print(
        f"Preference: "
        f"{scenario['preferred_object_type']}"
    )

    print()

    print(
        "EXPERIMENTAL CONTROL:"
    )

    print(
        "Preference affects A-MARS scoring only."
    )

    print(
        "Candidate/visibility filtering uses: Any"
    )

    # --------------------------------------------------------
    # Calculate realtime visibility ONCE
    # --------------------------------------------------------

    visibility_data = (
        get_cached_visibility(
            scenario
        )
    )

    print()

    print(
        "REAL-TIME CACHE DATA"
    )

    print(
        f"Candidates: "
        f"{visibility_data.get('candidate_count', 0)}"
    )

    print(
        f"Object/hour evaluations: "
        f"{visibility_data.get('evaluation_count', 0)}"
    )

    print(
        f"Observable unique objects: "
        f"{visibility_data.get('observable_object_count', 0)}"
    )

    print(
        f"Visible observations: "
        f"{visibility_data.get('visible_observation_count', 0)}"
    )

    candidate_count = int(
        visibility_data.get(
            "candidate_count",
            0,
        )
    )

    evaluation_count = int(
        visibility_data.get(
            "evaluation_count",
            0,
        )
    )

    visible_count = int(
        visibility_data.get(
            "visible_observation_count",
            0,
        )
    )

    if candidate_count == 0:

        print()
        print("WARNING:")
        print(
            "This scenario has zero candidates."
        )

    if evaluation_count == 0:

        print()
        print("WARNING:")
        print(
            "No object/hour evaluations were performed."
        )

    if visible_count == 0:

        print()
        print("WARNING:")
        print(
            "No visible observations were found."
        )

    # --------------------------------------------------------
    # Monkey patch recommendation module
    # --------------------------------------------------------

    original_function = (
        recommendation_module
        .get_realtime_visible_objects
    )

    cached_function = (
        create_cached_visibility_function(
            scenario
        )
    )

    recommendation_module.get_realtime_visible_objects = (
        cached_function
    )

    results = []

    try:

        for experiment in EXPERIMENTS:

            print()

            print(
                f"Running: "
                f"{experiment['name']}"
            )

            result = run_experiment(
                scenario,
                experiment,
            )

            results.append(
                result
            )

            print(
                f"Mean Score: "
                f"{result['mean_score']}"
            )

            print(
                f"Top Score: "
                f"{result['top_score']}"
            )

            print(
                f"Top Object: "
                f"{result['top_object']}"
            )

            print(
                f"Weight Sum: "
                f"{result['weight_total']}"
            )

    finally:

        # Always restore original function.
        recommendation_module.get_realtime_visible_objects = (
            original_function
        )

    return results


# ============================================================
# ANALYZE SCENARIO
# ============================================================

def analyze_scenario(
    results: List[Dict],
) -> List[Dict]:
    """
    Compare all ablation experiments against
    Full A-MARS.
    """

    if not results:
        return []

    full_result = None

    for result in results:

        if result[
            "disabled_factor"
        ] is None:

            full_result = result
            break

    if full_result is None:
        return []

    full_score = full_result[
        "mean_score"
    ]

    full_top_object = full_result[
        "top_object"
    ]

    analysis = []

    for result in results:

        if result[
            "disabled_factor"
        ] is None:

            analysis.append({
                **result,
                "score_change": 0.0,
                "score_change_percentage": 0.0,
                "top10_overlap": 100.0,
                "top1_changed": False,
            })

            continue

        (
            score_change,
            percentage_change,
        ) = calculate_score_change(

            full_score,

            result[
                "mean_score"
            ],
        )

        top10_overlap = (
            calculate_top10_overlap(

                full_result[
                    "recommendations"
                ],

                result[
                    "recommendations"
                ],
            )
        )

        top1_changed = (
            result["top_object"]
            != full_top_object
        )

        analysis.append({

            **result,

            "score_change": score_change,

            "score_change_percentage": (
                percentage_change
            ),

            "top10_overlap": (
                top10_overlap
            ),

            "top1_changed": (
                top1_changed
            ),
        })

    return analysis


# ============================================================
# PRINT SCENARIO RESULTS
# ============================================================

def print_scenario_results(
    scenario_name: str,
    analysis: List[Dict],
):

    print()

    print("-" * 115)

    print(
        f"RESULTS: {scenario_name}"
    )

    print("-" * 115)

    print(
        f"{'Experiment':<28}"
        f"{'Mean':>10}"
        f"{'Top':>10}"
        f"{'Top Object':<20}"
        f"{'Overlap':>10}"
        f"{'Top-1':>10}"
    )

    print("-" * 115)

    for result in analysis:

        top1_status = (
            "CHANGED"
            if result["top1_changed"]
            else "Same"
        )

        top_object = (
            result["top_object"][:19]
            if result["top_object"]
            else "None"
        )

        print(
            f"{result['experiment']:<28}"
            f"{result['mean_score']:>10.2f}"
            f"{result['top_score']:>10.2f}"
            f"{top_object:<20}"
            f"{result['top10_overlap']:>9.2f}%"
            f"{top1_status:>10}"
        )


# ============================================================
# COLLECT AGGREGATE RESULTS
# ============================================================

def calculate_aggregate_results(
    all_analysis: List[List[Dict]],
) -> List[Dict]:
    """
    Aggregate results across all valid scenarios.
    """

    experiment_data = {}

    for scenario_results in all_analysis:

        for result in scenario_results:

            experiment_name = result[
                "experiment"
            ]

            if experiment_name not in experiment_data:

                experiment_data[
                    experiment_name
                ] = []

            experiment_data[
                experiment_name
            ].append(result)

    aggregate = []

    for (
        experiment_name,
        results,
    ) in experiment_data.items():

        count = len(results)

        average_mean_score = round(

            sum(
                r["mean_score"]
                for r in results
            )
            / count,

            2,
        )

        average_top_score = round(

            sum(
                r["top_score"]
                for r in results
            )
            / count,

            2,
        )

        average_score_change = round(

            sum(
                r["score_change"]
                for r in results
            )
            / count,

            2,
        )

        average_percentage_change = round(

            sum(
                r[
                    "score_change_percentage"
                ]
                for r in results
            )
            / count,

            2,
        )

        average_top10_overlap = round(

            sum(
                r["top10_overlap"]
                for r in results
            )
            / count,

            2,
        )

        top1_changes = sum(

            1

            for r in results

            if r["top1_changed"]
        )

        scoring_errors = sum(

            int(
                r.get(
                    "scoring_error_count",
                    0,
                )
            )

            for r in results
        )

        aggregate.append({

            "experiment": experiment_name,

            "scenarios": count,

            "average_mean_score":
                average_mean_score,

            "average_top_score":
                average_top_score,

            "average_score_change":
                average_score_change,

            "average_percentage_change":
                average_percentage_change,

            "average_top10_overlap":
                average_top10_overlap,

            "top1_changes":
                top1_changes,

            "scoring_errors":
                scoring_errors,
        })

    return aggregate


# ============================================================
# PRINT AGGREGATE RESULTS
# ============================================================

def print_aggregate_results(
    aggregate: List[Dict],
):

    print()

    print()

    print("=" * 125)

    print(
        "FINAL MULTI-SCENARIO ABLATION RESULTS"
    )

    print("=" * 125)

    print(
        f"{'Experiment':<28}"
        f"{'Avg Mean':>12}"
        f"{'Avg Top':>12}"
        f"{'Score Δ':>12}"
        f"{'Δ %':>10}"
        f"{'Top-10':>12}"
        f"{'Top-1 Changes':>15}"
    )

    print("-" * 125)

    for result in aggregate:

        print(

            f"{result['experiment']:<28}"

            f"{result['average_mean_score']:>12.2f}"

            f"{result['average_top_score']:>12.2f}"

            f"{result['average_score_change']:>12.2f}"

            f"{result['average_percentage_change']:>9.2f}%"

            f"{result['average_top10_overlap']:>11.2f}%"

            f"{result['top1_changes']:>15}"
        )


# ============================================================
# FACTOR SUMMARY
# ============================================================

def print_factor_summary(
    aggregate: List[Dict],
):

    print()

    print("=" * 100)

    print(
        "FACTOR SENSITIVITY SUMMARY"
    )

    print("=" * 100)

    for result in aggregate:

        if result[
            "experiment"
        ] == "Full A-MARS":

            continue

        factor_name = result[
            "experiment"
        ].replace(
            "Without ",
            "",
        )

        print()

        print(
            f"{factor_name}:"
        )

        print(
            f"  Average mean-score change: "
            f"{result['average_score_change']:+.2f}"
        )

        print(
            f"  Average percentage change: "
            f"{result['average_percentage_change']:+.2f}%"
        )

        print(
            f"  Average Top-10 overlap: "
            f"{result['average_top10_overlap']:.2f}%"
        )

        print(
            f"  Top-1 recommendation changed: "
            f"{result['top1_changes']} / "
            f"{result['scenarios']} scenarios"
        )

        print(
            f"  Total scoring errors: "
            f"{result['scoring_errors']}"
        )


# ============================================================
# VALIDATION
# ============================================================

def validate_results(
    all_analysis: List[List[Dict]],
):

    print()

    print("=" * 100)

    print(
        "EXPERIMENT VALIDATION"
    )

    print("=" * 100)

    all_weights_valid = True

    all_disabled_valid = True

    total_errors = 0

    total_results = 0

    for scenario_results in all_analysis:

        for result in scenario_results:

            total_results += 1

            if not result[
                "weights_sum_valid"
            ]:

                all_weights_valid = False

                print(
                    f"WARNING: Weight validation failed "
                    f"for {result['scenario']} - "
                    f"{result['experiment']} "
                    f"(sum={result['weight_total']})"
                )

            if not result[
                "disabled_factor_valid"
            ]:

                all_disabled_valid = False

                print(
                    f"WARNING: Disabled factor validation "
                    f"failed for {result['scenario']} - "
                    f"{result['experiment']}"
                )

            total_errors += int(
                result.get(
                    "scoring_error_count",
                    0,
                )
            )

    print()

    print(
        "Experiments validated: "
        f"{total_results}"
    )

    print(
        "All active weights sum to 1.0: "
        f"{'YES' if all_weights_valid else 'NO'}"
    )

    print(
        "All disabled factors have zero weight: "
        f"{'YES' if all_disabled_valid else 'NO'}"
    )

    print(
        "Total scoring errors: "
        f"{total_errors}"
    )

    return (
        all_weights_valid,
        all_disabled_valid,
        total_errors,
    )


# ============================================================
# REAL-TIME CACHE SUMMARY
# ============================================================

def print_cache_summary():

    print()

    print("=" * 100)

    print(
        "REAL-TIME CACHE SUMMARY"
    )

    print("=" * 100)

    print(
        f"Cached visibility scenarios: "
        f"{len(REALTIME_CACHE)}"
    )

    total_candidates = 0

    total_evaluations = 0

    total_observable = 0

    total_visible = 0

    for data in REALTIME_CACHE.values():

        total_candidates += int(
            data.get(
                "candidate_count",
                0,
            )
        )

        total_evaluations += int(
            data.get(
                "evaluation_count",
                0,
            )
        )

        total_observable += int(
            data.get(
                "observable_object_count",
                0,
            )
        )

        total_visible += int(
            data.get(
                "visible_observation_count",
                0,
            )
        )

    print(
        f"Total candidate objects processed: "
        f"{total_candidates}"
    )

    print(
        f"Total object/hour evaluations: "
        f"{total_evaluations}"
    )

    print(
        f"Total observable unique objects: "
        f"{total_observable}"
    )

    print(
        f"Total visible observations: "
        f"{total_visible}"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print()

    print("=" * 100)

    print(
        "ASTROVERSE AI - A-MARS"
    )

    print(
        "MULTI-SCENARIO ABLATION STUDY"
    )

    print("=" * 100)

    print()

    print(
        "Purpose:"
    )

    print(
        "Evaluate the contribution of A-MARS factors "
        "across multiple observing scenarios."
    )

    print()

    print(
        f"Number of scenarios: "
        f"{len(SCENARIOS)}"
    )

    print(
        f"Number of experiments per scenario: "
        f"{len(EXPERIMENTS)}"
    )

    print(
        f"Total experiments: "
        f"{len(SCENARIOS) * len(EXPERIMENTS)}"
    )

    print()

    print(
        "EXPERIMENTAL CONTROL:"
    )

    print(
        "The real-time visibility dataset is "
        "independent of user preference."
    )

    print(
        "Preference is applied only during "
        "A-MARS scoring."
    )

    print()

    all_analysis = []

    # --------------------------------------------------------
    # Run every scenario
    # --------------------------------------------------------

    for scenario in SCENARIOS:

        try:

            results = run_scenario(
                scenario
            )

            visibility_data = (
                get_cached_visibility(
                    scenario
                )
            )

            candidate_count = int(
                visibility_data.get(
                    "candidate_count",
                    0,
                )
            )

            evaluation_count = int(
                visibility_data.get(
                    "evaluation_count",
                    0,
                )
            )

            visible_count = int(
                visibility_data.get(
                    "visible_observation_count",
                    0,
                )
            )

            # ------------------------------------------------
            # Scenario validity
            # ------------------------------------------------

            if (
                candidate_count == 0
                or evaluation_count == 0
                or visible_count == 0
            ):

                print()

                print(
                    "SCENARIO INVALID FOR AGGREGATION"
                )

                print(
                    f"Reason: "
                    f"candidate_count={candidate_count}, "
                    f"evaluation_count={evaluation_count}, "
                    f"visible_observations={visible_count}"
                )

                print(
                    "This scenario will NOT be included "
                    "in aggregate research results."
                )

                continue

            analysis = analyze_scenario(
                results
            )

            all_analysis.append(
                analysis
            )

            print_scenario_results(
                scenario["name"],
                analysis,
            )

        except Exception as error:

            print()

            print(
                "ERROR while running scenario:"
            )

            print(
                scenario["name"]
            )

            print(
                f"Error: {error}"
            )

            print(
                "Skipping this scenario."
            )

    # --------------------------------------------------------
    # Check whether anything completed
    # --------------------------------------------------------

    if not all_analysis:

        print()

        print(
            "No valid scenarios completed successfully."
        )

        return

    # --------------------------------------------------------
    # Aggregate
    # --------------------------------------------------------

    aggregate = (
        calculate_aggregate_results(
            all_analysis
        )
    )

    # --------------------------------------------------------
    # Print results
    # --------------------------------------------------------

    print_aggregate_results(
        aggregate
    )

    print_factor_summary(
        aggregate
    )

    (
        all_weights_valid,
        all_disabled_valid,
        total_errors,
    ) = validate_results(
        all_analysis
    )

    print_cache_summary()

    # --------------------------------------------------------
    # Final status
    # --------------------------------------------------------

    experiment_valid = (
        all_weights_valid
        and all_disabled_valid
        and total_errors == 0
    )

    print()

    print("=" * 100)

    print(
        "MULTI-SCENARIO ABLATION STUDY COMPLETED"
    )

    print("=" * 100)

    print()

    print(
        "EXPERIMENT DESIGN VALIDATION:"
    )

    print(
        "The same real-time visibility dataset was "
        "reused across ablation experiments within "
        "each valid scenario."
    )

    print(
        "User preference was applied only during "
        "A-MARS scoring."
    )

    print(
        "Candidate/visibility filtering used "
        "preferred_object_type='Any'."
    )

    print(
        "This provides a controlled comparison of "
        "the A-MARS scoring factors."
    )

    print()

    print(
        "RESEARCH VALIDATION STATUS: "
        f"{'VALID' if experiment_valid else 'CHECK REQUIRED'}"
    )

    print()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()