import requests
import csv
import io

from sqlalchemy.orm import Session

from app.database.database import SessionLocal
from app.database.models import CelestialObject


# ============================================================
# VIZIER CONFIGURATION
# ============================================================

VIZIER_URL = "https://vizier.cds.unistra.fr/viz-bin/asu-tsv"

CATALOGUE_ID = "VII/118/ngc2000"


# ============================================================
# FETCH DATA FROM VIZIER
# ============================================================

def fetch_ngc_sample(limit=100):
    """
    Fetch NGC 2000.0 catalogue data from VizieR.
    """

    params = {
        "-source": CATALOGUE_ID,
        "-out": "Name Type RAB2000 DEB2000 mag",
        "-out.add": "_RAJ2000,_DEJ2000",
        "-out.max": str(limit),
    }

    response = requests.get(
        VIZIER_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.text


# ============================================================
# OBJECT TYPE NORMALIZATION
# ============================================================

def normalize_object_type(vizier_type):
    """
    Convert VizieR object-type codes
    into AstroVerse object types.
    """

    object_type = vizier_type.strip()

    type_mapping = {
        "Gx": "Galaxy",
        "GiC": "Galaxy",
        "GiP": "Galaxy",

        "OC": "Star Cluster",
        "GC": "Star Cluster",
        "Ast": "Star Cluster",

        "Nb": "Nebula",
        "Pl": "Nebula",
        "C+N": "Nebula",
    }

    return type_mapping.get(object_type)


# ============================================================
# NAME CLEANING
# ============================================================

def clean_object_name(name):
    """
    Clean catalogue object names.

    The NGC 2000 catalogue may return names such as:
        32
        7805
        I5370

    Preserve the source identifier but add a useful
    catalogue prefix where it can be determined.
    """

    name = name.strip()

    if not name:
        return None

    # Remove unnecessary spaces
    name = " ".join(name.split())

    # VizieR NGC entries can appear as plain numbers.
    # Convert them to NGC-style names.
    if name.isdigit():
        return f"NGC {name}"

    # IC catalogue identifiers are sometimes represented
    # using the "I" prefix in the source.
    if name.startswith("I") and name[1:].isdigit():
        return f"IC {name[1:]}"

    return name


# ============================================================
# MAGNITUDE VALIDATION
# ============================================================

def parse_magnitude(value):
    """
    Convert magnitude to float.

    Invalid, missing, or placeholder magnitudes are rejected.

    The previous importer used 99.0 for missing magnitude.
    That caused such objects to enter A-MARS with an
    artificial extremely faint brightness value.

    Returns:
        float or None
    """

    value = value.strip()

    if not value:
        return None

    try:
        magnitude = float(value)
    except ValueError:
        return None

    # Reject VizieR placeholder / invalid magnitude.
    if magnitude >= 90:
        return None

    return magnitude


# ============================================================
# PARSE VIZIER TSV
# ============================================================

def parse_vizier_tsv(text):
    """
    Convert VizieR TSV response into clean AstroVerse objects.
    """

    lines = []

    for line in text.splitlines():

        if not line.strip():
            continue

        # Ignore VizieR comment / metadata lines
        if line.startswith("#"):
            continue

        lines.append(line)

    if not lines:
        return []

    reader = csv.DictReader(
        io.StringIO("\n".join(lines)),
        delimiter="\t"
    )

    objects = []

    # Prevent duplicate objects during the same import.
    seen = set()

    for row in reader:

        # ----------------------------------------------------
        # Read raw fields
        # ----------------------------------------------------

        raw_name = row.get("Name", "").strip()
        vizier_type = row.get("Type", "").strip()

        magnitude_raw = row.get("mag", "").strip()

        ra_j2000 = row.get("_RAJ2000", "").strip()
        dec_j2000 = row.get("_DEJ2000", "").strip()

        # ----------------------------------------------------
        # Basic validation
        # ----------------------------------------------------

        if not raw_name:
            continue

        if not ra_j2000 or not dec_j2000:
            continue

        # ----------------------------------------------------
        # Object type
        # ----------------------------------------------------

        object_type = normalize_object_type(vizier_type)

        if object_type is None:
            continue

        # ----------------------------------------------------
        # Object name
        # ----------------------------------------------------

        name = clean_object_name(raw_name)

        if not name:
            continue

        # ----------------------------------------------------
        # Coordinates
        # ----------------------------------------------------

        try:
            ra_degrees = float(ra_j2000)
            dec_degrees = float(dec_j2000)

        except (TypeError, ValueError):
            continue

        # RA must be between 0 and 360 degrees
        if not 0 <= ra_degrees < 360:
            continue

        # Declination must be between -90 and +90 degrees
        if not -90 <= dec_degrees <= 90:
            continue

        # Convert RA degrees → RA hours
        ra_hours = ra_degrees / 15.0

        # ----------------------------------------------------
        # Magnitude
        # ----------------------------------------------------

        magnitude_value = parse_magnitude(magnitude_raw)

        # Do NOT insert objects with invalid magnitude.
        if magnitude_value is None:
            continue

        # ----------------------------------------------------
        # Duplicate protection
        # ----------------------------------------------------

        duplicate_key = (
            name.lower(),
            round(ra_hours, 8),
            round(dec_degrees, 8)
        )

        if duplicate_key in seen:
            continue

        seen.add(duplicate_key)

        # ----------------------------------------------------
        # Final normalized object
        # ----------------------------------------------------

        objects.append({
            "name": name,
            "object_type": object_type,
            "ra_hours": ra_hours,
            "dec_degrees": dec_degrees,
            "magnitude": magnitude_value,
            "catalogue": "VizieR",
            "catalogue_id": CATALOGUE_ID,
        })

    return objects


# ============================================================
# DATABASE IMPORT
# ============================================================

def import_objects_to_database(objects):
    """
    Insert catalogue objects into SQLite.

    Existing objects with the same name and catalogue
    are not inserted again.
    """

    db: Session = SessionLocal()

    inserted = 0
    skipped = 0

    try:

        for obj in objects:

            existing = (
                db.query(CelestialObject)
                .filter(
                    CelestialObject.name == obj["name"],
                    CelestialObject.catalogue_id == obj["catalogue_id"]
                )
                .first()
            )

            if existing:
                skipped += 1
                continue

            celestial_object = CelestialObject(
                name=obj["name"],
                object_type=obj["object_type"],
                ra_hours=obj["ra_hours"],
                dec_degrees=obj["dec_degrees"],
                magnitude=obj["magnitude"],
                catalogue=obj["catalogue"],
                catalogue_id=obj["catalogue_id"],
            )

            db.add(celestial_object)

            inserted += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    return inserted, skipped


# ============================================================
# MAIN IMPORT FUNCTION
# ============================================================

def import_ngc_catalogue(limit=100):
    """
    Complete VizieR → SQLite import process.
    """

    print("\nFetching catalogue data from VizieR...")

    raw_data = fetch_ngc_sample(limit)

    print("Parsing catalogue data...")

    objects = parse_vizier_tsv(raw_data)

    print(f"Clean objects found: {len(objects)}")

    print("Inserting objects into SQLite...")

    inserted, skipped = import_objects_to_database(objects)

    print("\n========== IMPORT RESULT ==========")

    print(f"Objects found : {len(objects)}")
    print(f"Inserted      : {inserted}")
    print(f"Skipped       : {skipped}")

    print("===================================\n")


# ============================================================
# RUN DIRECTLY
# ============================================================

if __name__ == "__main__":
    import_ngc_catalogue(100)