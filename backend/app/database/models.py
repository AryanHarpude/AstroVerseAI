
from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Float,
    ForeignKey,
)

from app.database.database import Base


# ============================================================
# USER MODEL
# ============================================================
class User(Base):
    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    full_name = Column(
        String,
        nullable=False,
    )

    email = Column(
        String,
        unique=True,
        nullable=False,
        index=True,
    )

    # Store password hash only, never plain-text password.
    password_hash = Column(
        String(255),
        nullable=True,
    )

    location = Column(
        String,
        nullable=True,
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )


# ============================================================
# STARGAZING DATA MODEL
# ============================================================
class StargazingData(Base):
    __tablename__ = "stargazing_data"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    location = Column(
        String,
        nullable=False,
    )

    date = Column(
        String,
        nullable=False,
    )

    cloud_cover = Column(
        Float,
        nullable=False,
    )

    humidity = Column(
        Float,
        nullable=False,
    )

    moon_illumination = Column(
        Float,
        nullable=False,
    )

    visibility = Column(
        Float,
        nullable=False,
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )


# ============================================================
# RECOMMENDATION HISTORY MODEL
# ============================================================
class RecommendationHistory(Base):
    """
    Stores A-MARS recommendation results.

    Each new history record should belong to a user.
    Existing records may have user_id=None during migration.

    Recommendations from the same observation request
    can share a session_id.
    """

    __tablename__ = "recommendation_history"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    # --------------------------------------------------------
    # ACCOUNT OWNERSHIP
    # --------------------------------------------------------
    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )

    # --------------------------------------------------------
    # OBSERVATION SESSION
    # --------------------------------------------------------
    session_id = Column(
        String(64),
        nullable=True,
        index=True,
    )

    # --------------------------------------------------------
    # OBSERVATION DETAILS
    # --------------------------------------------------------
    location = Column(
        String,
        nullable=False,
    )

    latitude = Column(
        Float,
        nullable=False,
    )

    longitude = Column(
        Float,
        nullable=False,
    )

    date = Column(
        String,
        nullable=False,
    )

    observation_window = Column(
        String,
        nullable=False,
    )

    # --------------------------------------------------------
    # ENVIRONMENT
    # --------------------------------------------------------
    moon_illumination = Column(
        Float,
        nullable=False,
        default=0.0,
    )

    # --------------------------------------------------------
    # USER PERSONALIZATION
    # --------------------------------------------------------
    preferred_object_type = Column(
        String,
        nullable=False,
    )

    experience_level = Column(
        String,
        nullable=False,
    )

    telescope_aperture_mm = Column(
        Float,
        nullable=False,
    )

    bortle_class = Column(
        Integer,
        nullable=False,
    )

    # --------------------------------------------------------
    # RECOMMENDED OBJECT
    # --------------------------------------------------------
    object_name = Column(
        String,
        nullable=False,
    )

    object_type = Column(
        String,
        nullable=False,
    )

    best_observation_time = Column(
        String,
        nullable=False,
    )

    altitude = Column(
        Float,
        nullable=False,
    )

    azimuth = Column(
        Float,
        nullable=False,
    )

    magnitude = Column(
        Float,
        nullable=False,
    )

    # --------------------------------------------------------
    # A-MARS SCORES
    # --------------------------------------------------------
    weather_score = Column(
        Float,
        nullable=False,
    )

    cloud_suitability_score = Column(
        Float,
        nullable=False,
    )

    light_pollution_score = Column(
        Float,
        nullable=False,
    )

    moon_suitability_score = Column(
        Float,
        nullable=False,
    )

    object_visibility_score = Column(
        Float,
        nullable=False,
    )

    telescope_score = Column(
        Float,
        nullable=False,
    )

    preference_score = Column(
        Float,
        nullable=False,
    )

    brightness_score = Column(
        Float,
        nullable=False,
    )

    astro_score = Column(
        Float,
        nullable=False,
    )

    recommendation = Column(
        String,
        nullable=False,
    )

    # --------------------------------------------------------
    # EXPLAINABLE AI
    # --------------------------------------------------------
    explanation = Column(
        String,
        nullable=False,
    )

    # --------------------------------------------------------
    # CREATED TIME
    # --------------------------------------------------------
    created_at = Column(
        DateTime,
        default=datetime.utcnow,
    )


# ============================================================
# CELESTIAL OBJECT CATALOGUE MODEL
# ============================================================
class CelestialObject(Base):
    """
    Stores normalized astronomical catalogue data.

    RA and Dec are catalogue coordinates.
    Skyfield uses these coordinates with observer location
    and observation time to calculate apparent altitude
    and azimuth.
    """

    __tablename__ = "celestial_objects"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    # --------------------------------------------------------
    # OBJECT INFORMATION
    # --------------------------------------------------------
    name = Column(
        String,
        nullable=False,
        index=True,
    )

    object_type = Column(
        String,
        nullable=False,
        index=True,
    )

    # --------------------------------------------------------
    # ASTRONOMICAL COORDINATES
    # --------------------------------------------------------
    ra_hours = Column(
        Float,
        nullable=False,
    )

    dec_degrees = Column(
        Float,
        nullable=False,
    )

    # --------------------------------------------------------
    # BRIGHTNESS
    # --------------------------------------------------------
    magnitude = Column(
        Float,
        nullable=False,
    )

    # --------------------------------------------------------
    # CATALOGUE INFORMATION
    # --------------------------------------------------------
    catalogue = Column(
        String,
        nullable=True,
    )

    catalogue_id = Column(
        String,
        nullable=True,
        index=True,
    )