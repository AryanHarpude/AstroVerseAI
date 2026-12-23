"""
Celestial image service for AstroVerse AI.

Purpose
-------
Provides reliable images for celestial-object cards used by AstroVerse AI.

Source strategy
---------------
1. Verified curated astronomical images are used for the five supported stars.
2. NASA Image and Video Library is searched for planets and deep-sky objects.
3. NASA results are accepted only after strict object-specific validation.
4. If NASA does not provide a sufficiently confident match, a curated
   Wikimedia Commons fallback is used.
5. Selected image bytes are persistently cached locally by the backend.

Important
---------
This module ONLY handles celestial-object images.

It does not calculate:
- AstroScore
- recommendation weights
- visibility
- telescope compatibility
- A-MARS scoring logic
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import quote

import requests


# ============================================================================
# NASA Image and Video Library
# ============================================================================

NASA_IMAGE_SEARCH_URL = (
    "https://images-api.nasa.gov/search"
)

NASA_DETAILS_URL = (
    "https://images.nasa.gov/details"
)

REQUEST_TIMEOUT_SECONDS = 8
NASA_PAGE_SIZE = 30

# Wikimedia Commons API: exact-file lookup, not keyword image search.
COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
COMMONS_THUMB_WIDTH = 1200

COMMONS_FILE_TITLES: Dict[str, str] = {
    "vega": "Vega star.png",
    "deneb": "Deneb DSS.png",
    "polaris": "Polaris (star).jpg",
    "sirius": "Sirius A and B- A Double-Star System in the Constellation Canis Major (2940666747).jpg",
    "betelgeuse": "Betelgeuse.jpg",
    "venus": "Venus from Mariner 10.jpg",
    "jupiter": "Jupiter.jpg",
    "saturn": "Saturn (planet) large.jpg",
    "andromeda galaxy (m31)": "Andromeda Galaxy M31 - Heic1502a Full resolution.jpg",
    "orion nebula (m42)": "Orion Nebula (Hubble Space Telescope).jpg",
    "pleiades (m45)": "The Pleiades Star Cluster (48824393137).jpg",
}

REQUEST_HEADERS = {
    "User-Agent": (
        "AstroVerseAI/1.0 "
        "(celestial-object-image-service)"
    )
}


# ============================================================================
# Local persistent image cache
# ============================================================================

# Images are stored outside the Python memory cache so that:
#
# - clicking an object later does not require another external download
# - browser refresh does not cause another NASA/Wikimedia download
# - FastAPI reload does not destroy downloaded image bytes
#
# The cache version is deliberately included in the filename so that old
# incorrect cached images from previous implementations are never reused.

IMAGE_CACHE_VERSION = "v5-commons-api"

IMAGE_CACHE_DIR = (
    Path(__file__).resolve().parents[1]
    / "cache"
    / "celestial_images"
)

IMAGE_CACHE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================================
# Curated verified astronomical images
# ============================================================================

# These are used as the guaranteed source for the five star objects.
#
# This is intentional.
#
# NASA's broad search can return records whose title contains a star name
# while the actual image is an aircraft, spacecraft, mission, etc.
#
# The curated files below are known astronomical images.

FALLBACK_IMAGES: Dict[str, Dict[str, str]] = {

    # ------------------------------------------------------------------------
    # Vega
    # ------------------------------------------------------------------------

    "vega": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Vega_star.png"
        ),
        "title": "Vega",
        "credit": "Wikimedia Commons",
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Vega_star.png"
        ),
    },

    # ------------------------------------------------------------------------
    # Deneb
    # ------------------------------------------------------------------------

    # IMPORTANT:
    # Do NOT use Deneb.png because that file is explicitly an artist's
    # conception. Use a real sky photograph instead.
    #
    # This image shows the Milky Way centered on Deneb.
    # It is an actual astronomical photograph rather than concept art.

    "deneb": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Milky_way..jpg"
        ),
        "title": "Deneb and surrounding Milky Way",
        "credit": "Spark802 via Wikimedia Commons",
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Milky_way..jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Polaris
    # ------------------------------------------------------------------------

    "polaris": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Polaris_system.jpg"
        ),
        "title": "Polaris system",
        "credit": (
            "NASA/ESA/Hubble via Wikimedia Commons"
        ),
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Polaris_system.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Sirius
    # ------------------------------------------------------------------------

    "sirius": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/"
            "Sirius_A_and_B-_A_Double-Star_System_"
            "in_the_Constellation_Canis_Major_"
            "%282940666747%29.jpg"
        ),
        "title": "Sirius A and B",
        "credit": (
            "NASA/SAO/CXC via Wikimedia Commons"
        ),
        "source_url": (
            "https://commons.wikimedia.org/wiki/File:"
            "Sirius_A_and_B-_A_Double-Star_System_"
            "in_the_Constellation_Canis_Major_"
            "%282940666747%29.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Betelgeuse
    # ------------------------------------------------------------------------

    "betelgeuse": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Betelgeuse.jpg"
        ),
        "title": "Betelgeuse",
        "credit": "H. Raab via Wikimedia Commons",
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Betelgeuse.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Venus
    # ------------------------------------------------------------------------

    "venus": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Venus_from_Mariner_10.jpg"
        ),
        "title": "Venus from Mariner 10",
        "credit": (
            "NASA/JPL-Caltech via Wikimedia Commons"
        ),
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Venus_from_Mariner_10.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Jupiter
    # ------------------------------------------------------------------------

    "jupiter": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Jupiter.jpg"
        ),
        "title": "Jupiter",
        "credit": (
            "NASA/JPL/USGS via Wikimedia Commons"
        ),
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Jupiter.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Saturn
    # ------------------------------------------------------------------------

    "saturn": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/Saturn.png"
        ),
        "title": "Saturn",
        "credit": "NASA via Wikimedia Commons",
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Saturn.png"
        ),
    },

    # ------------------------------------------------------------------------
    # Andromeda Galaxy
    # ------------------------------------------------------------------------

    "andromeda galaxy (m31)": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/"
            "Andromeda_Galaxy_M31_-_Heic1502a_"
            "Full_resolution.jpg"
        ),
        "title": "Andromeda Galaxy (M31)",
        "credit": (
            "NASA/ESA Hubble via Wikimedia Commons"
        ),
        "source_url": (
            "https://commons.wikimedia.org/wiki/File:"
            "Andromeda_Galaxy_M31_-_Heic1502a_"
            "Full_resolution.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Orion Nebula
    # ------------------------------------------------------------------------

    "orion nebula (m42)": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/"
            "Orion_Nebula_%28Hubble_Space_Telescope%29.jpg"
        ),
        "title": "Orion Nebula (M42)",
        "credit": (
            "NASA/ESA Hubble via Wikimedia Commons"
        ),
        "source_url": (
            "https://commons.wikimedia.org/wiki/File:"
            "Orion_Nebula_%28Hubble_Space_Telescope%29.jpg"
        ),
    },

    # ------------------------------------------------------------------------
    # Pleiades
    # ------------------------------------------------------------------------

    "pleiades (m45)": {
        "url": (
            "https://commons.wikimedia.org/wiki/"
            "Special:FilePath/"
            "The_Pleiades_Star_Cluster_%2848824393137%29.jpg"
        ),
        "title": "Pleiades (M45)",
        "credit": "Wikimedia Commons",
        "source_url": (
            "https://commons.wikimedia.org/wiki/File:"
            "The_Pleiades_Star_Cluster_%2848824393137%29.jpg"
        ),
    },
}


# ============================================================================
# Objects whose images must be curated
# ============================================================================

# These are the five stellar objects where generic NASA search is too
# ambiguous. We use the verified astronomical images above directly.

CURATED_ONLY_KEYS = {
    "vega",
    "deneb",
    "polaris",
    "sirius",
    "betelgeuse",
}


# ============================================================================
# NASA search configuration
# ============================================================================

OBJECT_SEARCH_TERMS: Dict[str, list[str]] = {

    "venus": [
        "Venus planet",
        "Venus planetary image",
    ],

    "jupiter": [
        "Jupiter planet",
        "Jupiter planetary image",
    ],

    "saturn": [
        "Saturn planet",
        "Saturn planetary image",
    ],

    "andromeda galaxy (m31)": [
        "Andromeda Galaxy M31",
        "Andromeda Galaxy",
    ],

    "orion nebula (m42)": [
        "Orion Nebula M42",
        "Orion Nebula",
    ],

    "pleiades (m45)": [
        "Pleiades M45",
        "Pleiades star cluster",
    ],
}


# ============================================================================
# Object matching terms
# ============================================================================

OBJECT_MATCH_TERMS: Dict[str, list[str]] = {

    "vega": [
        "vega",
        "alpha lyrae",
    ],

    "deneb": [
        "deneb",
        "alpha cygni",
    ],

    "polaris": [
        "polaris",
        "alpha ursae minoris",
    ],

    "sirius": [
        "sirius",
    ],

    "betelgeuse": [
        "betelgeuse",
        "alpha orionis",
    ],

    "venus": [
        "venus",
    ],

    "jupiter": [
        "jupiter",
    ],

    "saturn": [
        "saturn",
    ],

    "andromeda galaxy (m31)": [
        "andromeda galaxy",
        "m31",
    ],

    "orion nebula (m42)": [
        "orion nebula",
        "m42",
        "ngc 1976",
    ],

    "pleiades (m45)": [
        "pleiades",
        "m45",
        "seven sisters",
    ],
}


# ============================================================================
# Strong false-positive rejection terms
# ============================================================================

GLOBAL_REJECT_TERMS = [

    "spacecraft",
    "space shuttle",
    "shuttle",
    "rocket",
    "launch vehicle",
    "launch",
    "mission",
    "aircraft",
    "airplane",
    "plane",
    "jet",
    "fighter",
    "ship",
    "vessel",
    "tanker",
    "oil tanker",
    "freighter",
    "carrier",
    "navy",
    "airport",
    "runway",
    "cockpit",
    "crew",
    "helicopter",

    # Space / mission context
    "expedition",
    "iss",
    "international space station",
    "astronaut",
    "cosmonaut",
    "payload",
    "booster",
    "orbiter",
    "lander",
    "rover",
]


# ============================================================================
# Concept-art / illustration rejection terms
# ============================================================================

ART_REJECT_TERMS = [

    "artist concept",
    "artist's concept",
    "artist illustration",
    "artist impression",
    "artist's impression",
    "concept art",
    "concept image",
    "concept illustration",
    "illustration",
    "illustrated",
    "artwork",
    "digital art",
    "rendering",
    "rendered",
    "simulation",
    "simulated",
    "visualization",
    "visualisation",
    "graphic",
    "diagram",
    "schematic",
    "imaginary",
    "fictional",
]


# ============================================================================
# Indirect/context image rejection terms
# ============================================================================

INDIRECT_CONTEXT_TERMS = [

    "telescope",
    "observatory",
    "camera",
    "instrument",
    "detector",
    "spectrograph",
    "spectrometer",
    "satellite",
    "space telescope",
    "ground station",
    "control room",
    "laboratory",
    "lab",
]


# ============================================================================
# Good direct signals
# ============================================================================

DIRECT_OBJECT_TERMS: Dict[str, list[str]] = {

    "vega": [
        "star",
        "stellar",
        "alpha lyrae",
        "vega",
    ],

    "deneb": [
        "star",
        "stellar",
        "alpha cygni",
        "deneb",
    ],

    "polaris": [
        "star",
        "stellar",
        "alpha ursae minoris",
        "polaris",
        "polaris system",
    ],

    "sirius": [
        "star",
        "stellar",
        "sirius",
        "sirius a",
        "sirius b",
        "double star",
        "binary star",
    ],

    "betelgeuse": [
        "star",
        "stellar",
        "alpha orionis",
        "betelgeuse",
        "red supergiant",
    ],

    "venus": [
        "venus",
        "planet",
        "planetary",
        "venus surface",
        "venus atmosphere",
    ],

    "jupiter": [
        "jupiter",
        "planet",
        "planetary",
        "jupiter atmosphere",
    ],

    "saturn": [
        "saturn",
        "planet",
        "planetary",
        "saturn atmosphere",
        "saturn rings",
        "rings of saturn",
    ],

    "andromeda galaxy (m31)": [
        "andromeda galaxy",
        "galaxy",
        "m31",
        "spiral galaxy",
    ],

    "orion nebula (m42)": [
        "orion nebula",
        "nebula",
        "m42",
        "ngc 1976",
    ],

    "pleiades (m45)": [
        "pleiades",
        "m45",
        "star cluster",
        "open cluster",
        "seven sisters",
    ],
}


# ============================================================================
# Strict stellar keys
# ============================================================================

STRICT_STELLAR_KEYS = {
    "vega",
    "deneb",
    "polaris",
    "sirius",
    "betelgeuse",
}


# ============================================================================
# Planet keys
# ============================================================================

PLANET_KEYS = {
    "venus",
    "jupiter",
    "saturn",
}


# ============================================================================
# Process-local metadata cache
# ============================================================================

_CACHE: Dict[
    str,
    Optional[Dict[str, Any]]
] = {}


# ============================================================================
# Helpers
# ============================================================================

def _normalise(
    value: Any,
) -> str:
    """
    Normalise text for case-insensitive matching.
    """

    value = str(
        value or ""
    ).strip().lower()

    value = (
        value
        .replace("–", "-")
        .replace("—", "-")
    )

    value = re.sub(
        r"\s+",
        " ",
        value,
    )

    return value


def _normalise_object_key(
    object_name: str,
) -> str:
    """
    Return the catalogue key used by the image service.
    """

    key = _normalise(
        object_name
    )

    aliases = {

        "m31":
            "andromeda galaxy (m31)",

        "andromeda":
            "andromeda galaxy (m31)",

        "andromeda galaxy":
            "andromeda galaxy (m31)",

        "m42":
            "orion nebula (m42)",

        "orion nebula":
            "orion nebula (m42)",

        "m45":
            "pleiades (m45)",

        "pleiades":
            "pleiades (m45)",

        "pleiades star cluster":
            "pleiades (m45)",

        "alpha lyrae":
            "vega",

        "alpha cygni":
            "deneb",

        "alpha ursae minoris":
            "polaris",

        "alpha orionis":
            "betelgeuse",
    }

    return aliases.get(
        key,
        key,
    )


def _fallback(
    object_name: str,
) -> Optional[Dict[str, Any]]:
    """
    Return a curated celestial fallback for
    a supported object.
    """

    key = _normalise_object_key(
        object_name
    )

    item = FALLBACK_IMAGES.get(
        key
    )

    if not item:
        return None

    return {
        "image_url":
            item["url"],

        "image_title":
            item["title"],

        "image_credit":
            item["credit"],

        "image_source":
            "Wikimedia Commons",

        "image_source_url":
            item["source_url"],

        "image_description":
            (
                "Curated verified astronomical "
                f"image for {object_name}."
            ),
    }


def _contains_any(
    text: str,
    terms: list[str],
) -> bool:
    """
    Return True when any normalised term
    appears in text.
    """

    text = _normalise(
        text
    )

    for term in terms:

        normalised_term = _normalise(
            term
        )

        if not normalised_term:
            continue

        if len(normalised_term) <= 4:

            if re.search(
                rf"\b{re.escape(normalised_term)}\b",
                text,
            ):
                return True

        elif normalised_term in text:
            return True

    return False


def _has_reject_context(
    text: str,
) -> bool:
    """
    Detect obvious non-astronomical
    false-positive contexts.
    """

    return _contains_any(
        text,
        GLOBAL_REJECT_TERMS,
    )


def _has_art_context(
    text: str,
) -> bool:
    """
    Detect concept-art / illustration contexts.
    """

    return _contains_any(
        text,
        ART_REJECT_TERMS,
    )


def _has_indirect_context(
    text: str,
) -> bool:
    """
    Detect images that are likely about an observing
    instrument or indirect context.
    """

    return _contains_any(
        text,
        INDIRECT_CONTEXT_TERMS,
    )


# ============================================================================
# Strict NASA validation
# ============================================================================

def _is_confident_nasa_match(
    key: str,
    title: str,
    description: str,
) -> bool:
    """
    Strictly validate a NASA search result.

    The validation is intentionally conservative.

    A result must:

    1. Mention the requested object.
    2. Avoid obvious false-positive contexts.
    3. Avoid concept-art / illustration contexts.
    4. Meet object-specific astronomy requirements.
    """

    title_n = _normalise(
        title
    )

    description_n = _normalise(
        description
    )

    combined = (
        f"{title_n} "
        f"{description_n}"
    )

    match_terms = OBJECT_MATCH_TERMS.get(
        key,
        [key],
    )

    # ------------------------------------------------------------------------
    # Requested object must appear.
    # ------------------------------------------------------------------------

    if not _contains_any(
        combined,
        match_terms,
    ):
        return False

    # ------------------------------------------------------------------------
    # Reject obvious unrelated contexts.
    # ------------------------------------------------------------------------

    if _has_reject_context(
        combined
    ):
        return False

    # ------------------------------------------------------------------------
    # Reject concept art and synthetic imagery.
    # ------------------------------------------------------------------------

    if _has_art_context(
        combined
    ):
        return False

    # ------------------------------------------------------------------------
    # STAR VALIDATION
    # ------------------------------------------------------------------------

    if key in STRICT_STELLAR_KEYS:

        # The star name must be in the TITLE.
        if not _contains_any(
            title_n,
            match_terms,
        ):
            return False

        # IMPORTANT:
        # The title itself must also contain astronomical context.
        #
        # This prevents titles such as:
        #
        # "Polaris"
        #
        # from being accepted when Polaris refers to an aircraft,
        # vehicle, mission, etc.

        astronomy_title_indicators = [
            "star",
            "stellar",
            "constellation",
            "astronomy",
            "astronomical",
            "alpha",
            "double star",
            "binary star",
            "red supergiant",
        ]

        if not _contains_any(
            title_n,
            astronomy_title_indicators,
        ):
            return False

    # ------------------------------------------------------------------------
    # PLANET VALIDATION
    # ------------------------------------------------------------------------

    if key in PLANET_KEYS:

        # Planet name must appear in title.
        if not _contains_any(
            title_n,
            match_terms,
        ):
            return False

        planet_indicators = [
            "planet",
            "planetary",
            "atmosphere",
            "surface",
            "rings",
        ]

        # Require planetary context in either title or description.
        if not _contains_any(
            combined,
            planet_indicators,
        ):
            return False

    # ------------------------------------------------------------------------
    # VENUS
    # ------------------------------------------------------------------------

    if key == "venus":

        if _contains_any(
            combined,
            [
                "moon and venus",
                "venus and moon",
                "crescent moon",
                "lunar",
            ],
        ):
            return False

    # ------------------------------------------------------------------------
    # JUPITER
    # ------------------------------------------------------------------------

    if key == "jupiter":

        if _contains_any(
            combined,
            [
                "juno spacecraft",
                "juno mission",
                "juno",
            ],
        ):
            return False

    # ------------------------------------------------------------------------
    # SATURN
    # ------------------------------------------------------------------------

    if key == "saturn":

        if _contains_any(
            combined,
            [
                "saturn moons concept",
                "concept of saturn",
                "saturn system concept",
                "cassini mission",
                "cassini spacecraft",
                "cassini",
            ],
        ):
            return False

    # ------------------------------------------------------------------------
    # ANDROMEDA
    # ------------------------------------------------------------------------

    if key == "andromeda galaxy (m31)":

        if not _contains_any(
            combined,
            [
                "galaxy",
                "m31",
                "andromeda galaxy",
            ],
        ):
            return False

    # ------------------------------------------------------------------------
    # ORION NEBULA
    # ------------------------------------------------------------------------

    if key == "orion nebula (m42)":

        if not _contains_any(
            combined,
            [
                "nebula",
                "m42",
                "ngc 1976",
                "orion nebula",
            ],
        ):
            return False

    # ------------------------------------------------------------------------
    # PLEIADES
    # ------------------------------------------------------------------------

    if key == "pleiades (m45)":

        if not _contains_any(
            combined,
            [
                "pleiades",
                "m45",
                "star cluster",
                "open cluster",
                "seven sisters",
            ],
        ):
            return False

    return True


# ============================================================================
# NASA candidate scoring
# ============================================================================

def _score_nasa_candidate(
    key: str,
    title: str,
    description: str,
) -> int:
    """
    Rank a validated NASA candidate.

    Higher score = better direct celestial-object match.

    This ranking is separate from A-MARS scoring.

    It is used ONLY for image selection.
    """

    title_n = _normalise(
        title
    )

    description_n = _normalise(
        description
    )

    combined = (
        f"{title_n} "
        f"{description_n}"
    )

    score = 0

    match_terms = OBJECT_MATCH_TERMS.get(
        key,
        [key],
    )

    direct_terms = DIRECT_OBJECT_TERMS.get(
        key,
        match_terms,
    )

    # Strong title match.
    if _contains_any(
        title_n,
        match_terms,
    ):
        score += 50

    # Direct terms in title.
    for term in direct_terms:

        if _contains_any(
            title_n,
            [term],
        ):
            score += 20

    # Direct terms in description.
    for term in direct_terms:

        if _contains_any(
            description_n,
            [term],
        ):
            score += 5

    # Astronomy terminology.
    if _contains_any(
        title_n,
        [
            "star",
            "planet",
            "planetary",
            "galaxy",
            "nebula",
            "stellar",
            "star cluster",
            "open cluster",
        ],
    ):
        score += 25

    # Object-specific title preference.
    if key in STRICT_STELLAR_KEYS:

        if _contains_any(
            title_n,
            match_terms,
        ):
            score += 30

    if key in PLANET_KEYS:

        if _contains_any(
            title_n,
            [
                key,
                "planet",
                "planetary",
            ],
        ):
            score += 30

    # Clean planetary descriptions.
    if key in PLANET_KEYS:

        if _contains_any(
            combined,
            [
                "planet",
                "planetary",
                "atmosphere",
                "surface",
            ],
        ):
            score += 15

    # Indirect context penalties.
    if _has_indirect_context(
        title_n
    ):
        score -= 35

    if _has_indirect_context(
        description_n
    ):
        score -= 10

    # Saturn preference.
    if key == "saturn":

        if _contains_any(
            title_n,
            [
                "saturn",
                "saturn planet",
                "saturn's rings",
                "saturn rings",
            ],
        ):
            score += 25

        if _contains_any(
            title_n,
            [
                "concept",
                "illustration",
                "artist",
            ],
        ):
            score -= 50

    # Venus preference.
    if key == "venus":

        if _contains_any(
            title_n,
            [
                "venus",
                "venus planet",
            ],
        ):
            score += 25

        if _contains_any(
            title_n,
            [
                "moon",
                "crescent",
            ],
        ):
            score -= 60

    return score


# ============================================================================
# NASA image URL extraction
# ============================================================================

def _extract_nasa_image_link(
    item: Dict[str, Any],
) -> Optional[str]:
    """
    Extract a usable image URL from a NASA API item.
    """

    links = item.get(
        "links"
    ) or []

    # Prefer preview.
    for link in links:

        if not isinstance(
            link,
            dict,
        ):
            continue

        href = str(
            link.get("href")
            or ""
        ).strip()

        rel = _normalise(
            link.get("rel")
        )

        if (
            rel == "preview"
            and href.lower().startswith(
                (
                    "http://",
                    "https://",
                )
            )
        ):
            return href

    # Fallback to any HTTP image URL.
    for link in links:

        if not isinstance(
            link,
            dict,
        ):
            continue

        href = str(
            link.get("href")
            or ""
        ).strip()

        if href.lower().startswith(
            (
                "http://",
                "https://",
            )
        ):
            return href

    return None


# ============================================================================
# Convert NASA item into public payload
# ============================================================================

def _usable_nasa_item(
    item: Dict[str, Any],
    object_name: str,
) -> Optional[Dict[str, Any]]:
    """
    Convert one validated NASA API item
    into our public image payload.
    """

    data_items = item.get(
        "data"
    ) or []

    if (
        not data_items
        or not isinstance(
            data_items[0],
            dict,
        )
    ):
        return None

    metadata = data_items[0]

    title = str(
        metadata.get(
            "title"
        )
        or object_name
    ).strip()

    description = str(
        metadata.get(
            "description"
        )
        or ""
    ).strip()

    image_link = _extract_nasa_image_link(
        item
    )

    if not image_link:
        return None

    nasa_id = str(
        metadata.get(
            "nasa_id"
        )
        or ""
    ).strip()

    if nasa_id:

        source_url = (
            f"{NASA_DETAILS_URL}/"
            f"{quote(nasa_id)}"
        )

    else:

        source_url = (
            "https://images.nasa.gov/"
        )

    return {
        "image_url":
            image_link,

        "image_title":
            title,

        "image_credit":
            "NASA Image and Video Library",

        "image_source":
            "NASA Image and Video Library",

        "image_source_url":
            source_url,

        "image_description":
            description[:700],
    }


# ============================================================================
# Wikimedia Commons exact-file API
# ============================================================================

def _get_commons_exact_image(
    object_name: str,
) -> Optional[Dict[str, Any]]:
    """Resolve a pre-verified Commons file through the API."""

    key = _normalise_object_key(object_name)
    file_title = COMMONS_FILE_TITLES.get(key)

    if not file_title:
        return None

    try:
        response = requests.get(
            COMMONS_API_URL,
            params={
                "action": "query",
                "format": "json",
                "origin": "*",
                "prop": "imageinfo",
                "iiprop": "url|mime",
                "iiurlwidth": COMMONS_THUMB_WIDTH,
                "titles": f"File:{file_title}",
            },
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()

        pages = payload.get("query", {}).get("pages", {})
        for page in pages.values():
            if not isinstance(page, dict) or page.get("missing") is not None:
                continue

            imageinfo = page.get("imageinfo") or []
            if not imageinfo or not isinstance(imageinfo[0], dict):
                continue

            info = imageinfo[0]
            image_url = str(info.get("thumburl") or info.get("url") or "").strip()
            source_url = str(info.get("descriptionurl") or "").strip()
            mime = str(info.get("mime") or "").strip().lower()

            if not image_url.startswith(("http://", "https://")):
                continue
            if mime and not mime.startswith("image/"):
                continue

            return {
                "image_url": image_url,
                "image_title": object_name,
                "image_credit": "Wikimedia Commons",
                "image_source": "Wikimedia Commons API",
                "image_source_url": source_url or f"https://commons.wikimedia.org/wiki/File:{quote(file_title)}",
                "image_description": (
                    f"Verified astronomical image for {object_name} "
                    "resolved through the Wikimedia Commons API."
                ),
            }

    except (requests.RequestException, ValueError, TypeError, KeyError):
        return None

    return None


# ============================================================================
# NASA search
# ============================================================================

def _search_nasa(
    object_name: str,
) -> Optional[Dict[str, Any]]:
    """
    Search NASA for a confident image match.

    Every candidate passes object-specific validation
    first and is then ranked according to direct
    celestial-object relevance.
    """

    key = _normalise_object_key(
        object_name
    )

    queries = OBJECT_SEARCH_TERMS.get(
        key,
        [object_name],
    )

    best_candidate: Optional[
        Tuple[int, Dict[str, Any]]
    ] = None

    for query in queries:

        try:

            response = requests.get(
                NASA_IMAGE_SEARCH_URL,
                params={
                    "q": query,
                    "media_type": "image",
                    "page_size": NASA_PAGE_SIZE,
                },
                headers=REQUEST_HEADERS,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )

            response.raise_for_status()

            payload = response.json()

            collection = (
                payload.get(
                    "collection"
                )
                or {}
            )

            items = (
                collection.get(
                    "items"
                )
                or []
            )

            for item in items:

                if not isinstance(
                    item,
                    dict,
                ):
                    continue

                data_items = (
                    item.get(
                        "data"
                    )
                    or []
                )

                if (
                    not data_items
                    or not isinstance(
                        data_items[0],
                        dict,
                    )
                ):
                    continue

                metadata = data_items[0]

                title = str(
                    metadata.get(
                        "title"
                    )
                    or ""
                )

                description = str(
                    metadata.get(
                        "description"
                    )
                    or ""
                )

                # Strict validation.
                if not _is_confident_nasa_match(
                    key=key,
                    title=title,
                    description=description,
                ):
                    continue

                # Candidate score.
                score = _score_nasa_candidate(
                    key=key,
                    title=title,
                    description=description,
                )

                # Require positive confidence.
                if score < 40:
                    continue

                if (
                    best_candidate is None
                    or score > best_candidate[0]
                ):
                    best_candidate = (
                        score,
                        item,
                    )

        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError,
        ):
            # NASA is an external service.
            #
            # Temporary failure must never
            # break recommendations.

            continue

    if best_candidate is not None:

        _score, item = best_candidate

        result = _usable_nasa_item(
            item,
            object_name,
        )

        if result:
            return result

    return None


# ============================================================================
# Public metadata API
# ============================================================================

def get_object_image(
    object_name: str,
) -> Optional[Dict[str, Any]]:
    """
    Return image metadata for one celestial object.

    Behaviour:

        1. Return cached result if available.
        2. For curated-only stars, use verified image.
        3. Otherwise search NASA.
        4. Use curated fallback if NASA fails.
        5. Return None if unsupported.

    This function does not modify A-MARS scoring.
    """

    key = _normalise_object_key(
        object_name
    )

    if not key:
        return None

    # ------------------------------------------------------------------------
    # Process-memory cache.
    # ------------------------------------------------------------------------

    if key in _CACHE:
        return _CACHE[key]

    # ------------------------------------------------------------------------
    # PRIMARY SOURCE: Wikimedia Commons exact-file API
    # ------------------------------------------------------------------------
    # Each supported object is mapped to one pre-verified astronomical file.
    # This avoids ambiguous keyword matches such as Polaris -> aircraft.

    result = _get_commons_exact_image(
        object_name
    )

    if result is not None:
        _CACHE[key] = result
        return result

    # ------------------------------------------------------------------------
    # CURATED-ONLY STARS
    # ------------------------------------------------------------------------
    # These five stars must never fall through to a generic NASA search.
    # Their names are ambiguous in NASA's broad catalogue, so the verified
    # curated fallback is used if the exact Commons API lookup is unavailable.

    if key in CURATED_ONLY_KEYS:
        result = _fallback(
            object_name
        )

        _CACHE[key] = result

        return result

    # ------------------------------------------------------------------------
    # SECONDARY SOURCE: strict NASA search
    # ------------------------------------------------------------------------

    result = _search_nasa(
        object_name
    )

    # ------------------------------------------------------------------------
    # FINAL SOURCE: curated direct Wikimedia fallback
    # ------------------------------------------------------------------------

    if result is None:
        result = _fallback(
            object_name
        )

    _CACHE[key] = result

    return result


# ============================================================================
# Clear metadata cache
# ============================================================================

def clear_image_cache() -> None:
    """
    Clear the process-local metadata cache.
    """

    _CACHE.clear()


# ============================================================================
# Supported objects
# ============================================================================

def get_supported_image_objects() -> list[str]:
    """
    Return the supported celestial-object catalogue.
    """

    return sorted(
        FALLBACK_IMAGES.keys()
    )


# ============================================================================
# Image-byte memory cache
# ============================================================================

_BYTES_CACHE: Dict[
    str,
    Dict[str, Any]
] = {}


# ============================================================================
# Persistent cache helpers
# ============================================================================

def _cache_key(
    object_name: str,
) -> str:
    """
    Create a stable filesystem-safe cache key.
    """

    key = _normalise_object_key(
        object_name
    )

    return hashlib.sha256(
        key.encode(
            "utf-8"
        )
    ).hexdigest()[:24]


def _cache_paths(
    object_name: str,
) -> tuple[Path, Path]:
    """
    Return image and metadata paths for an object.
    """

    safe_key = _cache_key(
        object_name
    )

    image_path = (
        IMAGE_CACHE_DIR
        / (
            f"{IMAGE_CACHE_VERSION}_"
            f"{safe_key}.img"
        )
    )

    metadata_path = (
        IMAGE_CACHE_DIR
        / (
            f"{IMAGE_CACHE_VERSION}_"
            f"{safe_key}.json"
        )
    )

    return (
        image_path,
        metadata_path,
    )


def _load_disk_image_cache(
    object_name: str,
) -> Optional[
    tuple[bytes, str]
]:
    """
    Load image bytes from persistent disk cache.
    """

    image_path, metadata_path = (
        _cache_paths(
            object_name
        )
    )

    if (
        not image_path.exists()
        or not metadata_path.exists()
    ):
        return None

    try:

        content = image_path.read_bytes()

        metadata = json.loads(
            metadata_path.read_text(
                encoding="utf-8"
            )
        )

        media_type = str(
            metadata.get(
                "media_type"
            )
            or ""
        ).strip().lower()

        if not content:
            return None

        if not media_type.startswith(
            "image/"
        ):
            return None

        return (
            content,
            media_type,
        )

    except (
        OSError,
        ValueError,
        TypeError,
        json.JSONDecodeError,
    ):
        return None


def _save_disk_image_cache(
    object_name: str,
    content: bytes,
    media_type: str,
) -> None:
    """
    Save image bytes and media type to persistent disk cache.
    """

    image_path, metadata_path = (
        _cache_paths(
            object_name
        )
    )

    try:

        image_path.write_bytes(
            content
        )

        metadata_path.write_text(
            json.dumps(
                {
                    "object_name":
                        object_name,

                    "media_type":
                        media_type,

                    "cache_version":
                        IMAGE_CACHE_VERSION,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    except OSError:
        # Disk caching is an optimisation.
        #
        # Failure to write the cache must never
        # break the image endpoint.

        pass


# ============================================================================
# Download selected image
# ============================================================================

def _download_image_bytes(
    image_url: str,
) -> Optional[Dict[str, Any]]:
    """
    Download one selected image URL.

    Returns:

        {
            "content": bytes,
            "media_type": "image/jpeg"
        }

    or None.
    """

    try:

        response = requests.get(
            image_url,
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=True,
        )

        response.raise_for_status()

        content = response.content

        if not content:
            return None

        content_type = (
            response.headers.get(
                "content-type"
            )
            or "image/jpeg"
        ).split(
            ";"
        )[0].strip().lower()

        # Only serve actual image responses.
        if not content_type.startswith(
            "image/"
        ):
            return None

        return {
            "content":
                content,

            "media_type":
                content_type,
        }

    except (
        requests.RequestException,
        ValueError,
        TypeError,
    ):
        return None


# ============================================================================
# IMPORTANT BACKEND PROXY FUNCTION
# ============================================================================

def get_object_image_bytes(
    object_name: str,
) -> Optional[tuple[bytes, str]]:
    """
    Return the selected celestial object's image as:

        (image_bytes, content_type)

    This exact format is required by stargazing.py:

        image_bytes, content_type = (
            get_object_image_bytes(object_name)
        )

    Cache order:

        1. In-memory byte cache
        2. Persistent disk cache
        3. Selected image metadata
        4. External download
        5. Curated fallback download

    This prevents repeated external downloads and fixes
    intermittent image disappearance.

    The function returns EXACTLY two values:

        (bytes, content_type)
    """

    key = _normalise_object_key(
        object_name
    )

    if not key:
        return None

    # ------------------------------------------------------------------------
    # 1. MEMORY CACHE
    # ------------------------------------------------------------------------

    if key in _BYTES_CACHE:

        cached = _BYTES_CACHE[key]

        return (
            cached["content"],
            cached["media_type"],
        )

    # ------------------------------------------------------------------------
    # 2. PERSISTENT DISK CACHE
    # ------------------------------------------------------------------------

    disk_cached = _load_disk_image_cache(
        object_name
    )

    if disk_cached is not None:

        content, media_type = (
            disk_cached
        )

        _BYTES_CACHE[key] = {
            "content":
                content,

            "media_type":
                media_type,
        }

        return (
            content,
            media_type,
        )

    # ------------------------------------------------------------------------
    # 3. GET SELECTED IMAGE METADATA
    # ------------------------------------------------------------------------

    image_info = get_object_image(
        object_name
    )

    if not image_info:
        return None

    image_url = str(
        image_info.get(
            "image_url"
        )
        or ""
    ).strip()

    if not image_url:
        return None

    # ------------------------------------------------------------------------
    # 4. DOWNLOAD SELECTED IMAGE
    # ------------------------------------------------------------------------

    downloaded = _download_image_bytes(
        image_url
    )

    # ------------------------------------------------------------------------
    # 5. IF SELECTED IMAGE FAILS, USE CURATED FALLBACK
    # ------------------------------------------------------------------------

    if downloaded is None:

        fallback_info = _fallback(
            object_name
        )

        fallback_url = (
            str(
                fallback_info.get(
                    "image_url"
                )
                or ""
            ).strip()
            if fallback_info
            else ""
        )

        if (
            fallback_url
            and fallback_url != image_url
        ):

            downloaded = (
                _download_image_bytes(
                    fallback_url
                )
            )

            if downloaded is not None:

                image_info = (
                    fallback_info
                )

    # ------------------------------------------------------------------------
    # 6. NO USABLE IMAGE
    # ------------------------------------------------------------------------

    if downloaded is None:
        return None

    # ------------------------------------------------------------------------
    # 7. EXTRACT IMAGE DATA
    # ------------------------------------------------------------------------

    content = downloaded[
        "content"
    ]

    media_type = downloaded[
        "media_type"
    ]

    # ------------------------------------------------------------------------
    # 8. MEMORY CACHE
    # ------------------------------------------------------------------------

    _BYTES_CACHE[key] = {

        "content":
            content,

        "media_type":
            media_type,
    }

    # ------------------------------------------------------------------------
    # 9. PERSISTENT DISK CACHE
    # ------------------------------------------------------------------------

    _save_disk_image_cache(
        object_name=object_name,
        content=content,
        media_type=media_type,
    )

    # ------------------------------------------------------------------------
    # 10. RETURN EXACTLY TWO VALUES
    # ------------------------------------------------------------------------

    return (
        content,
        media_type,
    )


# ============================================================================
# Clear downloaded image cache
# ============================================================================

def clear_image_bytes_cache() -> None:
    """
    Clear only the process-local byte cache.
    """

    _BYTES_CACHE.clear()


def clear_persistent_image_cache() -> None:
    """
    Delete all persistent celestial image cache files.

    Use this when deliberately forcing all images
    to be downloaded again.
    """

    try:

        for path in IMAGE_CACHE_DIR.iterdir():

            if path.is_file():

                try:
                    path.unlink()
                except OSError:
                    pass

    except OSError:
        pass

    clear_image_bytes_cache()
    clear_image_cache()