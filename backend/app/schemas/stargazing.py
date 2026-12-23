from pydantic import BaseModel, Field


class StargazingRequest(BaseModel):

    # ========================================================
    # Location
    # ========================================================

    location: str

    latitude: float
    longitude: float

    # ========================================================
    # Observation date and time
    # ========================================================

    date: str

    start_hour: int = Field(
        default=20,
        ge=0,
        le=23
    )

    end_hour: int = Field(
        default=24,
        ge=1,
        le=24
    )

    # ========================================================
    # Number of recommendations
    # ========================================================

    top_n: int = Field(
        default=5,
        ge=1,
        le=20
    )

    # ========================================================
    # User Preferences
    # ========================================================

    preferred_object_type: str = Field(
        default="Any"
    )

    experience_level: str = Field(
        default="Beginner"
    )

    # ========================================================
    # Telescope
    # ========================================================

    telescope_aperture_mm: float = Field(
        default=130,
        gt=0
    )

    # ========================================================
    # Light Pollution
    # ========================================================

    bortle_class: int = Field(
        default=6,
        ge=1,
        le=9
    )