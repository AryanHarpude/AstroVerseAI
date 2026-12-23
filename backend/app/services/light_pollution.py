# ============================================================
# A-MARS LIGHT POLLUTION SCORING
# ============================================================


def calculate_light_pollution_score(
    bortle_class: int
):
    """
    Calculate a normalized light-pollution suitability score.

    Bortle Scale:
        1 = Excellent dark sky
        9 = Extremely light-polluted urban sky

    Returns:
        float: score between 0.0 and 1.0

    Formula:
        Score = (9 - Bortle Class) / 8

    Therefore:
        Bortle 1 → 1.000
        Bortle 2 → 0.875
        Bortle 3 → 0.750
        Bortle 4 → 0.625
        Bortle 5 → 0.500
        Bortle 6 → 0.375
        Bortle 7 → 0.250
        Bortle 8 → 0.125
        Bortle 9 → 0.000
    """

    # --------------------------------------------------------
    # Validate Bortle class
    # --------------------------------------------------------

    if not isinstance(bortle_class, int):
        raise TypeError(
            "Bortle class must be an integer."
        )

    if bortle_class < 1 or bortle_class > 9:
        raise ValueError(
            "Bortle class must be between 1 and 9."
        )

    # --------------------------------------------------------
    # Convert Bortle class to 0–1 suitability score
    # --------------------------------------------------------

    # Lower light pollution = better conditions.
    score = (9 - bortle_class) / 8

    return round(score, 3)


# ============================================================
# CONVERT SCORE TO PERCENTAGE
# ============================================================

def calculate_light_pollution_percentage(
    bortle_class: int
):
    """
    Convert Bortle suitability score
    into a 0–100 percentage.
    """

    score = calculate_light_pollution_score(
        bortle_class
    )

    return round(
        score * 100,
        2
    )


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print("A-MARS Light Pollution Test")
    print("--------------------------------")

    for bortle in range(1, 10):

        score = calculate_light_pollution_score(
            bortle
        )

        percentage = calculate_light_pollution_percentage(
            bortle
        )

        print(
            f"Bortle Class {bortle} "
            f"→ Score: {score} "
            f"→ {percentage}/100"
        )