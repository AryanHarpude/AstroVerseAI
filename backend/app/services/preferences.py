# ============================================================
# A-MARS User Preference Module
# ============================================================


def calculate_preference_score(
    object_type: str,
    preferred_object_type: str,
    experience_level: str
):
    """
    Calculate compatibility between a celestial object
    and the user's observation preferences.

    Factors:
    - Preferred object type
    - User experience level

    Returns:
        Score between 0 and 100.
    """

    # --------------------------------------------------------
    # Normalize input
    # --------------------------------------------------------

    object_type = str(object_type).strip()

    preferred_object_type = (
        str(preferred_object_type)
        .strip()
    )

    experience_level = (
        str(experience_level)
        .strip()
    )

    # --------------------------------------------------------
    # 1. Object-Type Preference
    # --------------------------------------------------------

    if (
        preferred_object_type.lower() == "any"
        or
        preferred_object_type.lower()
        == object_type.lower()
    ):
        preference_score = 1.0

    else:
        # Object does not match user's preference,
        # but it is still allowed as a recommendation.
        preference_score = 0.40

    # --------------------------------------------------------
    # 2. Experience-Level Compatibility
    # --------------------------------------------------------

    experience = experience_level.lower()

    difficulty_factor = {

        "beginner": {
            "Star": 1.00,
            "Planet": 1.00,
            "Star Cluster": 0.90,
            "Nebula": 0.70,
            "Galaxy": 0.60
        },

        "intermediate": {
            "Star": 0.90,
            "Planet": 0.95,
            "Star Cluster": 1.00,
            "Nebula": 0.90,
            "Galaxy": 0.80
        },

        "advanced": {
            "Star": 0.80,
            "Planet": 0.90,
            "Star Cluster": 0.95,
            "Nebula": 1.00,
            "Galaxy": 1.00
        }
    }

    # If an unknown experience level is supplied,
    # use Beginner as the default.
    level_data = difficulty_factor.get(
        experience,
        difficulty_factor["beginner"]
    )

    # Find compatibility for the object type.
    # Unknown object types receive a neutral score.
    experience_factor = level_data.get(
        object_type,
        0.75
    )

    # --------------------------------------------------------
    # 3. Final Preference Score
    # --------------------------------------------------------

    final_score = (
        preference_score * 0.60
        + experience_factor * 0.40
    )

    return round(
        final_score * 100,
        2
    )


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print("A-MARS User Preference Test")
    print("--------------------------------")

    score = calculate_preference_score(
        object_type="Star",
        preferred_object_type="Star",
        experience_level="Beginner"
    )

    print(
        "Preference Score:",
        score
    )