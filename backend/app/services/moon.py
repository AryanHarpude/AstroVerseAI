from datetime import datetime, timedelta
from skyfield.api import load
from skyfield import almanac
import math

def get_moon_data(
    date: str,
    hour: int = 0,
    minute: int = 0,
    timezone_offset_hours: float = 0.0,
):
    """
    Calculate Moon phase and illumination for a specific local observation time.

    timezone_offset_hours converts the supplied local time to UTC before
    passing it to Skyfield. For India, use 5.5. The default 0.0 preserves
    backward compatibility for callers that already supply UTC.
    """
    eph = load("de421.bsp")
    ts = load.timescale()

    try:
        date_obj = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Date must be in YYYY-MM-DD format.")

    if not 0 <= hour <= 23:
        raise ValueError("Hour must be between 0 and 23.")
    if not 0 <= minute <= 59:
        raise ValueError("Minute must be between 0 and 59.")

    local_datetime = datetime(
        date_obj.year, date_obj.month, date_obj.day, hour, minute
    )
    utc_datetime = local_datetime - timedelta(hours=float(timezone_offset_hours))

    observation_time = ts.utc(
        utc_datetime.year,
        utc_datetime.month,
        utc_datetime.day,
        utc_datetime.hour,
        utc_datetime.minute,
    )

    moon_phase = almanac.moon_phase(eph, observation_time)
    phase_angle = moon_phase.degrees

    illumination = (
        (1 - math.cos(math.radians(phase_angle))) / 2
    ) * 100
    illumination = max(0.0, min(100.0, illumination))

    return {
        "date": date,
        "observation_time": f"{date_obj.strftime('%Y-%m-%d')}T{hour:02d}:{minute:02d}",
        "moon_phase_angle": float(round(phase_angle, 2)),
        "moon_illumination": float(round(illumination, 2)),
        "timezone_offset_hours": float(timezone_offset_hours),
    }

if __name__ == "__main__":
    print("A-MARS Moon Data Test")
    print("--------------------------------")
    for hour in range(20, 24):
        data = get_moon_data(
            date="2026-09-08",
            hour=hour,
            minute=0,
            timezone_offset_hours=5.5,
        )
        print(
            f"{hour:02d}:00 IST -> "
            f"{data['moon_illumination']}% illumination, "
            f"phase {data['moon_phase_angle']}°"
        )
