# ============================================================
# A-MARS Telescope Compatibility Module
# ============================================================


def calculate_telescope_score(
    object_magnitude: float,
    telescope_aperture_mm: float,
    object_type: str
):
    """
    Calculate telescope compatibility score.

    Factors:
    - Telescope aperture
    - Object brightness
    - Object type

    Returns:
        Score between 0 and 100.
    """

    # --------------------------------------------------------
    # Validate inputs
    # --------------------------------------------------------

    if telescope_aperture_mm <= 0:
        raise ValueError(
            "Telescope aperture must be greater than 0 mm."
        )

    if object_magnitude is None:
        raise ValueError(
            "Object magnitude cannot be None."
        )

    # --------------------------------------------------------
    # 1. Aperture Score
    # --------------------------------------------------------

    # Larger aperture generally allows observation
    # of fainter objects.

    aperture_score = min(
        telescope_aperture_mm / 200,
        1.0
    )

    # --------------------------------------------------------
    # 2. Object Brightness Score
    # --------------------------------------------------------

    # Lower astronomical magnitude = brighter object.
    #
    # Magnitude <= -2  → approximately maximum score
    # Magnitude >= 6   → minimum score

    brightness_score = (
        6.0 - object_magnitude
    ) / 8.0

    brightness_score = max(
        0.0,
        min(1.0, brightness_score)
    )

    # --------------------------------------------------------
    # 3. Object-Type Compatibility
    # --------------------------------------------------------

    object_type_score = {
        "Star": 0.85,
        "Planet": 1.00,
        "Galaxy": 0.70,
        "Nebula": 0.75,
        "Star Cluster": 0.90
    }.get(
        object_type,
        0.75
    )

    # --------------------------------------------------------
    # 4. Final Telescope Compatibility Score
    # --------------------------------------------------------

    telescope_score = (
        aperture_score * 0.40
        + brightness_score * 0.30
        + object_type_score * 0.30
    )

    return round(
        telescope_score * 100,
        2
    )


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print("A-MARS Telescope Compatibility Test")
    print("--------------------------------")

    score = calculate_telescope_score(
        object_magnitude=1.25,
        telescope_aperture_mm=130,
        object_type="Star"
    )

    print(
        "Telescope Compatibility Score:",
        score
    )