from uuid import uuid4
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.database.models import (
    StargazingData,
    RecommendationHistory,
)
from app.api.users import get_current_user
from app.database.models import User
from app.schemas.stargazing import StargazingRequest
from app.services.recommendation import generate_recommendations
from app.services.moon import get_moon_data
from app.services.sky_map import get_sky_map_data
from app.services.image_service import get_object_image


router = APIRouter(
    prefix="/stargazing",
    tags=["Stargazing"],
)


# ============================================================
# RECOMMENDATIONS
# ============================================================
@router.post("/recommend")
def recommend_stargazing(
    request: StargazingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate real-time personalized stargazing recommendations
    using the A-MARS scoring engine.
    Requires authentication.
    Saves recommendation history for the logged-in user.
    """
    session_id = str(uuid4())

    try:
        # ====================================================
        # A-MARS RECOMMENDATION ENGINE
        # ====================================================
        result = generate_recommendations(
            latitude=request.latitude,
            longitude=request.longitude,
            date=request.date,
            start_hour=request.start_hour,
            end_hour=request.end_hour,
            top_n=request.top_n,
            preferred_object_type=request.preferred_object_type,
            experience_level=request.experience_level,
            telescope_aperture_mm=request.telescope_aperture_mm,
            bortle_class=request.bortle_class,
            return_metadata=True,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Recommendation generation failed: {str(exc)}",
        )

    # ========================================================
    # EXTRACT RESULTS
    # ========================================================
    recommendations = result.get("recommendations", [])
    realtime_stats = result.get("realtime_stats", {})

    # ========================================================
    # ENVIRONMENTAL DATA
    # ========================================================
    weather_data = result.get("weather", {})
    moon_data = result.get("moon", {})
    light_pollution_data = result.get("light_pollution", {})

    moon_illumination = float(
        moon_data.get("moon_illumination", 0.0) or 0.0
    )

    # ========================================================
    # ADD IMAGE INFORMATION
    # ========================================================
    for recommendation in recommendations:
        object_name = recommendation.get("name", "")

        if not object_name:
            recommendation["image_url"] = None
            continue

        try:
            image_result = get_object_image(object_name)

            if image_result:
                recommendation["image_url"] = (
                    f"/stargazing/image/{object_name}?v=5"
                )

                recommendation["image_source"] = (
                    image_result.get("source")
                    if isinstance(image_result, dict)
                    else None
                )
            else:
                recommendation["image_url"] = None

        except Exception:
            recommendation["image_url"] = None

    # ========================================================
    # SAVE WEATHER DATA
    # ========================================================
    observation_hours = weather_data.get(
        "observation_hours",
        [],
    )

    for hour_data in observation_hours:
        try:
            weather_record = StargazingData(
                location=(
                    f"{request.latitude},{request.longitude}"
                ),
                date=request.date,
                cloud_cover=float(
                    hour_data.get("cloud_cover", 0.0) or 0.0
                ),
                humidity=float(
                    hour_data.get("humidity", 0.0) or 0.0
                ),
                moon_illumination=moon_illumination,
                visibility=float(
                    hour_data.get("visibility_km", 0.0) or 0.0
                ),
            )

            db.add(weather_record)

        except Exception:
            continue

    # ========================================================
    # SAVE USER-SPECIFIC RECOMMENDATION HISTORY
    # ========================================================
    for recommendation in recommendations:
        try:
            object_name = str(
                recommendation.get("name", "Unknown")
            )

            object_type = str(
                recommendation.get("object_type", "Unknown")
            )

            altitude = float(
                recommendation.get("altitude", 0.0) or 0.0
            )

            azimuth = float(
                recommendation.get("azimuth", 0.0) or 0.0
            )

            magnitude = float(
                recommendation.get("magnitude")
                if recommendation.get("magnitude") is not None
                else 0.0
            )

            astro_score = float(
                recommendation.get("astro_score", 0.0) or 0.0
            )

            # Individual A-MARS factor scores
            weather_score = float(
                recommendation.get("weather_score", 0.0) or 0.0
            )

            # Authoritative A-MARS component scores.
            # The recommendation engine returns these values on a
            # 0-100 scale inside component_scores. Persist these
            # values so History matches the A-MARS Score Breakdown.
            component_scores = (
                recommendation.get("component_scores")
                or recommendation.get("componentScores")
                or {}
            )

            weather_score = float(
                component_scores.get(
                    "weather",
                    recommendation.get(
                        "weather_score",
                        weather_score,
                    ),
                )
                or 0.0
            )

            cloud_suitability_score = float(
                component_scores.get(
                    "cloud_suitability",
                    recommendation.get(
                        "cloud_suitability_score",
                        0.0,
                    ),
                )
                or 0.0
            )

            light_pollution_score = float(
                component_scores.get(
                    "light_pollution_suitability",
                    recommendation.get(
                        "light_pollution_score",
                        0.0,
                    ),
                )
                or 0.0
            )

            moon_suitability_score = float(
                component_scores.get(
                    "moon_suitability",
                    recommendation.get(
                        "moon_suitability_score",
                        recommendation.get(
                            "moon_score",
                            0.0,
                        ),
                    ),
                )
                or 0.0
            )

            object_visibility_score = float(
                component_scores.get(
                    "visibility",
                    recommendation.get(
                        "object_visibility_score",
                        recommendation.get(
                            "visibility_score",
                            0.0,
                        ),
                    ),
                )
                or 0.0
            )

            telescope_score = float(
                component_scores.get(
                    "telescope",
                    recommendation.get(
                        "telescope_score",
                        0.0,
                    ),
                )
                or 0.0
            )

            preference_score = float(
                component_scores.get(
                    "preference",
                    recommendation.get(
                        "preference_score",
                        0.0,
                    ),
                )
                or 0.0
            )

            brightness_score = float(
                component_scores.get(
                    "brightness",
                    recommendation.get(
                        "brightness_score",
                        0.0,
                    ),
                )
                or 0.0
            )

            # Recommendation text
            recommendation_text = str(
                recommendation.get(
                    "category",
                    "Recommended",
                )
            )

            explanation = str(
                recommendation.get(
                    "explanation",
                    "",
                )
            )

            # Best observation time
            best_observation_time = str(
                recommendation.get(
                    "time",
                    "",
                )
            )

            # Moon illumination for the actual observation hour
            recommendation_moon_illumination = moon_illumination

            try:
                observation_hour = int(
                    best_observation_time.split(" ")[1]
                    .split(":")[0]
                )

                recommendation_moon = get_moon_data(
                    date=request.date,
                    hour=observation_hour,
                    minute=0,
                    timezone_offset_hours=5.5,
                )

                recommendation_moon_illumination = float(
                    recommendation_moon.get(
                        "moon_illumination",
                        moon_illumination,
                    )
                    or moon_illumination
                )

            except (ValueError, IndexError, TypeError):
                recommendation_moon_illumination = (
                    moon_illumination
                )

            # Store complete recommendation.
            # IMPORTANT: Associate history with the authenticated user.
            history_record = RecommendationHistory(
                user_id=current_user.id,
                session_id=session_id,
                location=(
                    f"{request.latitude},{request.longitude}"
                ),
                latitude=float(request.latitude),
                longitude=float(request.longitude),
                date=request.date,
                observation_window=(
                    f"{request.start_hour:02d}:00"
                    f"-{request.end_hour:02d}:00"
                ),
                moon_illumination=(
                    recommendation_moon_illumination
                ),
                preferred_object_type=(
                    request.preferred_object_type
                ),
                experience_level=request.experience_level,
                telescope_aperture_mm=float(
                    request.telescope_aperture_mm
                ),
                bortle_class=int(request.bortle_class),
                object_name=object_name,
                object_type=object_type,
                best_observation_time=best_observation_time,
                altitude=altitude,
                azimuth=azimuth,
                magnitude=magnitude,
                weather_score=weather_score,
                cloud_suitability_score=(
                    cloud_suitability_score
                ),
                light_pollution_score=light_pollution_score,
                moon_suitability_score=moon_suitability_score,
                object_visibility_score=object_visibility_score,
                telescope_score=telescope_score,
                preference_score=preference_score,
                brightness_score=brightness_score,
                astro_score=astro_score,
                recommendation=recommendation_text,
                explanation=explanation,
            )

            db.add(history_record)

        except Exception as exc:
            print(
                "Recommendation history save error:",
                exc,
            )

    # ========================================================
    # COMMIT DATABASE
    # ========================================================
    try:
        db.commit()

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Database save failed: {str(exc)}",
        )

    # ========================================================
    # FINAL API RESPONSE
    # ========================================================
    return {
        "project": "AstroVerse AI",
        "session_id": session_id,
        "location": {
            "latitude": request.latitude,
            "longitude": request.longitude,
        },
        "date": request.date,
        "observation_window": {
            "start_hour": request.start_hour,
            "end_hour": request.end_hour,
        },
        "count": len(recommendations),
        "realtime_stats": realtime_stats,
        "user_profile": {
            "preferred_object_type": (
                request.preferred_object_type
            ),
            "experience_level": request.experience_level,
            "telescope_aperture_mm": (
                request.telescope_aperture_mm
            ),
            "bortle_class": request.bortle_class,
        },
        "environment": {
            "moon": moon_data,
            "light_pollution": light_pollution_data,
            "weather": weather_data,
        },
        "recommendations": recommendations,
    }


# ============================================================
# OBJECT IMAGE
# ============================================================
@router.get("/image/{object_name}")
def object_image(
    object_name: str,
):
    """
    Return the image associated with an astronomical object.
    """

    try:
        image_result = get_object_image(object_name)

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Image retrieval failed: {str(exc)}",
        )

    if not image_result:
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        )

    # Support image service returning raw bytes
    # or a dictionary containing image bytes.
    if isinstance(image_result, bytes):
        image_bytes = image_result
        media_type = "image/jpeg"

    elif isinstance(image_result, dict):
        image_bytes = image_result.get("image")

        if image_bytes is None:
            image_bytes = image_result.get("content")

        media_type = image_result.get(
            "media_type",
            "image/jpeg",
        )

        if image_bytes is None:
            raise HTTPException(
                status_code=404,
                detail="Image data not available.",
            )

    else:
        raise HTTPException(
            status_code=404,
            detail="Invalid image response.",
        )

    return Response(
        content=image_bytes,
        media_type=media_type,
        headers={
            "Cache-Control": (
                "no-store, no-cache, must-revalidate, max-age=0"
            ),
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


# ============================================================
# SKY MAP
# ============================================================
@router.get("/sky-map")
def sky_map(
    date: str,
    hour: int,
    latitude: float,
    longitude: float,
    timezone_offset_hours: float = 5.5,
):
    """
    Generate sky-map data for the requested location and hour.
    """

    # Validate date
    try:
        datetime.strptime(date, "%Y-%m-%d")

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use YYYY-MM-DD.",
        )

    # Validate latitude
    if not (-90.0 <= float(latitude) <= 90.0):
        raise HTTPException(
            status_code=400,
            detail="Latitude must be between -90 and 90.",
        )

    # Validate longitude
    if not (-180.0 <= float(longitude) <= 180.0):
        raise HTTPException(
            status_code=400,
            detail="Longitude must be between -180 and 180.",
        )

    # Validate hour
    if hour < 0 or hour > 23:
        raise HTTPException(
            status_code=400,
            detail="Hour must be between 0 and 23.",
        )

    # sky_map.py expects timezone_offset_hours
    try:
        return get_sky_map_data(
            date=date,
            hour=hour,
            latitude=float(latitude),
            longitude=float(longitude),
            timezone_offset_hours=float(
                timezone_offset_hours
            ),
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Sky map generation failed: {str(exc)}",
        )


# ============================================================
# USER-SPECIFIC RECOMMENDATION HISTORY
# ============================================================
@router.get("/")
def get_all_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return recommendation history for the logged-in user.
    """

    records = (
        db.query(RecommendationHistory)
        .filter(
            RecommendationHistory.user_id
            == current_user.id
        )
        .order_by(
            RecommendationHistory.created_at.desc()
        )
        .all()
    )

    return records


@router.get("/history")
def get_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return recommendation history for the logged-in user.
    """

    records = (
        db.query(RecommendationHistory)
        .filter(
            RecommendationHistory.user_id
            == current_user.id
        )
        .order_by(
            RecommendationHistory.created_at.desc()
        )
        .all()
    )

    return records


@router.get("/history/session/{session_id}")
def get_session_history(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return a session's recommendations only if they
    belong to the logged-in user.
    """

    records = (
        db.query(RecommendationHistory)
        .filter(
            RecommendationHistory.session_id
            == session_id,
            RecommendationHistory.user_id
            == current_user.id,
        )
        .order_by(
            RecommendationHistory.created_at.asc()
        )
        .all()
    )

    return {
        "session_id": session_id,
        "count": len(records),
        "recommendations": records,
    }


@router.get("/history/{history_id}")
def get_history_by_id(
    history_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return one recommendation-history record
    belonging to the logged-in user.
    """

    record = (
        db.query(RecommendationHistory)
        .filter(
            RecommendationHistory.id == history_id,
            RecommendationHistory.user_id
            == current_user.id,
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="History record not found.",
        )

    return record


@router.get("/{history_id}")
def get_history_record(
    history_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Backward-compatible route for retrieving
    the logged-in user's recommendation-history record.
    """

    record = (
        db.query(RecommendationHistory)
        .filter(
            RecommendationHistory.id == history_id,
            RecommendationHistory.user_id
            == current_user.id,
        )
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="History record not found.",
        )

    return record