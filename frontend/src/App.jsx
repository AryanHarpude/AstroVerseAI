import { useEffect, useMemo, useState } from "react";

import {
  getRecommendations,
  getObservationHistory,
  getHistorySession,
  getSkyfieldMap,
} from "./services/api";

import {
  searchLocation,
  getCurrentLocation,
} from "./services/location";

import "./App.css";


/* ============================================================
   CONSTANTS
   ============================================================ */

const OBJECT_TYPES = [
  "Any",
  "Star",
  "Planet",
  "Star Cluster",
  "Nebula",
  "Galaxy",
];

const EXPERIENCES = [
  "Beginner",
  "Intermediate",
  "Advanced",
];

/* ============================================================
   SELECTED TARGET REAL IMAGE
   Only used for the selected A-MARS target card.
   No recommendation/scoring/timeline logic is changed.
   ============================================================ */
const TARGET_IMAGES = {
  Vega: "https://commons.wikimedia.org/wiki/Special:FilePath/Vega_star.png",
  Saturn: "https://commons.wikimedia.org/wiki/Special:FilePath/Saturn.png",
};

const getTargetImage = (objectName) => {
  const name = String(objectName || "").trim();
  if (TARGET_IMAGES[name]) return TARGET_IMAGES[name];

  const normalized = name.toLowerCase();
  if (normalized.includes("vega")) return TARGET_IMAGES.Vega;
  if (normalized.includes("saturn")) return TARGET_IMAGES.Saturn;

  return null;
};




/* ============================================================
   HISTORY LOCATION HELPERS
   ------------------------------------------------------------
   Older history rows stored coordinates in `location` while newer
   rows may store a city/full location name. Keep the raw coordinates
   for astronomy, but always expose a clean city name in the UI.
   ============================================================ */
const historyLocationCache = new Map();

const isCoordinateLocation = (value) => {
  const text = String(value || "").trim();
  return /^-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?$/.test(text);
};

const isPuneCoordinate = (latitude, longitude) => {
  const lat = Number(latitude);
  const lon = Number(longitude);

  return (
    Number.isFinite(lat) &&
    Number.isFinite(lon) &&
    Math.abs(lat - 18.5204) < 0.02 &&
    Math.abs(lon - 73.8567) < 0.02
  );
};

const cleanCityName = (value) => {
  const text = String(value || "").trim();

  if (!text) return "Current Location";

  if (isCoordinateLocation(text)) return "";

  const firstPart = text
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean)[0];

  return firstPart || text;
};

const resolveHistoryLocationName = async (
  rawLocation,
  latitude,
  longitude
) => {
  const lat = Number(latitude);
  const lon = Number(longitude);

  if (isPuneCoordinate(lat, lon)) {
    return "Pune";
  }

  const cleaned = cleanCityName(rawLocation);

  if (cleaned) {
    return cleaned;
  }

  if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
    return "Current Location";
  }

  const cacheKey = `${lat.toFixed(5)},${lon.toFixed(5)}`;

  if (historyLocationCache.has(cacheKey)) {
    return historyLocationCache.get(cacheKey);
  }

  try {
    const params = new URLSearchParams({
      format: "json",
      lat: String(lat),
      lon: String(lon),
      zoom: "10",
      addressdetails: "1",
    });

    const response = await fetch(
      `https://nominatim.openstreetmap.org/reverse?${params.toString()}`,
      {
        headers: {
          Accept: "application/json",
        },
      }
    );

    if (!response.ok) {
      throw new Error("Reverse geocoding failed.");
    }

    const data = await response.json();
    const address = data?.address || {};

    const city =
      address.city ||
      address.town ||
      address.municipality ||
      address.village ||
      address.suburb ||
      address.county ||
      data?.name ||
      "Current Location";

    const finalName = String(city).trim() || "Current Location";

    historyLocationCache.set(cacheKey, finalName);

    return finalName;
  } catch (error) {
    console.warn(
      "History reverse geocoding failed:",
      error
    );

    const fallback =
      isPuneCoordinate(lat, lon)
        ? "Pune"
        : `Location (${lat.toFixed(4)}, ${lon.toFixed(4)})`;

    historyLocationCache.set(cacheKey, fallback);

    return fallback;
  }
};



/* ============================================================
   OBSERVATION TIMELINE HELPERS
   ============================================================ */

const formatObservationTime = (hourValue) => {

  let hour = Number(hourValue);

  if (!Number.isFinite(hour)) {
    return "—";
  }

  /* Keep the hour on a 0–24+ observation timeline. */
  hour = Math.max(0, hour);

  const normalizedHour = hour % 24;
  const hours = Math.floor(normalizedHour);
  const minutes = Math.round(
    (normalizedHour - hours) * 60
  );

  const safeHours =
    minutes === 60
      ? (hours + 1) % 24
      : hours;

  const safeMinutes =
    minutes === 60
      ? 0
      : minutes;

  const displayHour =
    safeHours === 0
      ? 12
      : safeHours > 12
      ? safeHours - 12
      : safeHours;

  const suffix =
    safeHours >= 12
      ? "PM"
      : "AM";

  return `${displayHour}:${String(
    safeMinutes
  ).padStart(2, "0")} ${suffix}`;
};


const parseObservationHour = (value) => {

  if (!value) {
    return null;
  }

  const text = String(value).trim();

  /* ISO date-time, e.g. 2026-08-25T22:15:00 */
  const isoMatch = text.match(
    /T(\d{1,2}):(\d{2})/
  );

  if (isoMatch) {
    return (
      Number(isoMatch[1]) +
      Number(isoMatch[2]) / 60
    );
  }

  /* 20, 20:30, 8:45 PM, 10:15 PM */
  const timeMatch = text.match(
    /(\d{1,2})(?::(\d{2}))?\s*(AM|PM)?/i
  );

  if (!timeMatch) {
    return null;
  }

  let hour = Number(timeMatch[1]);
  const minutes = Number(timeMatch[2] || 0);
  const meridiem = timeMatch[3]?.toUpperCase();

  if (meridiem === "PM" && hour < 12) {
    hour += 12;
  }

  if (meridiem === "AM" && hour === 12) {
    hour = 0;
  }

  return hour + minutes / 60;
};


const getDurationHours = (startHour, endHour) => {

  const start = Number(startHour);
  let end = Number(endHour);

  if (
    !Number.isFinite(start) ||
    !Number.isFinite(end)
  ) {
    return 0;
  }

  if (end < start) {
    end += 24;
  }

  return Math.max(0, end - start);
};


const formatDuration = (hoursValue) => {

  const hours = Number(hoursValue);

  if (
    !Number.isFinite(hours) ||
    hours <= 0
  ) {
    return "0m";
  }

  const totalMinutes = Math.round(hours * 60);
  const wholeHours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;

  if (wholeHours === 0) {
    return `${minutes}m`;
  }

  if (minutes === 0) {
    return `${wholeHours}h`;
  }

  return `${wholeHours}h ${minutes}m`;
};

/* ============================================================
   LIVE RECOMMENDATION RESPONSE NORMALIZATION
   ------------------------------------------------------------
   The live /recommendations endpoint returns A-MARS component
   scores inside `component_scores`, while the dashboard expects
   the *_score fields used by the history response.

   Only the live-response mapping is handled here. History logic,
   Skyfield logic, and the existing dashboard JSX remain unchanged.
   ============================================================ */

const toNumberOrNull = (...values) => {

  for (const value of values) {

    const number = Number(value);

    if (Number.isFinite(number)) {
      return number;
    }

  }

  return null;
};


const normalizeLiveRecommendation = (
  item,
  index = 0
) => {

  const breakdown =
    item?.score_breakdown ||
    item?.scoreBreakdown ||
    item?.scores ||
    item?.score_details ||
    {};

  const componentScores =
    item?.component_scores ||
    item?.componentScores ||
    {};

  const normalizeScore = (...values) => {

    const value = toNumberOrNull(...values);

    return value === null ? 0 : value;
  };

  let visibilityScore =
    toNumberOrNull(
      componentScores.visibility,
      item?.object_visibility_score,
      item?.visibility_score,
      item?.altitude_score,
      breakdown.visibility,
      breakdown.object_visibility_score,
      breakdown.astronomical_visibility
    );

  /* Keep visibility on the same 0-100 scale as the other A-MARS scores. */
  if (
    visibilityScore !== null &&
    visibilityScore > 0 &&
    visibilityScore <= 1
  ) {
    visibilityScore *= 100;
  }

  return {

    ...item,

    name:
      item?.name ||
      item?.object_name ||
      `Target ${index + 1}`,

    object_type:
      item?.object_type ||
      item?.type ||
      "Unknown",

    time:
      item?.time ||
      item?.best_observation_time ||
      "",

    best_observation_time:
      item?.best_observation_time ||
      item?.time ||
      "",

    weather_score:
      normalizeScore(
        componentScores.weather,
        item?.weather_score,
        breakdown.weather
      ),

    /* Live API -> component_scores.cloud_suitability */
    cloud_suitability_score:
      normalizeScore(
        componentScores.cloud_suitability,
        item?.cloud_suitability_score,
        item?.cloud_score,
        breakdown.cloud_suitability,
        breakdown.cloud
      ),

    light_pollution_score:
      normalizeScore(
        componentScores.light_pollution_suitability,
        componentScores.light_pollution,
        item?.light_pollution_score,
        breakdown.light_pollution
      ),

    /* Live API -> component_scores.moon_suitability */
    moon_suitability_score:
      normalizeScore(
        componentScores.moon_suitability,
        item?.moon_suitability_score,
        item?.moon_score,
        breakdown.moon_suitability,
        breakdown.moon
      ),

    object_visibility_score:
      visibilityScore ?? 0,

    telescope_score:
      normalizeScore(
        componentScores.telescope,
        item?.telescope_score,
        breakdown.telescope
      ),

    preference_score:
      normalizeScore(
        componentScores.preference,
        item?.preference_score,
        breakdown.preference
      ),

    brightness_score:
      normalizeScore(
        componentScores.brightness,
        item?.brightness_score,
        breakdown.brightness
      ),

    moon_illumination:
      toNumberOrNull(
        item?.moon_illumination
      ),

    astro_score:
      normalizeScore(
        item?.astro_score,
        item?.score
      ),

  };
};


const normalizeLiveRecommendationResponse = (data) => {

  const payload =
    data?.data ?? data;

  const environment =
    payload?.environment || {};

  const rawRecommendations =
    Array.isArray(payload?.recommendations)
      ? payload.recommendations
      : Array.isArray(payload)
      ? payload
      : [];

  const liveMoonIllumination =
    toNumberOrNull(
      environment?.moon?.moon_illumination,
      environment?.moon_illumination,
      payload?.moon_illumination
    );

  const recommendations =
    rawRecommendations.map(
      (item, index) => {

        const normalized =
          normalizeLiveRecommendation(
            item,
            index
          );

        return {
          ...normalized,
          moon_illumination:
            normalized.moon_illumination ??
            liveMoonIllumination ??
            0,
        };

      }
    );

  return {
    ...payload,

    environment: {
      ...environment,
      moon_illumination:
        liveMoonIllumination ?? 0,
    },

    recommendations,
  };
};


/* ============================================================
   APP
   ============================================================ */

function App() {

  /* ==========================================================
     AUTHENTICATION
     ========================================================== */

  /*
    loggedIn intentionally starts as false.

    Browser refresh -> Login page
    Sign in         -> Dashboard
    Sign out        -> Login page
  */

  const [loggedIn, setLoggedIn] =
    useState(false);

  const [authMode, setAuthMode] =
    useState("signin");

  const [user, setUser] =
    useState(null);

  const [auth, setAuth] =
    useState({
      fullName: "",
      email: "",
      password: "",
      confirmPassword: "",
    });

  const [authError, setAuthError] =
    useState("");


  /* ==========================================================
     NAVIGATION
     ========================================================== */

  const [page, setPage] =
    useState("dashboard");


  /* ==========================================================
     LOCATION
     ========================================================== */

  const [location, setLocation] =
    useState({
      name: "Pune, Maharashtra, India",
      latitude: 18.5204,
      longitude: 73.8567,
    });

  const [locationQuery, setLocationQuery] =
    useState("Pune");

  const [locationResults, setLocationResults] =
    useState([]);

  const [showLocationResults, setShowLocationResults] =
    useState(false);

  const [searchingLocation, setSearchingLocation] =
    useState(false);


  /* ==========================================================
     OBSERVATION FORM
     ========================================================== */

  const [form, setForm] =
    useState({
      date: "2026-08-25",
      start_hour: 20,
      end_hour: 24,
      top_n: 5,
      preferred_object_type: "Any",
      experience_level: "Beginner",
      telescope_aperture_mm: 130,
      bortle_class: 6,
    });


  /* ==========================================================
     CURRENT RESULTS
     ========================================================== */

  const [results, setResults] =
    useState([]);

  const [responseInfo, setResponseInfo] =
    useState(null);


  /* ==========================================================
     HISTORY
     ========================================================== */

  const [history, setHistory] =
    useState([]);

  const [historyLoading, setHistoryLoading] =
    useState(false);

  const [selectedHistorySession, setSelectedHistorySession] =
    useState(null);


  /* ==========================================================
     UI
     ========================================================== */

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  const [objectSearch, setObjectSearch] =
    useState("");

  const [selectedAiObject, setSelectedAiObject] =
    useState(null);

  const [showFullSkyMap, setShowFullSkyMap] =
    useState(false);


  /* ==========================================================
     SKYFIELD MAP STATE
     ========================================================== */

  const [skyfieldData, setSkyfieldData] =
    useState(null);

  /*
     Immutable request context for the currently displayed Skyfield map.
     This is deliberately separate from `location` and `form` because
     those states are updated asynchronously while a history session is
     being restored. Using this snapshot prevents the Skyfield request
     from accidentally using the previous/current observation.
  */
  const [skyfieldRequest, setSkyfieldRequest] =
    useState(null);

  const [skyfieldLoading, setSkyfieldLoading] =
    useState(false);

  const [skyfieldError, setSkyfieldError] =
    useState("");

/* ==========================================================
   FULL SKY MAP CONTROLS
   ONLY ACTIVE INSIDE FULL SCREEN SKY MAP
   ========================================================== */

const [skyMapZoom, setSkyMapZoom] =
  useState(1);

const [skyMapOffset, setSkyMapOffset] =
  useState({
    x: 0,
    y: 0,
  });

const [skyMapPanMode, setSkyMapPanMode] =
  useState(false);

const [skyMapDragging, setSkyMapDragging] =
  useState(false);

const [skyMapDragStart, setSkyMapDragStart] =
  useState({
    x: 0,
    y: 0,
  });

const [skyMapSearch, setSkyMapSearch] =
  useState("");

const [skyMapSearchResults, setSkyMapSearchResults] =
  useState([]);

const [skyMapHighlightedObject, setSkyMapHighlightedObject] =
  useState(null);

const [skyMapSearchActiveIndex, setSkyMapSearchActiveIndex] =
  useState(-1);


  /* ==========================================================
     DERIVED DATA
     ========================================================== */

  const firstName =
    user?.fullName?.split(" ")[0] ||
    "Stargazer";

  const top =
    results.length > 0
      ? results[0]
      : null;

  /* ==========================================================
     SELECTED OBJECT OBSERVATION TIMELINE
     ========================================================== */

  const selectedObjectTimeline = useMemo(() => {

    const rawStart = Number(form.start_hour);
    const rawEnd = Number(form.end_hour);

    if (
      !Number.isFinite(rawStart) ||
      !Number.isFinite(rawEnd)
    ) {
      return {
        startHour: null,
        endHour: null,
        bestStart: null,
        peakTime: null,
        bestEnd: null,
        totalDuration: 0,
        optimalDuration: 0,
      };
    }

    let normalizedEnd = rawEnd;

    if (normalizedEnd < rawStart) {
      normalizedEnd += 24;
    }

    const normalizeToWindow = (hour) => {
      let value = Number(hour);

      if (!Number.isFinite(value)) {
        return null;
      }

      while (value < rawStart) {
        value += 24;
      }

      return value;
    };

    const selectedRawTime =
      selectedAiObject?.best_observation_time ||
      selectedAiObject?.time;

    const parsedPeak =
      parseObservationHour(selectedRawTime);

    let peakTime =
      parsedPeak === null
        ? null
        : normalizeToWindow(parsedPeak);

    if (
      peakTime !== null &&
      (peakTime < rawStart || peakTime > normalizedEnd)
    ) {
      peakTime = null;
    }

    /*
      A-MARS currently returns the best-scoring observation
      slot for every object. When optional real window fields
      are returned by the backend, use them. Otherwise the
      selected best-scoring hourly slot is displayed as the
      object's one-hour best observation window.
    */
    let bestStart =
      selectedAiObject?.best_window_start != null
        ? parseObservationHour(
            selectedAiObject.best_window_start
          )
        : peakTime;

    let bestEnd =
      selectedAiObject?.best_window_end != null
        ? parseObservationHour(
            selectedAiObject.best_window_end
          )
        : peakTime !== null
        ? peakTime + 1
        : null;

    if (bestStart !== null) {
      bestStart = normalizeToWindow(bestStart);
    }

    if (bestEnd !== null) {
      bestEnd = normalizeToWindow(bestEnd);

      /*
        A backend end time can be midnight or the following day.
        Keep it after the start on the normalized timeline.
      */
      if (
        bestStart !== null &&
        bestEnd < bestStart
      ) {
        bestEnd += 24;
      }
    }

    if (bestStart !== null) {
      bestStart = Math.max(
        rawStart,
        Math.min(normalizedEnd, bestStart)
      );
    }

    if (bestEnd !== null) {
      bestEnd = Math.max(
        rawStart,
        Math.min(normalizedEnd, bestEnd)
      );
    }

    const optimalDuration =
      bestStart !== null &&
      bestEnd !== null &&
      bestEnd >= bestStart
        ? bestEnd - bestStart
        : peakTime !== null
        ? Math.min(1, normalizedEnd - peakTime)
        : 0;

    return {
      startHour: rawStart,
      endHour: normalizedEnd,
      bestStart,
      peakTime,
      bestEnd,
      totalDuration: getDurationHours(
        rawStart,
        normalizedEnd
      ),
      optimalDuration: Math.max(
        0,
        optimalDuration
      ),
    };

  }, [
    form.start_hour,
    form.end_hour,
    selectedAiObject,
  ]);


  /* ==========================================================
     KEEP SELECTED TARGET AFTER RESULT CHANGES
     ========================================================== */

  useEffect(() => {

    if (results.length === 0) {

      setSelectedAiObject(null);

      return;
    }

    setSelectedAiObject(
      (previous) => {

        if (!previous) {
          return results[0];
        }

        const stillExists =
          results.some(
            (item) =>
              item.name === previous.name
          );

        return stillExists
          ? previous
          : results[0];

      }
    );

  }, [results]);


  /* ==========================================================
     LOCK BODY SCROLL WHEN FULL SKY MAP IS OPEN
     ========================================================== */

  useEffect(() => {

    if (!showFullSkyMap) {
      return undefined;
    }

    const handleEscape =
      (event) => {

        if (
          event.key === "Escape"
        ) {
          setShowFullSkyMap(false);
        }

      };

    document.addEventListener(
      "keydown",
      handleEscape
    );

    const previousOverflow =
      document.body.style.overflow;

    document.body.style.overflow =
      "hidden";

    return () => {

      document.removeEventListener(
        "keydown",
        handleEscape
      );

      document.body.style.overflow =
        previousOverflow;

    };

  }, [showFullSkyMap]);


  /* ==========================================================
     NAVIGATION
     ========================================================== */

  const go = (target) => {

    setPage(target);

    setTimeout(() => {

      document
        .getElementById(
          `section-${target}`
        )
        ?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });

    }, 50);

  };


  /* ==========================================================
     AUTH INPUT
     ========================================================== */

  const handleAuthChange = (e) => {

    const {
      name,
      value,
    } = e.target;

    setAuth(
      (previous) => ({
        ...previous,
        [name]: value,
      })
    );

    setAuthError("");

  };


  /* ==========================================================
     LOAD HISTORY
     ========================================================== */

  const loadHistory = async () => {

    try {

      setHistoryLoading(true);

      const data = await getObservationHistory();

      const records = Array.isArray(data) ? data : [];

      /*
        Normalize legacy location values once when history is loaded.
        Old sessions stored `location` as "18.5204,73.8567" while
        newer/older rows can contain "Pune, Maharashtra, India".
        We keep the original location in `location` and add a UI-only
        `display_location` field so astronomy coordinates are untouched.
      */
      const uniqueLocations = new Map();

      records.forEach((item) => {
        const lat = Number(item?.latitude);
        const lon = Number(item?.longitude);
        const raw = String(item?.location || "").trim();

        const key =
          Number.isFinite(lat) && Number.isFinite(lon)
            ? `${lat.toFixed(5)},${lon.toFixed(5)}`
            : raw;

        if (!uniqueLocations.has(key)) {
          uniqueLocations.set(key, {
            raw,
            latitude: lat,
            longitude: lon,
          });
        }
      });

      const resolvedNames = new Map();

      await Promise.all(
        [...uniqueLocations.entries()].map(
          async ([key, value]) => {
            resolvedNames.set(
              key,
              await resolveHistoryLocationName(
                value.raw,
                value.latitude,
                value.longitude
              )
            );
          }
        )
      );

      const normalizedRecords = records.map((item) => {
        const lat = Number(item?.latitude);
        const lon = Number(item?.longitude);
        const raw = String(item?.location || "").trim();

        const key =
          Number.isFinite(lat) && Number.isFinite(lon)
            ? `${lat.toFixed(5)},${lon.toFixed(5)}`
            : raw;

        return {
          ...item,
          display_location:
            resolvedNames.get(key) ||
            cleanCityName(raw) ||
            "Current Location",
        };
      });

      setHistory(normalizedRecords);

    } catch (err) {

      console.error(
        "History loading error:",
        err
      );

    } finally {

      setHistoryLoading(false);

    }

  };


  /* ==========================================================
     LOAD HISTORY AFTER LOGIN
     ========================================================== */

  useEffect(() => {

    if (loggedIn) {
      loadHistory();
    }

  }, [loggedIn]);


  /* ==========================================================
     BACKEND AUTHENTICATION (FastAPI + JWT)
     ========================================================== */

  const authApiRequest = async (path, options = {}) => {
    const baseUrl =
      import.meta.env.VITE_API_URL?.replace(/\/$/, "") ||
      "http://127.0.0.1:8000";

    const response = await fetch(`${baseUrl}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });

    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = payload?.detail;
      const message = Array.isArray(detail)
        ? detail.map((item) => item.msg).join(", ")
        : typeof detail === "string"
        ? detail
        : "Authentication request failed.";
      throw new Error(message);
    }
    return payload;
  };

  const finishLogin = (tokenPayload, profile = {}) => {
    const token = tokenPayload?.access_token;
    if (!token) throw new Error("The server did not return an access token.");

    const safeUser = {
      id: profile.id ?? profile.user_id ?? null,
      fullName: profile.full_name || profile.fullName || auth.fullName || "Stargazer",
      email: profile.email || auth.email.trim().toLowerCase(),
    };

    localStorage.setItem("astroverse_access_token", token);
    localStorage.setItem("astroverse_current_user", JSON.stringify(safeUser));
    setUser(safeUser);
    setLoggedIn(true);
    setAuthError("");
    setAuth({ fullName: "", email: "", password: "", confirmPassword: "" });
    setPage("dashboard");
  };

  const signIn = async (e) => {
    e.preventDefault();
    setAuthError("");

    try {
      const tokenPayload = await authApiRequest("/users/login", {
        method: "POST",
        body: JSON.stringify({
          email: auth.email.trim().toLowerCase(),
          password: auth.password,
        }),
      });
      finishLogin(tokenPayload, tokenPayload.user || {});
    } catch (err) {
      setAuthError(err.message || "Unable to sign in. Check your credentials.");
    }
  };

  const register = async (e) => {
    e.preventDefault();
    setAuthError("");

    const fullName = auth.fullName.trim();
    const email = auth.email.trim().toLowerCase();

    if (!fullName || !email || !auth.password || !auth.confirmPassword) {
      setAuthError("Please fill in all required fields.");
      return;
    }
    if (auth.password.length < 8) {
      setAuthError("Password must contain at least 8 characters.");
      return;
    }
    if (auth.password.length > 72) {
      setAuthError("Password must contain no more than 72 characters.");
      return;
    }
    if (auth.password !== auth.confirmPassword) {
      setAuthError("Passwords do not match.");
      return;
    }

    try {
      const createdUser = await authApiRequest("/users/", {
  method: "POST",
  body: JSON.stringify({
    full_name: fullName,
    email,
    password: auth.password,
    location: location.name || "Pune, Maharashtra, India",
  }),
});

      // Register first, then obtain the JWT using the same credentials.
      const tokenPayload = await authApiRequest("/users/login", {
        method: "POST",
        body: JSON.stringify({ email, password: auth.password }),
      });
      finishLogin(tokenPayload, createdUser || {});
    } catch (err) {
      setAuthError(err.message || "Unable to create your account.");
    }
  };

  /* ==========================================================
     SIGN OUT
     ========================================================== */

  const signOut = () => {
    localStorage.removeItem("astroverse_access_token");
    localStorage.removeItem("astroverse_current_user");

    setLoggedIn(false);
    setUser(null);
    setAuthMode("signin");
    setHistory([]);
    setResults([]);
    setResponseInfo(null);
    setSelectedHistorySession(null);
    setSelectedAiObject(null);
    setObjectSearch("");
    setError("");
    setSkyfieldData(null);
    setSkyfieldRequest(null);
    setSkyfieldError("");
    setShowFullSkyMap(false);
    resetSkyMapView();
  };


  /* ==========================================================
     LOCATION SEARCH
     ========================================================== */

  useEffect(() => {

    if (!loggedIn) {
      return;
    }

    const timer =
      setTimeout(
        async () => {

          const query =
            locationQuery.trim();

          if (
            query.length < 2 ||
            query ===
              location.name.split(",")[0]
          ) {
            return;
          }

          try {

            setSearchingLocation(true);

            const searchedResults =
              await searchLocation(
                query
              );

            setLocationResults(
              Array.isArray(
                searchedResults
              )
                ? searchedResults
                : []
            );

            setShowLocationResults(
              true
            );

          } catch (err) {

            console.error(
              "Location search error:",
              err
            );

            setLocationResults([]);

          } finally {

            setSearchingLocation(
              false
            );

          }

        },
        450
      );

    return () =>
      clearTimeout(timer);

  }, [
    locationQuery,
    location.name,
    loggedIn,
  ]);


  /* ==========================================================
     SELECT LOCATION
     ========================================================== */

  const selectLocation = (
    selectedLocation
  ) => {

    setLocation({

      name:
        selectedLocation.name,

      latitude:
        Number(
          selectedLocation.latitude
        ),

      longitude:
        Number(
          selectedLocation.longitude
        ),

    });

    setLocationQuery(
      selectedLocation.name
        .split(",")[0]
    );

    setShowLocationResults(
      false
    );

    setSkyfieldData(null);

    setSkyfieldRequest(null);

    setSkyfieldError("");

  };


  /* ==========================================================
     CURRENT LOCATION
     ========================================================== */

  const handleCurrentLocation =
    async () => {

      try {

        setError("");

        const coordinates =
          await getCurrentLocation();

        setLocation({

          name:
            "Current Location",

          latitude:
            Number(
              coordinates.latitude
            ),

          longitude:
            Number(
              coordinates.longitude
            ),

        });

        setLocationQuery(
          "Current Location"
        );

        setShowLocationResults(
          false
        );

        setSkyfieldData(null);

        setSkyfieldError("");

      } catch (err) {

        console.error(
          "Current location error:",
          err
        );

        setError(
          "Unable to access your current location. Please allow location permission."
        );

      }

    };


  /* ==========================================================
     GROUP HISTORY BY SESSION
     ========================================================== */

  const groupedHistory =
    useMemo(() => {

      const groups = history.reduce(
        (accumulator, item) => {

          const key =
            item.session_id ||
            `legacy-${item.id}`;

          if (!accumulator[key]) {
            accumulator[key] = {
              session_id:
                item.session_id || null,
              location:
                item.display_location ||
                cleanCityName(item.location) ||
                "Current Location",
              latitude: item.latitude,
              longitude: item.longitude,
              date: item.date,
              observation_window:
                item.observation_window,
              preferred_object_type:
                item.preferred_object_type,
              experience_level:
                item.experience_level,
              telescope_aperture_mm:
                item.telescope_aperture_mm,
              bortle_class:
                item.bortle_class,
              created_at: item.created_at,
              moon_illumination:
                item.moon_illumination,
              recommendations: [],
            };
          }

          const group = accumulator[key];

          group.recommendations.push(item);

          /*
            Use the first non-empty value found across ALL rows of the
            session. This is important for legacy Pune sessions where
            one row may have incomplete metadata.
          */
          group.location =
            group.location ||
            item.display_location ||
            cleanCityName(item.location) ||
            "Current Location";

          if (
            !Number.isFinite(Number(group.latitude)) &&
            Number.isFinite(Number(item.latitude))
          ) {
            group.latitude = item.latitude;
          }

          if (
            !Number.isFinite(Number(group.longitude)) &&
            Number.isFinite(Number(item.longitude))
          ) {
            group.longitude = item.longitude;
          }

          group.date = group.date || item.date;
          group.observation_window =
            group.observation_window ||
            item.observation_window;
          group.preferred_object_type =
            group.preferred_object_type ||
            item.preferred_object_type;
          group.experience_level =
            group.experience_level ||
            item.experience_level;
          group.telescope_aperture_mm =
            group.telescope_aperture_mm ??
            item.telescope_aperture_mm;
          group.bortle_class =
            group.bortle_class ??
            item.bortle_class;
          group.created_at =
            group.created_at || item.created_at;
          group.moon_illumination =
            group.moon_illumination ??
            item.moon_illumination;

          return accumulator;
        },
        {}
      );

      return Object.values(groups)
        .map((session) => ({
          ...session,
          recommendations: [...session.recommendations].sort(
            (a, b) =>
              Number(b.astro_score || 0) -
              Number(a.astro_score || 0)
          ),
        }))
        .sort((a, b) => {
          const dateA = new Date(
            a.created_at || 0
          ).getTime();

          const dateB = new Date(
            b.created_at || 0
          ).getTime();

          return dateB - dateA;
        });

    }, [history]);


  /* ==========================================================
     OPEN HISTORY SESSION
     ========================================================== */

  const openHistorySession =
    async (
      session
    ) => {

      if (!session) {
        return;
      }

      try {

        setHistoryLoading(
          true
        );

        setError("");

        let sessionRecords =
          [];

        if (
          session.session_id
        ) {

          const historyResponse =
            await getHistorySession(
              session.session_id
            );

          /*
             The history endpoint may return either:
               1. an array of recommendation rows, or
               2. an object containing the rows under
                  `recommendations` (sometimes nested under `data`).

             Normalize all supported response shapes here so the UI
             does not incorrectly report that a valid session has no
             recommendation data.
          */
          if (
            Array.isArray(historyResponse)
          ) {

            sessionRecords =
              historyResponse;

          } else if (
            Array.isArray(
              historyResponse?.recommendations
            )
          ) {

            sessionRecords =
              historyResponse.recommendations;

          } else if (
            Array.isArray(
              historyResponse?.data?.recommendations
            )
          ) {

            sessionRecords =
              historyResponse.data.recommendations;

          } else if (
            Array.isArray(
              historyResponse?.data
            )
          ) {

            sessionRecords =
              historyResponse.data;

          }

        } else {

          sessionRecords =
            Array.isArray(
              session.recommendations
            )
              ? session.recommendations
              : [];

        }

        /*
          Legacy sessions can occasionally return an empty/partial API
          response even though the already-loaded /history response has
          all recommendation rows. Never lose those rows.
        */
        if (
          (!Array.isArray(sessionRecords) ||
            sessionRecords.length === 0) &&
          Array.isArray(session.recommendations) &&
          session.recommendations.length > 0
        ) {
          sessionRecords = [
            ...session.recommendations,
          ];
        }

        if (
          !Array.isArray(
            sessionRecords
          ) ||
          sessionRecords.length ===
            0
        ) {

          throw new Error(
            "No recommendation data found for this observation session."
          );

        }

        const sortedRecords =
          [...sessionRecords].sort(
            (a, b) =>
              Number(
                b.astro_score || 0
              ) -
              Number(
                a.astro_score || 0
              )
          );


        const sessionRecommendations =
          sortedRecords.map(
            (item) => ({

              name:
                item.object_name ||
                item.name ||
                "Unknown",

              object_type:
                item.object_type ||
                "Unknown",

              time:
                item.best_observation_time ||
                item.time ||
                "",

              best_observation_time:
                item.best_observation_time ||
                item.time ||
                "",

              altitude:
                Number(
                  item.altitude || 0
                ),

              azimuth:
                Number(
                  item.azimuth || 0
                ),

              magnitude:
                Number(
                  item.magnitude || 0
                ),

              cloud_cover:
                Number(
                  item.cloud_cover || 0
                ),

              humidity:
                Number(
                  item.humidity || 0
                ),

              visibility_km:
                Number(
                  item.visibility_km || 0
                ),

              moon_illumination:
                Number(
                  item.moon_illumination || 0
                ),

              bortle_class:
                Number(
                  item.bortle_class || 0
                ),

              weather_score:
                Number(
                  item.weather_score || 0
                ),

              cloud_suitability_score:
                Number(
                  item.cloud_suitability_score || 0
                ),

              light_pollution_score:
                Number(
                  item.light_pollution_score || 0
                ),

              moon_suitability_score:
                Number(
                  item.moon_suitability_score || 0
                ),

              object_visibility_score:
                Number(
                  item.object_visibility_score || 0
                ),

              telescope_score:
                Number(
                  item.telescope_score || 0
                ),

              preference_score:
                Number(
                  item.preference_score || 0
                ),

              brightness_score:
                Number(
                  item.brightness_score || 0
                ),

              astro_score:
                Number(
                  item.astro_score || 0
                ),

              recommendation:
                item.recommendation ||
                "Unknown",

              explanation:
                item.explanation ||
                "",

            })
          );


        const firstRecord =
          sortedRecords[0];

        const moonIllumination =
          Number(
            firstRecord?.moon_illumination
          ) || 0;


        const historicalResponse = {

          project:
            "AstroVerse AI",

          session_id:
            session.session_id ||
            firstRecord?.session_id ||
            null,

          location:
            session.location ||
            session.display_location ||
            firstRecord?.display_location ||
            cleanCityName(firstRecord?.location) ||
            "Current Location",

          raw_location:
            firstRecord?.location ||
            session.location ||
            "Current Location",

          latitude:
            Number(
              session.latitude ??
              firstRecord?.latitude
            ) || 0,

          longitude:
            Number(
              session.longitude ??
              firstRecord?.longitude
            ) || 0,

          date:
            session.date ||
            firstRecord?.date ||
            "",

          observation_window:
            session.observation_window ||
            firstRecord?.observation_window ||
            "",

          recommendation_count:
            sessionRecommendations.length,

          user_profile: {

            preferred_object_type:
              session.preferred_object_type ||
              firstRecord?.preferred_object_type ||
              "Any",

            experience_level:
              session.experience_level ||
              firstRecord?.experience_level ||
              "Beginner",

            telescope_aperture_mm:
              Number(
                session.telescope_aperture_mm ??
                firstRecord?.telescope_aperture_mm
              ) || 0,

            bortle_class:
              Number(
                session.bortle_class ??
                firstRecord?.bortle_class
              ) || 0,

          },

          environment: {

            moon_illumination:
              moonIllumination,

          },

          recommendations:
            sessionRecommendations,

        };


        setSelectedHistorySession({

          ...session,

          location:
            historicalResponse.location,

          display_location:
            historicalResponse.location,

          raw_location:
            historicalResponse.raw_location,

          latitude:
            historicalResponse.latitude,

          longitude:
            historicalResponse.longitude,

          date:
            historicalResponse.date,

          recommendations:
            sortedRecords,

        });

        setResults(
          sessionRecommendations
        );

        setSelectedAiObject(
          sessionRecommendations[0] ||
          null
        );

        setResponseInfo(
          historicalResponse
        );


        setLocation({

          name:
            historicalResponse.location,

          latitude:
            historicalResponse.latitude,

          longitude:
            historicalResponse.longitude,

        });

        setLocationQuery(
          historicalResponse.location ===
          "Current Location"
            ? "Current Location"
            : historicalResponse.location
                .split(",")[0]
        );


        const historyStartHour =
          parseObservationHour(
            historicalResponse.observation_window
          );

        setForm(
          (previous) => ({

            ...previous,

            date:
              historicalResponse.date ||
              previous.date,

            start_hour:
              historyStartHour !== null
                ? Math.floor(historyStartHour)
                : previous.start_hour,

            end_hour:
              (() => {
                const match = String(
                  historicalResponse.observation_window ||
                  ""
                ).match(/-(\d{1,2})(?::\d{2})?/);

                return match
                  ? Number(match[1])
                  : previous.end_hour;
              })(),

            preferred_object_type:
              historicalResponse
                .user_profile
                .preferred_object_type ||
              previous.preferred_object_type,

            experience_level:
              historicalResponse
                .user_profile
                .experience_level ||
              previous.experience_level,

            telescope_aperture_mm:
              historicalResponse
                .user_profile
                .telescope_aperture_mm ||
              previous.telescope_aperture_mm,

            bortle_class:
              historicalResponse
                .user_profile
                .bortle_class ||
              previous.bortle_class,

          })
        );


        /*
          IMPORTANT: capture the historical observation BEFORE React
          finishes updating location/form state. Skyfield must use this
          exact session snapshot, never the previous observation.
        */
        const resolvedHistoryHour =
          historyStartHour !== null
            ? historyStartHour
            : parseObservationHour(
                firstRecord?.best_observation_time ||
                firstRecord?.time
              );

        setSkyfieldRequest({

          session_id:
            historicalResponse.session_id ||
            session.session_id ||
            firstRecord?.session_id ||
            null,

          date:
            historicalResponse.date,

          latitude:
            Number(historicalResponse.latitude),

          longitude:
            Number(historicalResponse.longitude),

          hour:
            resolvedHistoryHour !== null &&
            Number.isFinite(Number(resolvedHistoryHour))
              ? Number(resolvedHistoryHour)
              : Number(historicalResponse.user_profile?.start_hour ?? 20),

          timezone_offset_hours:
            5.5,

        });

        setSkyfieldData(null);

        setSkyfieldError("");

        resetSkyMapView();

        setObjectSearch("");

        setPage("dashboard");

        setTimeout(() => {

          window.scrollTo({
            top: 0,
            behavior: "smooth",
          });

        }, 50);

      } catch (err) {

        console.error(
          "History session loading error:",
          err
        );

        setError(
          err?.message ||
          "Unable to load this observation session."
        );

      } finally {

        setHistoryLoading(
          false
        );

      }

    };


  /* ==========================================================
     GENERATE RECOMMENDATIONS
     ========================================================== */

  const submit = async (e) => {

    e.preventDefault();

    setLoading(true);

    setError("");

    setResults([]);

    setResponseInfo(null);

    setSelectedHistorySession(
      null
    );

    setSelectedAiObject(null);

    setSkyfieldData(null);

    setSkyfieldRequest(null);

    setSkyfieldError("");

    resetSkyMapView();

    try {

      if (
        !Number.isFinite(
          Number(location.latitude)
        ) ||
        !Number.isFinite(
          Number(location.longitude)
        )
      ) {

        throw new Error(
          "Please select a valid observation location."
        );

      }

      if (
        form.start_hour >=
        form.end_hour
      ) {

        throw new Error(
          "End hour must be later than start hour."
        );

      }

      if (
        !Number.isFinite(
          Number(form.telescope_aperture_mm)
        ) ||
        Number(form.telescope_aperture_mm) <= 0
      ) {

        throw new Error(
          "Telescope aperture must be greater than 0 mm."
        );

      }

      if (
        form.bortle_class < 1 ||
        form.bortle_class > 9
      ) {

        throw new Error(
          "Bortle class must be between 1 and 9."
        );

      }


      const requestData = {

        location:
          location.name,

        latitude:
          Number(
            location.latitude
          ),

        longitude:
          Number(
            location.longitude
          ),

        date:
          form.date,

        start_hour:
          Number(
            form.start_hour
          ),

        end_hour:
          Number(
            form.end_hour
          ),

        top_n:
          Number(
            form.top_n
          ),

        preferred_object_type:
          form.preferred_object_type,

        experience_level:
          form.experience_level,

        telescope_aperture_mm:
          Number(
            form.telescope_aperture_mm
          ),

        bortle_class:
          Number(
            form.bortle_class
          ),

      };


      console.log(
        "Sending A-MARS request:",
        requestData
      );

      /*
        Snapshot the exact new-observation context. The Skyfield map uses
        this snapshot rather than mutable location/form state.
      */
      setSkyfieldRequest({

        session_id: null,

        date:
          requestData.date,

        latitude:
          requestData.latitude,

        longitude:
          requestData.longitude,

        hour:
          requestData.start_hour,

        timezone_offset_hours:
          5.5,

      });


      const data =
        await getRecommendations(
          requestData
        );


      console.log(
        "A-MARS response:",
        data
      );


      const normalizedResponse =
        normalizeLiveRecommendationResponse(
          data
        );

      setResponseInfo(
        normalizedResponse
      );

      const newRecommendations =
        normalizedResponse.recommendations ||
        [];


      setResults(
        newRecommendations
      );

      setSelectedAiObject(
        newRecommendations[0] ||
        null
      );

      /*
        Keep the real Skyfield map aligned with the selected A-MARS
        recommendation. The recommendation engine evaluates every hour in
        the requested window and returns the best-scoring hour for each
        object. The map should therefore use that selected best time rather
        than always using the planner start hour.
      */
      const selectedRecommendationHour =
        parseObservationHour(
          newRecommendations[0]?.best_observation_time ||
          newRecommendations[0]?.time
        );

      setSkyfieldRequest((previous) => ({
        ...previous,
        hour:
          selectedRecommendationHour !== null
            ? selectedRecommendationHour
            : requestData.start_hour,
      }));

      setSelectedHistorySession(
        null
      );

      await loadHistory();

      go(
        "recommendations"
      );

    } catch (err) {

      console.error(
        "Recommendation generation error:",
        err
      );

      setError(
        err?.message ||
        "Failed to generate recommendations. Please try again."
      );

    } finally {

      setLoading(false);

    }

  };


  /* ==========================================================
     SKY POSITION
     ========================================================== */

  /*
    Altitude:

      0°  -> horizon
      90° -> center / zenith

    Azimuth:

      0°   -> North
      90°  -> East
      180° -> South
      270° -> West
  */

  const skyPos = (
    altitude,
    azimuth,
    center = 150,
    maxRadius = 120
  ) => {

    const safeAltitude =
      Math.max(
        0,
        Math.min(
          90,
          Number(altitude) || 0
        )
      );

    const safeAzimuth =
      (
        (
          Number(azimuth) || 0
        ) %
          360 +
        360
      ) % 360;

    const radius =
      maxRadius *
      (
        1 -
        safeAltitude /
          90
      );

    const radians =
      (
        safeAzimuth *
        Math.PI
      ) / 180;

    return {

      x:
        center +
        radius *
        Math.sin(
          radians
        ),

      y:
        center -
        radius *
        Math.cos(
          radians
        ),

    };

  };


  /* ==========================================================
     OBJECT SEARCH
     ========================================================== */

  const searchItems =
    useMemo(() => {

      const query =
        objectSearch
          .trim()
          .toLowerCase();

      if (!query) {
        return [];
      }

      const items = [

        ...results.map(
          (item) => ({

            name:
              item.name ||
              item.object_name ||
              "",

            type:
              item.object_type ||
              "Celestial Object",

            score:
              item.astro_score,

          })
        ),

        ...history.map(
          (item) => ({

            name:
              item.object_name ||
              item.name ||
              "",

            type:
              item.object_type ||
              "Celestial Object",

            score:
              item.astro_score,

          })
        ),

      ];


      const seen =
        new Set();


      return items
        .filter(
          (item) =>
            item.name &&
            (
              item.name
                .toLowerCase()
                .includes(query) ||
              item.type
                .toLowerCase()
                .includes(query)
            )
        )
        .filter(
          (item) => {

            const key =
              `${item.name}-${item.type}`;

            if (
              seen.has(key)
            ) {
              return false;
            }

            seen.add(key);

            return true;

          }
        )
        .slice(
          0,
          8
        );

    }, [
      objectSearch,
      results,
      history,
    ]);


  /* ==========================================================
     FULL SKY MAP A-MARS OBJECTS
     ========================================================== */

  const fullSkyMapObjects =
    useMemo(() => {

      if (
        Array.isArray(results) &&
        results.length > 0
      ) {

        return results;

      }


      if (
        Array.isArray(
          selectedHistorySession?.recommendations
        ) &&
        selectedHistorySession
          .recommendations
          .length > 0
      ) {

        return selectedHistorySession
          .recommendations
          .map(
            (item) => ({

              name:
                item.object_name ||
                item.name ||
                "Unknown",

              object_type:
                item.object_type ||
                "Unknown",

              altitude:
                Number(
                  item.altitude || 0
                ),

              azimuth:
                Number(
                  item.azimuth || 0
                ),

              magnitude:
                Number(
                  item.magnitude || 0
                ),

              astro_score:
                Number(
                  item.astro_score || 0
                ),

              best_observation_time:
                item.best_observation_time ||
                item.time ||
                "",

            })
          );

      }


      return [];

    }, [
      results,
      selectedHistorySession,
    ]);


  /* ==========================================================
     SKYFIELD MAP FETCH
     ========================================================== */

  const fetchSkyfieldMap =
    async () => {

      const request = skyfieldRequest;

      if (!request) {
        setSkyfieldData(null);
        return null;
      }

      /*
        Copy primitives locally. This prevents a later history click or
        form update from changing the request while the async call is in
        flight.
      */
      const requestDate =
        String(request.date || "").trim();

      const requestLatitude =
        Number(request.latitude);

      const requestLongitude =
        Number(request.longitude);

      const requestHour =
        Number(request.hour);

      if (
        !requestDate ||
        !Number.isFinite(requestLatitude) ||
        !Number.isFinite(requestLongitude) ||
        !Number.isFinite(requestHour)
      ) {
        setSkyfieldError(
          "Historical Skyfield context is incomplete for this observation session."
        );
        setSkyfieldData(null);
        return null;
      }

      try {

        setSkyfieldLoading(true);
        setSkyfieldError("");

        console.log(
          "Requesting REAL Skyfield data for exact observation:",
          {
            session_id: request.session_id,
            date: requestDate,
            latitude: requestLatitude,
            longitude: requestLongitude,
            hour: requestHour,
            timezone_offset_hours: 5.5,
          }
        );

        const data =
          await getSkyfieldMap({

            latitude:
              requestLatitude,

            longitude:
              requestLongitude,

            date:
              requestDate,

            hour:
              requestHour,

            timezone_offset_hours:
              5.5,

          });

        if (
          !data ||
          !Array.isArray(data.stars)
        ) {
          throw new Error(
            "Skyfield returned an invalid map response."
          );
        }

        /*
          Keep the request context in the displayed payload as well. This
          makes the information panel describe exactly what was requested,
          even if the backend response does not echo every input field.
        */
        const safeData = {
          ...data,
          date:
            data.date ||
            requestDate,
          latitude:
            Number.isFinite(Number(data.latitude))
              ? Number(data.latitude)
              : requestLatitude,
          longitude:
            Number.isFinite(Number(data.longitude))
              ? Number(data.longitude)
              : requestLongitude,
          request_date:
            requestDate,
          request_hour:
            requestHour,
          request_latitude:
            requestLatitude,
          request_longitude:
            requestLongitude,
          request_session_id:
            request.session_id ||
            null,
        };

        console.log(
          "REAL SKYFIELD DATA:",
          safeData
        );

        setSkyfieldData(safeData);

        return safeData;

      } catch (err) {

        console.error(
          "Skyfield map request error:",
          err
        );

        setSkyfieldError(
          err?.message ||
          "Unable to load real Skyfield map data."
        );

        setSkyfieldData(null);

        return null;

      } finally {

        setSkyfieldLoading(false);

      }

    };


  /* ==========================================================
     LOAD SKYFIELD WHEN FULL MAP OPENS
     ========================================================== */

  useEffect(() => {

    if (
      !showFullSkyMap ||
      !loggedIn ||
      !skyfieldRequest
    ) {
      return;
    }

    fetchSkyfieldMap();

    // eslint-disable-next-line react-hooks/exhaustive-deps

  }, [
    showFullSkyMap,
    loggedIn,
    skyfieldRequest,
  ]);


  /* ==========================================================
     SKYFIELD STAR POSITIONS
     ========================================================== */

  const skyfieldStarPositions =
    useMemo(() => {

      if (
        !Array.isArray(
          skyfieldData?.stars
        )
      ) {
        return {};
      }


      return skyfieldData.stars.reduce(
        (
          accumulator,
          star
        ) => {

          accumulator[
            star.name
          ] = skyPos(
            star.altitude,
            star.azimuth,
            300,
            245
          );

          return accumulator;

        },
        {}
      );

    }, [
      skyfieldData,
    ]);


  /* ==========================================================
     CONSTELLATION LABEL POSITIONS
     ========================================================== */

  const constellationLabelPositions =
    useMemo(() => {

      if (
        !Array.isArray(
          skyfieldData?.constellation_lines
        )
      ) {

        return [];

      }


      const grouped =
        {};


      skyfieldData.constellation_lines
        .forEach(
          (line) => {

            if (
              !grouped[
                line.constellation
              ]
            ) {

              grouped[
                line.constellation
              ] = [];

            }


            const from =
              skyfieldStarPositions[
                line.from
              ];

            const to =
              skyfieldStarPositions[
                line.to
              ];


            if (from) {
              grouped[
                line.constellation
              ].push(from);
            }

            if (to) {
              grouped[
                line.constellation
              ].push(to);
            }

          }
        );


      return Object.entries(
        grouped
      )
        .map(
          ([
            constellation,
            positions,
          ]) => {

            if (
              positions.length === 0
            ) {
              return null;
            }


            const averageX =
              positions.reduce(
                (
                  total,
                  point
                ) =>
                  total +
                  point.x,
                0
              ) /
              positions.length;


            const averageY =
              positions.reduce(
                (
                  total,
                  point
                ) =>
                  total +
                  point.y,
                0
              ) /
              positions.length;


            return {

              constellation,

              x:
                averageX,

              y:
                averageY,

            };

          }
        )
        .filter(Boolean);

    }, [
      skyfieldData,
      skyfieldStarPositions,
    ]);


  /* ==========================================================
     RECOMMENDED OBJECT CHECK
     ========================================================== */

  const isRecommendedObject =
    (starName) => {

      return fullSkyMapObjects.some(
        (object) =>
          object.name ===
          starName
      );

    };


  /* ==========================================================
     FULL SKY MAP RESET VIEW
     ========================================================== */

  const resetSkyMapView = () => {

    setSkyMapZoom(1);

    setSkyMapOffset({
      x: 0,
      y: 0,
    });

    setSkyMapPanMode(false);

    setSkyMapDragging(false);

    setSkyMapDragStart({
      x: 0,
      y: 0,
    });

    setSkyMapHighlightedObject(
      null
    );

  };


  /* ==========================================================
     FULL SKY MAP ZOOM IN
     ========================================================== */

  const zoomSkyMapIn = () => {

    setSkyMapZoom(
      (previous) =>
        Math.min(
          3,
          Number(
            (
              previous +
              0.2
            ).toFixed(2)
          )
        )
    );

  };


  /* ==========================================================
     FULL SKY MAP ZOOM OUT
     ========================================================== */

  const zoomSkyMapOut = () => {

    setSkyMapZoom(
      (previous) =>
        Math.max(
          0.7,
          Number(
            (
              previous -
              0.2
            ).toFixed(2)
          )
        )
    );

  };


  /* ==========================================================
     FULL SKY MAP WHEEL
     ========================================================== */

  const handleSkyMapWheel =
    (event) => {

      event.preventDefault();

      const amount =
        event.deltaY < 0
          ? 0.15
          : -0.15;

      setSkyMapZoom(
        (previous) =>
          Math.max(
            0.7,
            Math.min(
              3,
              Number(
                (
                  previous +
                  amount
                ).toFixed(2)
              )
            )
          )
      );

    };


  /* ==========================================================
     FULL SKY MAP START PAN
     ========================================================== */

  const handleSkyMapPointerDown =
    (event) => {

      if (!skyMapPanMode) {
        return;
      }

      if (
        event.target
          ?.closest?.(
            ".full-sky-object-group"
          )
      ) {
        return;
      }

      event.preventDefault();

      setSkyMapDragging(true);

      setSkyMapDragStart({

        x:
          event.clientX -
          skyMapOffset.x,

        y:
          event.clientY -
          skyMapOffset.y,

      });

      try {
        event.currentTarget.setPointerCapture(
          event.pointerId
        );
      } catch {
        // Pointer capture is optional.
      }

    };


  /* ==========================================================
     FULL SKY MAP MOVE
     ========================================================== */

  const handleSkyMapPointerMove =
    (event) => {

      if (
        !skyMapPanMode ||
        !skyMapDragging
      ) {
        return;
      }

      event.preventDefault();

      setSkyMapOffset({

        x:
          event.clientX -
          skyMapDragStart.x,

        y:
          event.clientY -
          skyMapDragStart.y,

      });

    };


  /* ==========================================================
     FULL SKY MAP END PAN
     ========================================================== */

  const handleSkyMapPointerUp =
    (event) => {

      setSkyMapDragging(false);

      try {
        event.currentTarget.releasePointerCapture(
          event.pointerId
        );
      } catch {
        // Pointer capture may already be released.
      }

    };

/* ==========================================================
   FULL SKY MAP SEARCH
   ========================================================== */

useEffect(() => {

  const query =
    skyMapSearch
      .trim()
      .toLowerCase();

  if (!query) {

    setSkyMapSearchResults([]);
    setSkyMapSearchActiveIndex(-1);

    return;

  }


  const items = [];


  /* --------------------------------------------------------
     REAL SKYFIELD STARS
     -------------------------------------------------------- */

  if (
    Array.isArray(
      skyfieldData?.stars
    )
  ) {

    skyfieldData.stars.forEach(
      (star) => {

        const starName =
          String(
            star.name || ""
          );

        const constellation =
          String(
            star.constellation || ""
          );

        if (
          starName
            .toLowerCase()
            .includes(query) ||
          constellation
            .toLowerCase()
            .includes(query)
        ) {

          items.push({

            key:
              `star-${starName}`,

            name:
              starName,

            type:
              "Skyfield Star",

            constellation,

            altitude:
              Number(
                star.altitude || 0
              ),

            azimuth:
              Number(
                star.azimuth || 0
              ),

            isSkyfieldStar:
              true,

            isTarget:
              false,

          });

        }

      }
    );

  }


  /* --------------------------------------------------------
     A-MARS TARGETS
     -------------------------------------------------------- */

  fullSkyMapObjects.forEach(
    (object) => {

      const name =
        String(
          object.name || ""
        );

      const objectType =
        String(
          object.object_type ||
          "A-MARS Target"
        );

      if (
        name
          .toLowerCase()
          .includes(query) ||
        objectType
          .toLowerCase()
          .includes(query)
      ) {

        items.push({

          key:
            `target-${name}`,

          name,

          type:
            objectType,

          constellation:
            "",

          altitude:
            Number(
              object.altitude || 0
            ),

          azimuth:
            Number(
              object.azimuth || 0
            ),

          isSkyfieldStar:
            false,

          isTarget:
            true,

          originalObject:
            object,

        });

      }

    }
  );


  /* --------------------------------------------------------
     REMOVE DUPLICATES
     -------------------------------------------------------- */

  const seen = new Set();

  const uniqueResults =
    items.filter(
      (item) => {

        const key =
          `${item.name}-${item.type}`;

        if (
          seen.has(key)
        ) {
          return false;
        }

        seen.add(key);

        return true;

      }
    );


  const nextResults =
    uniqueResults.slice(
      0,
      10
    );


  setSkyMapSearchResults(
    nextResults
  );

  /*
    Always start keyboard navigation
    from the first result when the
    actual search text changes.
  */
  setSkyMapSearchActiveIndex(-1);

}, [
  skyMapSearch,
  skyfieldData,
  fullSkyMapObjects,
]);

 /* ==========================================================
   SKY MAP SEARCH KEYBOARD CONTROL
   ========================================================== */

const handleSkyMapSearchKeyDown = (event) => {

  const results =
    skyMapSearchResults;

  if (
    results.length === 0
  ) {
    return;
  }


  /* Arrow Down */

  if (
    event.key === "ArrowDown"
  ) {

    event.preventDefault();
    event.stopPropagation();

    setSkyMapSearchActiveIndex(
      (previous) => {

        if (
          previous < 0
        ) {
          return 0;
        }

        return (
          previous + 1
        ) %
        results.length;

      }
    );

    return;

  }


  /* Arrow Up */

  if (
    event.key === "ArrowUp"
  ) {

    event.preventDefault();
    event.stopPropagation();

    setSkyMapSearchActiveIndex(
      (previous) => {

        if (
          previous < 0
        ) {
          return results.length - 1;
        }

        return previous <= 0
          ? results.length - 1
          : previous - 1;

      }
    );

    return;

  }


  /* Enter */

  if (
    event.key === "Enter"
  ) {

    event.preventDefault();
    event.stopPropagation();

    const index =
      skyMapSearchActiveIndex >= 0
        ? skyMapSearchActiveIndex
        : 0;

    const item =
      results[index];

    if (item) {
      selectSkyMapSearchResult(item);
    }

    return;

  }


  /* Escape */

  if (
    event.key === "Escape"
  ) {

    event.preventDefault();
    event.stopPropagation();

    setSkyMapSearchResults([]);
    setSkyMapSearchActiveIndex(-1);

    return;

  }

};

 /* ==========================================================
   SELECT SKY MAP SEARCH RESULT
   ========================================================== */

const selectSkyMapSearchResult = (item) => {

  if (!item) {
    return;
  }


  /*
    Set the highlighted object immediately.
  */
  setSkyMapHighlightedObject(
    item
  );


  /*
    If this is an A-MARS target,
    immediately update Explainable AI.
  */
  if (
    item.isTarget &&
    item.originalObject
  ) {

    setSelectedAiObject(
      item.originalObject
    );

  }


  /*
    Put selected object name
    into search field.
  */
  setSkyMapSearch(
    item.name
  );


  /*
    Close dropdown immediately.
  */
  setSkyMapSearchResults([]);


  /*
    Reset keyboard selection.
  */
  setSkyMapSearchActiveIndex(-1);

};
/* ==========================================================
     CLEAR SKY MAP SEARCH
     ========================================================== */

  const clearSkyMapSearch = () => {

    setSkyMapSearch("");

    setSkyMapSearchResults([]);

    setSkyMapHighlightedObject(
      null
    );

  };


  /* ==========================================================
     RESET SKY MAP WHEN OPENED
     ========================================================== */

  useEffect(() => {

    if (showFullSkyMap) {

      setSkyMapZoom(1);

      setSkyMapOffset({
        x: 0,
        y: 0,
      });

      setSkyMapPanMode(false);

      setSkyMapDragging(false);

      setSkyMapSearch("");

      setSkyMapSearchResults([]);

      setSkyMapHighlightedObject(
        null
      );

    }

  }, [showFullSkyMap]);


  /* ==========================================================
     AUTH SCREEN
     ========================================================== */

  if (!loggedIn) {

    return (

      <div className="auth-page">

        <div className="stars-layer" />

        <div className="auth-orbit orbit-a" />

        <div className="auth-orbit orbit-b" />

        <div className="auth-orbit orbit-c" />


        <div className="auth-card">

          <div className="auth-brand">

            <div className="auth-logo">
              ✦
            </div>

            <span>
              A-MARS
            </span
  >

            <h1>
              AstroVerse AI
            </h1>

            <p>
              Personalized
              stargazing powered
              by intelligent
              multi-factor analysis.
            </p>

          </div>


          <div className="auth-tabs">

            <button
              type="button"
              className={
                authMode ===
                "signin"
                  ? "active"
                  : ""
              }
              onClick={() => {

                setAuthMode(
                  "signin"
                );

                setAuthError("");

              }}
            >
              Sign In
            </button>

            <button
              type="button"
              className={
                authMode ===
                "register"
                  ? "active"
                  : ""
              }
              onClick={() => {

                setAuthMode(
                  "register"
                );

                setAuthError("");

              }}
            >
              Create Account
            </button>

          </div>


          {authMode ===
          "signin" ? (

            <form
              className="auth-form"
              onSubmit={signIn}
            >

              <label>

                Email Address

                <input
                  type="email"
                  name="email"
                  placeholder="you@example.com"
                  value={
                    auth.email
                  }
                  onChange={
                    handleAuthChange
                  }
                  required
                />

              </label>


              <label>

                Password

                <input
                  type="password"
                  name="password"
                  placeholder="Enter your password"
                  value={
                    auth.password
                  }
                  onChange={
                    handleAuthChange
                  }
                  required
                />

              </label>


              {authError && (

                <div className="auth-error">

                  ⚠️{" "}

                  {authError}

                </div>

              )}


              <button
                className="auth-submit"
                type="submit"
              >

                <span>
                  Enter AstroVerse
                </span>

                <span>
                  →
                </span>

              </button>


              <p className="auth-switch">

                New to
                AstroVerse?{" "}

                <button
                  type="button"
                  onClick={() =>
                    setAuthMode(
                      "register"
                    )
                  }
                >
                  Create an account
                </button>

              </p>

            </form>

          ) : (

            <form
              className="auth-form"
              onSubmit={register}
            >

              <label>

                Full Name

                <input
                  type="text"
                  name="fullName"
                  placeholder="Your full name"
                  value={
                    auth.fullName
                  }
                  onChange={
                    handleAuthChange
                  }
                  required
                />

              </label>


              <label>

                Email Address

                <input
                  type="email"
                  name="email"
                  placeholder="you@example.com"
                  value={
                    auth.email
                  }
                  onChange={
                    handleAuthChange
                  }
                  required
                />

              </label>


              <label>

                Password
<input
  type="password"
  name="password"
  placeholder="At least 8 characters"
  minLength={8}
  maxLength={72}
  value={auth.password}
  onChange={handleAuthChange}
  required
/>

              </label>


              <label>

                Confirm Password

                <input
  type="password"
  name="confirmPassword"
  placeholder="Re-enter your password"
  minLength={8}
  maxLength={72}
  value={auth.confirmPassword}
  onChange={handleAuthChange}
  required
/>

              </label>


              {authError && (

                <div className="auth-error">

                  ⚠️{" "}

                  {authError}

                </div>

              )}


              <button
                className="auth-submit"
                type="submit"
              >

                <span>
                  Create My Account
                </span>

                <span>
                  →
                </span>

              </button>


              <p className="auth-switch">

                Already registered?{" "}

                <button
                  type="button"
                  onClick={() => {

                    setAuthMode(
                      "signin"
                    );

                    setAuthError("");

                  }}
                >
                  Sign in
                </button>

              </p>

            </form>

          )}


          <div className="auth-bottom">

            Adaptive Multi-Factor
            Astronomy Recommendation
            System

          </div>

        </div>

      </div>

    );

  }



  /* ==========================================================
     SELECTED OBJECT TIMELINE STYLES
     ========================================================== */

  const observationTimelineStyles = `
    .target-observation-timeline {
      width: 100%;
      margin-top: 18px;
      padding: 10px 9px 8px;
      background: linear-gradient(180deg, rgba(5, 11, 27, .94), rgba(3, 8, 18, .98));
      border: 1px solid #27365b;
      border-radius: 10px;
      overflow: hidden;
      box-shadow: inset 0 1px 0 rgba(255,255,255,.025);
    }

    .target-observation-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 8px;
      padding: 0 2px;
    }

    .target-observation-title {
      min-width: 0;
      display: flex;
      align-items: center;
      gap: 7px;
      color: #eef2ff;
    }

    .target-observation-title > span {
      flex: 0 0 auto;
      color: #a797ff;
      font-size: 13px;
    }

    .target-observation-title strong {
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-size: 10px;
      font-weight: 800;
      letter-spacing: .1px;
    }

    .target-observation-live {
      flex: 0 0 auto;
      color: #76e9a0;
      font-size: 7px;
      font-weight: 800;
      letter-spacing: .8px;
    }

    .target-observation-flow {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    .target-time-card {
      flex: 1 1 0;
      min-width: 0;
      min-height: 56px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 6px 5px;
      background: linear-gradient(180deg, #0a172b, #07101e);
      border: 1px solid #213252;
      border-radius: 7px;
      text-align: center;
    }

    .target-time-card.peak {
      background: linear-gradient(180deg, #111b39, #0b1329);
      border-color: #4b5f96;
      box-shadow: inset 0 1px 0 rgba(151,132,255,.08), 0 6px 16px rgba(0,0,0,.16);
    }

    .target-time-card span {
      color: #8793af;
      font-size: 6.5px;
      line-height: 1.2;
      white-space: nowrap;
    }

    .target-time-card strong {
      margin-top: 3px;
      color: #f2f4ff;
      font-size: 13px;
      font-weight: 800;
      line-height: 1.05;
      white-space: nowrap;
    }

    .target-time-card small {
      margin-top: 3px;
      color: #687694;
      font-size: 6px;
      white-space: nowrap;
    }

    .target-time-arrow {
      flex: 0 0 auto;
      color: #7886a7;
      font-size: 13px;
      line-height: 1;
    }

    .target-observation-summary {
      display: flex;
      align-items: center;
      justify-content: center;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 7px;
    }

    .target-observation-summary > span {
      padding: 4px 8px;
      color: #96a1bc;
      background: #0a1528;
      border: 1px solid #1b2946;
      border-radius: 6px;
      font-size: 6.5px;
      white-space: nowrap;
    }

    .target-observation-summary strong {
      color: #d2d8ec;
      font-weight: 700;
    }

    .target-observation-summary .optimal strong {
      color: #78e39e;
    }

    .target-observation-summary .object-time-note {
      flex: 1 1 100%;
      padding: 1px 2px 0;
      color: #74819f;
      background: transparent;
      border: 0;
      font-size: 6.5px;
      white-space: normal;
      text-align: center;
    }

    @media (max-width: 900px) {
      .target-observation-flow {
        overflow-x: auto;
        justify-content: flex-start;
        padding-bottom: 2px;
        scrollbar-width: thin;
      }

      .target-time-card {
        flex: 0 0 135px;
      }
    }

    @media (max-width: 600px) {
      .target-observation-timeline {
        padding: 9px 7px 7px;
      }

      .target-observation-title strong {
        font-size: 9px;
      }

      .target-time-card {
        flex-basis: 124px;
      }

      .target-time-arrow {
        font-size: 12px;
      }
    }
  `;

  /* ==========================================================
     MAIN DASHBOARD
     ========================================================== */

  return (

    <>
      <style>{observationTimelineStyles}</style>

      <div className="dashboard-shell">


      {/* ======================================================
          SIDEBAR
          ====================================================== */}

      <aside className="sidebar">

        <div className="sidebar-brand">

          <div className="brand-mark">
            ✦
          </div>

          <div>

            <strong>
              A-MARS
            </strong>

            <span>
              AstroVerse AI
            </span>

          </div>

        </div>


        <div className="sidebar-divider" />


        <nav>

          {[
            [
              "dashboard",
              "⌂",
              "Dashboard",
            ],

            [
              "planner",
              "◫",
              "Observation Planner",
            ],

            [
              "recommendations",
              "✦",
              "Recommendations",
            ],

            [
              "sky",
              "◎",
              "Sky Map",
            ],

            [
              "history",
              "◷",
              "Observation History",
            ],

          ].map(
            ([
              target,
              icon,
              label,
            ]) => (

              <button
                type="button"
                key={target}
                className={
                  page === target
                    ? "nav-item active"
                    : "nav-item"
                }
                onClick={() =>
                  go(target)
                }
              >

                <span>
                  {icon}
                </span>

                {label}

              </button>

            )
          )}

        </nav>


        <div className="sidebar-divider" />


        <div className="sidebar-info">

          <div className="info-icon">
            ✧
          </div>

          <div>

            <strong>
              A-MARS
            </strong>

            <p>
              Adaptive Multi-Factor
              Recommendation
            </p>

          </div>

        </div>


        <div className="sidebar-spacer" />


        <div className="sidebar-user">

          <div className="sidebar-avatar">

            {user?.fullName
              ?.charAt(0)
              ?.toUpperCase() ||
              "U"}

          </div>

          <div className="sidebar-user-info">

            <strong>
              {user?.fullName ||
                "Stargazer"}
            </strong>

            <span>
              {user?.email || ""}
            </span>

          </div>

        </div>

      </aside>


      {/* ======================================================
          MAIN SHELL
          ====================================================== */}

      <div className="main-shell">


        {/* ====================================================
            TOP BAR
            ==================================================== */}

        <header className="topbar">

          <div className="global-search-wrapper">

            <div className="global-search">

              <span>
                ⌕
              </span>

              <input
                type="text"
                value={
                  objectSearch
                }
                placeholder="Search Venus, Saturn, Vega..."
                onChange={(e) =>
                  setObjectSearch(
                    e.target.value
                  )
                }
              />

              {objectSearch && (

                <button
                  type="button"
                  className="search-clear"
                  onClick={() =>
                    setObjectSearch("")
                  }
                >
                  ×
                </button>

              )}

              <kbd>
                /
              </kbd>

            </div>


            {objectSearch.trim() &&
              searchItems.length >
                0 && (

              <div className="object-search-results">

                {searchItems.map(
                  (
                    item,
                    index
                  ) => (

                    <button
                      type="button"
                      className="object-search-result"
                      key={
                        `${item.name}-${item.type}-${index}`
                      }
                      onClick={() => {

                        setObjectSearch(
                          item.name
                        );

                        go(
                          "recommendations"
                        );

                      }}
                    >

                      <div className="search-object-icon">
                        ✦
                      </div>

                      <div className="search-object-info">

                        <strong>
                          {item.name}
                        </strong>

                        <span>
                          {item.type}
                        </span>

                      </div>

                      {item.score !==
                        undefined && (

                        <div className="search-object-score">
                          {item.score}
                        </div>

                      )}

                    </button>

                  )
                )}

              </div>

            )}


            {objectSearch.trim() &&
              searchItems.length ===
                0 && (

              <div className="object-search-empty">

                No matching celestial
                objects found.

              </div>

            )}

          </div>


          <div className="topbar-right">

            <div className="live-location">

              <span className="location-dot">
                ●
              </span>

              <div>

                <strong>
                  {
                    location.name.split(
                      ","
                    )[0]
                  }
                </strong>

                <small>

                  {Number(
                    location.latitude
                  ).toFixed(2)}

                  ° N ·{" "}

                  {Number(
                    location.longitude
                  ).toFixed(2)}

                  ° E

                </small>

              </div>

            </div>


            <div className="topbar-divider" />


            <div className="topbar-profile">

              <div className="mini-avatar">

                {user?.fullName
                  ?.charAt(0)
                  ?.toUpperCase() ||
                  "U"}

              </div>

              <div>

                <strong>
                  {firstName}
                </strong>

                <small>
                  Stargazer
                </small>

              </div>

            </div>


            <button
              type="button"
              className="top-signout"
              onClick={signOut}
            >
              Sign out
            </button>

          </div>

        </header>


        {/* ====================================================
            DASHBOARD CONTENT
            ==================================================== */}

        <main className="dashboard-content">


          {/* ==================================================
              HERO
              ================================================== */}

          <section
            id="section-dashboard"
            className="dashboard-hero"
          >

            <div className="hero-copy">

              <span className="eyebrow">

                {selectedHistorySession
                  ? "A-MARS · HISTORICAL OBSERVATION"
                  : "A-MARS · PERSONALIZED OBSERVATION"}

              </span>


              <h1>

                Good evening{" "}

                <span>
                  {firstName}
                </span>
                .

                <br />

                {selectedHistorySession
                  ? "Review your observation."
                  : "Let's explore the night sky."}

              </h1>


              <p>

                {selectedHistorySession
                  ? `Viewing your saved ${selectedHistorySession.date} observation from ${selectedHistorySession.location}. All dashboard metrics below are loaded from that historical A-MARS session.`
                  : "Configure your observation conditions and A-MARS will rank the most suitable celestial targets for your setup."}

              </p>


              <div className="hero-actions">

                <button
                  type="button"
                  className="primary-action"
                  onClick={() =>
                    go(
                      "planner"
                    )
                  }
                >

                  🔭{" "}

                  {selectedHistorySession
                    ? "New Observation"
                    : "Start Observation"}

                  <span>
                    →
                  </span>

                </button>


                <button
                  type="button"
                  className="secondary-action"
                  onClick={() =>
                    go("sky")
                  }
                >

                  ◎ Explore Sky

                </button>

              </div>

            </div>


            <div className="hero-visual">

              <div className="hero-glow" />

              <div className="hero-planet">
                ◐
              </div>

              <div className="orbit orbit-1" />

              <div className="orbit orbit-2" />

              <span className="hero-star s1">
                ✦
              </span>

              <span className="hero-star s2">
                ·
              </span>

              <span className="hero-star s3">
                ✦
              </span>

              <span className="hero-star s4">
                ·
              </span>

            </div>

          </section>


          {/* ==================================================
              KPI CARDS
              ================================================== */}

          <section className="kpi-grid">

            <div className="kpi-card">

              <div className="kpi-icon weather-icon">
                ☁
              </div>

              <div>

                <span>
                  Weather
                </span>

                <strong>

                  {top?.weather_score ??
                    "—"}

                  <small>
                    /100
                  </small>

                </strong>

                <em>
                  Observation conditions
                </em>

              </div>

            </div>


            <div className="kpi-card">

              <div className="kpi-icon moon-icon">
                ◐
              </div>

              <div>

                <span>
                  Moon Illumination
                </span>

                <strong>

                  {responseInfo
                    ?.environment
                    ?.moon_illumination ??
                    top?.moon_illumination ??
                    "—"}

                  <small>
                    %
                  </small>

                </strong>

                <em>
                  Current observation date
                </em>

              </div>

            </div>


            <div className="kpi-card">

              <div className="kpi-icon bortle-icon">
                ✧
              </div>

              <div>

                <span>
                  Light Pollution
                </span>

                <strong>

                  {responseInfo
                    ?.user_profile
                    ?.bortle_class ??
                    form.bortle_class}

                  <small>
                    /9
                  </small>

                </strong>

                <em>
                  Bortle sky class
                </em>

              </div>

            </div>


            <div className="kpi-card">

              <div className="kpi-icon target-icon">
                ✦
              </div>

              <div>

                <span>
                  Targets
                </span>

                <strong>
                  {results.length}
                </strong>

                <em>
                  A-MARS recommendations
                </em>

              </div>

            </div>

          </section>


          {/* ==================================================
              HISTORICAL SESSION BANNER
              ================================================== */}

          {selectedHistorySession && (

            <section className="history-loaded-banner">

              <div>

                <span>
                  ◷ Historical Session Loaded
                </span>

                <strong>

                  {selectedHistorySession.date}
                  {" · "}
                  {selectedHistorySession.location}

                </strong>

                {selectedAiObject && (

                  <small className="history-selected-target">

                    ✦ Selected Target:{" "}

                    {selectedAiObject.name}

                  </small>

                )}

              </div>


              <button
                type="button"
                onClick={() => {

                  setSelectedHistorySession(
                    null
                  );

                  setResults([]);

                  setSelectedAiObject(
                    null
                  );

                  setResponseInfo(
                    null
                  );

                  setSkyfieldData(
                    null
                  );

                  setSkyfieldError("");

                  resetSkyMapView();

                }}
              >
                Clear
              </button>

            </section>

          )}

          {/* ==================================================
              SELECTED A-MARS TARGET
              ================================================== */}

          {selectedAiObject && (

            <section className="top-target">

              <div className="top-target-content">

                <div className="target-badge">

                  ✦ #

                  {(
                    results.findIndex(
                      (item) =>
                        item.name ===
                        selectedAiObject.name
                    ) + 1
                  )}

                  {" "}A-MARS TARGET

                </div>


                <div className="target-main">

                  {getTargetImage(selectedAiObject.name) && (
                    <div
                      className="selected-target-image"
                      style={{
                        width: "96px",
                        height: "96px",
                        minWidth: "96px",
                        borderRadius: "16px",
                        overflow: "hidden",
                        border: "1px solid rgba(139, 121, 255, 0.35)",
                        background: "#081126",
                        boxShadow: "0 12px 30px rgba(0, 0, 0, 0.28)",
                      }}
                    >
                      <img
                        src={getTargetImage(selectedAiObject.name)}
                        alt={`${selectedAiObject.name} astronomical image`}
                        style={{
                          width: "100%",
                          height: "100%",
                          objectFit: "cover",
                          display: "block",
                        }}
                        onError={(event) => {
                          event.currentTarget.style.display = "none";
                        }}
                      />
                    </div>
                  )}

                  <div>

                    <h2>
                      {selectedAiObject.name}
                    </h2>

                    <div className="target-meta">

                      <span>
                        {selectedAiObject.object_type}
                      </span>

                      <span>

                        Magnitude{" "}

                        {
                          selectedAiObject.magnitude
                        }

                      </span>

                      <span>

                        Altitude{" "}

                        {
                          selectedAiObject.altitude
                        }°

                      </span>

                    </div>

                  </div>

                  <div className="target-score">

                    <span>
                      Adaptive AstroScore
                    </span>

                    <strong>

                      {
                        selectedAiObject.astro_score
                      }

                      <small>
                        /100
                      </small>

                    </strong>

                    <em>
                      {
                        selectedAiObject.recommendation
                      }
                    </em>

                  </div>

                </div>


                <div className="target-details">

                  <div>

                    <span>
                      ◷ Best Time
                    </span>

                    <strong>

                      {
                        selectedAiObject
                          .best_observation_time ||
                        selectedAiObject.time
                      }

                    </strong>

                  </div>


                  <div>

                    <span>
                      ◉ Azimuth
                    </span>

                    <strong>
                      {selectedAiObject.azimuth}°
                    </strong>

                  </div>


                  <div>

                    <span>
                      ◌ Visibility
                    </span>

                    <strong>

                      {
                        selectedAiObject
                          .object_visibility_score
                      }

                      /100

                    </strong>

                  </div>

                </div>


                {/* ==================================================
                    SELECTED OBJECT OBSERVATION TIMELINE
                    Updates automatically when another A-MARS target is selected.
                    ================================================== */}

                <div className="target-observation-timeline">

                  <div className="target-observation-header">

                    <div className="target-observation-title">
                      <span>◫</span>
                      <strong>Observation Planner · {selectedAiObject.name}</strong>
                    </div>

                    <span className="target-observation-live">
                      ● LIVE
                    </span>

                  </div>


                  <div className="target-observation-flow">

                    <div className="target-time-card">
                      <span>Start Time</span>
                      <strong>
                        {formatObservationTime(
                          selectedObjectTimeline.startHour
                        )}
                      </strong>
                      <small>Tonight</small>
                    </div>

                    <span className="target-time-arrow">→</span>

                    <div className="target-time-card">
                      <span>Best Window Starts</span>
                      <strong>
                        {selectedObjectTimeline.bestStart !== null
                          ? formatObservationTime(
                              selectedObjectTimeline.bestStart
                            )
                          : "—"}
                      </strong>
                      <small>Selected target</small>
                    </div>

                    <span className="target-time-arrow">→</span>

                    <div className="target-time-card peak">
                      <span>Peak Time</span>
                      <strong>
                        {selectedObjectTimeline.peakTime !== null
                          ? formatObservationTime(
                              selectedObjectTimeline.peakTime
                            )
                          : "—"}
                      </strong>
                      <small>Best A-MARS score</small>
                    </div>

                    <span className="target-time-arrow">→</span>

                    <div className="target-time-card">
                      <span>Best Window Ends</span>
                      <strong>
                        {selectedObjectTimeline.bestEnd !== null
                          ? formatObservationTime(
                              selectedObjectTimeline.bestEnd
                            )
                          : "—"}
                      </strong>
                      <small>Selected target</small>
                    </div>

                    <span className="target-time-arrow">→</span>

                    <div className="target-time-card">
                      <span>End Time</span>
                      <strong>
                        {formatObservationTime(
                          selectedObjectTimeline.endHour
                        )}
                      </strong>
                      <small>
                        {selectedObjectTimeline.endHour >= 24
                          ? "Tomorrow"
                          : "Tonight"}
                      </small>
                    </div>

                  </div>


                  <div className="target-observation-summary">

                    <span>
                      <strong>Total Duration:</strong>{" "}
                      {formatDuration(
                        selectedObjectTimeline.totalDuration
                      )}
                    </span>

                    <span className="optimal">
                      <strong>Best Slot:</strong>{" "}
                      {formatDuration(
                        selectedObjectTimeline.optimalDuration
                      )}
                    </span>

                    <span className="object-time-note">
                      Best time is calculated for this selected object within your chosen start/end hours.
                    </span>

                  </div>

                </div>


              </div>


              <div className="target-decoration">
                ✦
              </div>

            </section>

          )}


          {/* ==================================================
              SKY + AI
              ================================================== */}

          <section className="dashboard-two-column">


            {/* =================================================
                SKY MAP
                ================================================= */}

            <div
              id="section-sky"
              className="panel sky-panel"
            >

              <div className="panel-header">

                <div>

                  <span className="panel-kicker">
                    LIVE POSITIONING
                  </span>

                  <h2>
                    Interactive Sky Map
                  </h2>

                </div>


                <button
                  type="button"
                  className="panel-action"
                  onClick={() => {

                    setSkyfieldError("");

                    setShowFullSkyMap(
                      true
                    );

                  }}
                  disabled={
                    fullSkyMapObjects.length ===
                    0
                  }
                  title={
                    fullSkyMapObjects.length ===
                    0
                      ? "Generate recommendations or open an observation history session first."
                      : "Open the real Skyfield sky map."
                  }
                >
                  View full map →
                </button>

              </div>


              {results.length >
              0 ? (

                <div className="sky-layout">

                  <div className="sky-map">

                    <svg
                      viewBox="0 0 300 300"
                      className="sky-svg"
                      role="img"
                      aria-label="Interactive A-MARS sky map"
                    >

                      <circle
                        cx="150"
                        cy="150"
                        r="120"
                        className="sky-ring outer"
                      />

                      <circle
                        cx="150"
                        cy="150"
                        r="80"
                        className="sky-ring"
                      />

                      <circle
                        cx="150"
                        cy="150"
                        r="40"
                        className="sky-ring"
                      />


                      <line
                        x1="150"
                        y1="30"
                        x2="150"
                        y2="270"
                        className="sky-axis"
                      />

                      <line
                        x1="30"
                        y1="150"
                        x2="270"
                        y2="150"
                        className="sky-axis"
                      />


                      <text
                        x="150"
                        y="18"
                        textAnchor="middle"
                        className="sky-direction"
                      >
                        N
                      </text>

                      <text
                        x="285"
                        y="155"
                        textAnchor="middle"
                        className="sky-direction"
                      >
                        E
                      </text>

                      <text
                        x="150"
                        y="295"
                        textAnchor="middle"
                        className="sky-direction"
                      >
                        S
                      </text>

                      <text
                        x="15"
                        y="155"
                        textAnchor="middle"
                        className="sky-direction"
                      >
                        W
                      </text>


                      <circle
                        cx="150"
                        cy="150"
                        r="5"
                        className="sky-center"
                      />


                      {results.map(
                        (
                          object,
                          index
                        ) => {

                          const point =
                            skyPos(
                              object.altitude,
                              object.azimuth
                            );

                          const isSelected =
                            selectedAiObject?.name ===
                            object.name;

                          return (

                            <g
                              key={`${object.name}-${index}`}
                              onClick={() =>
                                setSelectedAiObject(
                                  object
                                )
                              }
                              style={{
                                cursor:
                                  "pointer",
                              }}
                            >

                              <circle
                                cx={
                                  point.x
                                }
                                cy={
                                  point.y
                                }
                                r={
                                  isSelected
                                    ? 11
                                    : index ===
                                      0
                                    ? 9
                                    : 6
                                }
                                className={
                                  isSelected ||
                                  index === 0
                                    ? "sky-target primary"
                                    : "sky-target"
                                }
                              />

                              <text
                                x={
                                  point.x
                                }
                                y={
                                  point.y -
                                  13
                                }
                                textAnchor="middle"
                                className="sky-label"
                              >
                                {
                                  object.name
                                }
                              </text>

                            </g>

                          );

                        }
                      )}

                    </svg>

                  </div>


                  <div className="sky-list">

                    <div className="sky-list-title">
                      Recommended Positions
                    </div>


                    {results
                      .slice(
                        0,
                        5
                      )
                      .map(
                        (
                          object,
                          index
                        ) => {

                          const isSelected =
                            selectedAiObject?.name ===
                            object.name;

                          return (

                            <button
                              type="button"
                              className={
                                isSelected
                                  ? "sky-list-row selected"
                                  : "sky-list-row"
                              }
                              key={`${object.name}-position-${index}`}
                              onClick={() =>
                                setSelectedAiObject(
                                  object
                                )
                              }
                            >

                              <div className="sky-rank">
                                {index + 1}
                              </div>

                              <div className="sky-row-name">

                                <strong>
                                  {object.name}
                                </strong>

                                <span>
                                  {object.object_type}
                                </span>

                              </div>

                              <div className="sky-row-value">

                                <strong>
                                  {object.altitude}°
                                </strong>

                                <span>
                                  Altitude
                                </span>

                              </div>

                            </button>

                          );

                        }
                      )}

                  </div>

                </div>

              ) : (

                <div className="empty-panel">

                  <div>
                    ◎
                  </div>

                  <h3>
                    Your sky map will appear here
                  </h3>

                  <p>
                    Generate an observation or
                    click a previous history
                    session.
                  </p>

                </div>

              )}

            </div>


            {/* =================================================
                EXPLAINABLE AI
                ================================================= */}

            <div className="panel ai-panel">

              <div className="panel-header">

                <div>

                  <span className="panel-kicker">
                    EXPLAINABLE AI
                  </span>

                  <h2>
                    Why A-MARS recommends
                  </h2>

                </div>

              </div>


              {selectedAiObject ? (

                <>

                  <div className="ai-highlight">

                    <div className="ai-orb">
                      ✦
                    </div>

                    <div>

                      <strong>
                        {selectedAiObject.name}
                      </strong>

                      {selectedAiObject.name ===
                        top?.name && (

                        <span>
                          Highest ranked target
                        </span>

                      )}

                    </div>

                  </div>


                  <p className="ai-text">

                    {selectedAiObject.explanation}

                  </p>


                  <div className="ai-factors">

                    <div>

                      <span>
                        Weather
                      </span>

                      <strong>
                        {
                          selectedAiObject.weather_score
                        }/100
                      </strong>

                      <small>
                        Observation conditions
                      </small>

                    </div>


                    <div>

                      <span>
                        Visibility
                      </span>

                      <strong>
                        {
                          selectedAiObject
                            .object_visibility_score
                        }/100
                      </strong>

                      <small>
                        Based mainly on object altitude
                      </small>

                    </div>


                    <div>

                      <span>
                        Telescope
                      </span>

                      <strong>
                        {
                          selectedAiObject.telescope_score
                        }/100
                      </strong>

                      <small>

                        Compatibility with{" "}

                        {
                          responseInfo
                            ?.user_profile
                            ?.telescope_aperture_mm ??
                          form.telescope_aperture_mm
                        }{" "}

                        mm aperture

                      </small>

                    </div>


                    <div>

                      <span>
                        Preference
                      </span>

                      <strong>
                        {
                          selectedAiObject.preference_score
                        }/100
                      </strong>

                      <small>

                        {
                          (
                            responseInfo
                              ?.user_profile
                              ?.preferred_object_type ??
                            form.preferred_object_type
                          ) ===
                          "Any"

                            ? "No specific object preference"

                            : selectedAiObject.object_type ===
                              (
                                responseInfo
                                  ?.user_profile
                                  ?.preferred_object_type ??
                                form.preferred_object_type
                              )

                            ? "Exact preferred object type match"

                            : "Not an exact preference match"
                        }

                      </small>

                    </div>

                  </div>

                </>

              ) : (

                <div className="empty-panel compact">

                  <div>
                    ✦
                  </div>

                  <h3>
                    A-MARS explanation
                  </h3>

                  <p>
                    Generate a recommendation or
                    select an old observation session.
                  </p>

                </div>

              )}

            </div>

          </section>


          {/* ==================================================
              PLANNER
              ================================================== */}

          <section
            id="section-planner"
            className="panel planner-panel"
          >

            <div className="panel-header">

              <div>

                <span className="panel-kicker">
                  OBSERVATION PLANNER
                </span>

                <h2>
                  Plan your observation
                </h2>

                <p>
                  Configure your observing
                  conditions before running
                  A-MARS.
                </p>

              </div>

              <div className="planner-status">
                ● Ready
              </div>

            </div>




            <div className="planner-location">

              <label>
                📍 Observation Location
              </label>


              <div className="planner-location-row">

                <div className="location-search-box">

                  <input
                    type="text"
                    value={
                      locationQuery
                    }
                    placeholder="Search city or location..."
                    onChange={(e) => {

                      setLocationQuery(
                        e.target.value
                      );

                      setShowLocationResults(
                        true
                      );

                    }}
                  />


                  {searchingLocation && (

                    <span>
                      Searching...
                    </span>

                  )}


                  {showLocationResults &&
                    locationResults.length >
                      0 && (

                    <div className="location-dropdown">

                      {locationResults.map(
                        (
                          result,
                          index
                        ) => (

                          <button
                            type="button"
                            key={index}
                            onClick={() =>
                              selectLocation(
                                result
                              )
                            }
                          >

                            📍{" "}

                            {result.name}

                          </button>

                        )
                      )}

                    </div>

                  )}

                </div>


                <button
                  type="button"
                  className="location-use"
                  onClick={
                    handleCurrentLocation
                  }
                >
                  ⌖ Use My Location
                </button>

              </div>


              <div className="location-selected">

                <strong>
                  {location.name}
                </strong>

                <span>

                  {Number(
                    location.latitude
                  ).toFixed(4)}

                  ,{" "}

                  {Number(
                    location.longitude
                  ).toFixed(4)}

                </span>

              </div>

            </div>


            <form
              className="planner-form"
              onSubmit={submit}
            >

              <div className="form-field">

                <label>
                  Observation Date
                </label>

                <input
                  type="date"
                  value={
                    form.date
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      date:
                        e.target.value,
                    })
                  }
                  required
                />

              </div>


              <div className="form-field">

                <label>
                  Start Hour
                </label>

                <input
                  type="number"
                  min="0"
                  max="23"
                  value={
                    form.start_hour
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      start_hour:
                        Number(
                          e.target.value
                        ),
                    })
                  }
                  required
                />

              </div>


              <div className="form-field">

                <label>
                  End Hour
                </label>

                <input
                  type="number"
                  min="1"
                  max="24"
                  value={
                    form.end_hour
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      end_hour:
                        Number(
                          e.target.value
                        ),
                    })
                  }
                  required
                />

              </div>


              <div className="form-field">

                <label>
                  Number of Targets
                </label>

                <input
                  type="number"
                  min="1"
                  max="20"
                  value={
                    form.top_n
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      top_n:
                        Number(
                          e.target.value
                        ),
                    })
                  }
                  required
                />

              </div>


              <div className="form-field">

                <label>
                  Preferred Object
                </label>

                <select
                  value={
                    form.preferred_object_type
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      preferred_object_type:
                        e.target.value,
                    })
                  }
                >

                  {OBJECT_TYPES.map(
                    (objectType) => (

                      <option
                        key={objectType}
                        value={objectType}
                      >
                        {objectType}
                      </option>

                    )
                  )}

                </select>

              </div>


              <div className="form-field">

                <label>
                  Experience
                </label>

                <select
                  value={
                    form.experience_level
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      experience_level:
                        e.target.value,
                    })
                  }
                >

                  {EXPERIENCES.map(
                    (experience) => (

                      <option
                        key={experience}
                        value={experience}
                      >
                        {experience}
                      </option>

                    )
                  )}

                </select>

              </div>


              <div className="form-field">

                <label>
                  Telescope Aperture
                </label>

                <div className="input-with-unit">

                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={
                      form.telescope_aperture_mm
                    }
                    onChange={(e) =>
                      setForm({
                        ...form,
                        telescope_aperture_mm:
                          Number(
                            e.target.value
                          ),
                      })
                    }
                    required
                  />

                  <span>
                    mm
                  </span>

                </div>

              </div>


              <div className="form-field">

                <label>
                  Bortle Class
                </label>

                <select
                  value={
                    form.bortle_class
                  }
                  onChange={(e) =>
                    setForm({
                      ...form,
                      bortle_class:
                        Number(
                          e.target.value
                        ),
                    })
                  }
                >

                  <option value={1}>
                    1 — Excellent dark sky
                  </option>

                  <option value={2}>
                    2 — Very dark sky
                  </option>

                  <option value={3}>
                    3 — Rural sky
                  </option>

                  <option value={4}>
                    4 — Rural / suburban transition
                  </option>

                  <option value={5}>
                    5 — Suburban sky
                  </option>

                  <option value={6}>
                    6 — Bright suburban sky
                  </option>

                  <option value={7}>
                    7 — Suburban / urban transition
                  </option>

                  <option value={8}>
                    8 — City sky
                  </option>

                  <option value={9}>
                    9 — Inner-city sky
                  </option>

                </select>

              </div>


              <div className="planner-submit-row">

                <div>

                  <span>
                    A-MARS
                  </span>

                  <p>
                    Adaptive Multi-Factor
                    Recommendation System
                  </p>

                </div>


                <button
                  className="planner-submit"
                  type="submit"
                  disabled={loading}
                >

                  {loading
                    ? "Analysing..."
                    : "🚀 Generate Recommendations"}

                </button>

              </div>

            </form>


            {error && (

              <div className="dashboard-error">

                ⚠️{" "}
                {error}

              </div>

            )}

          </section>


          {/* ==================================================
              RECOMMENDATIONS
              ================================================== */}

          <section
            id="section-recommendations"
            className="panel recommendations-panel"
          >

            <div className="panel-header">

              <div>

                <span className="panel-kicker">
                  A-MARS RESULTS
                </span>

                <h2>
                  Top Recommendations
                </h2>

                <p>
                  Ranked using environmental,
                  astronomical and personal
                  factors.
                </p>

              </div>


              <span className="result-count">

                {results.length} targets

              </span>

            </div>


            {results.length >
            0 ? (

              <div className="recommendation-table">

                {results.map(
                  (
                    object,
                    index
                  ) => (

                    <div
                      className={`recommendation-row ${
                        index === 0
                          ? "featured"
                          : ""
                      } ${
                        selectedAiObject?.name ===
                        object.name
                          ? "selected"
                          : ""
                      }`}
                      key={`${object.name}-${index}`}
                      onClick={() =>
                        setSelectedAiObject(
                          object
                        )
                      }
                      onKeyDown={(e) => {

                        if (
                          e.key === "Enter" ||
                          e.key === " "
                        ) {

                          e.preventDefault();

                          setSelectedAiObject(
                            object
                          );

                        }

                      }}
                      role="button"
                      tabIndex={0}
                      aria-label={`View A-MARS explanation for ${object.name}`}
                    >

                      <div className="recommendation-rank">
                        #{index + 1}
                      </div>


                      <div className="recommendation-object">

                        <div className="object-orb">
                          ✦
                        </div>

                        <div>

                          <strong>
                            {object.name}
                          </strong>

                          <span>
                            {object.object_type}
                          </span>

                        </div>

                      </div>


                      <div className="recommendation-data">

                        <span>

                          Best Time

                          <strong>

                            {
                              object.best_observation_time ||
                              object.time
                            }

                          </strong>

                        </span>


                        <span>

                          Altitude

                          <strong>
                            {object.altitude}°
                          </strong>

                        </span>


                        <span>

                          Magnitude

                          <strong>
                            {object.magnitude}
                          </strong>

                        </span>

                      </div>


                      <div className="recommendation-score">

                        <span>
                          AstroScore
                        </span>

                        <strong>

                          {object.astro_score}

                          <small>
                            /100
                          </small>

                        </strong>

                      </div>

                    </div>

                  )
                )}

              </div>

            ) : (

              <div className="empty-panel large">

                <div>
                  ✦
                </div>

                <h3>
                  No recommendations yet
                </h3>

                <p>
                  Use the Observation Planner
                  to generate personalized
                  A-MARS recommendations.
                </p>

                <button
                  type="button"
                  className="secondary-action"
                  onClick={() =>
                    go("planner")
                  }
                >
                  Open Planner →
                </button>

              </div>

            )}

          </section>


          {/* ==================================================
              SCORE BREAKDOWN
              ================================================== */}

          {selectedAiObject && (

            <section className="panel breakdown-panel">

              <div className="panel-header">

                <div>

                  <span className="panel-kicker">
                    EXPLAINABILITY
                  </span>

                  <h2>
                    Score Breakdown
                  </h2>

                  <p>

                    How A-MARS evaluated{" "}

                    <strong>
                      {selectedAiObject.name}
                    </strong>

                    .

                  </p>

                </div>


                <div className="big-score">

                  {
                    selectedAiObject.astro_score
                  }

                  <small>
                    /100
                  </small>

                </div>

              </div>


              <div className="score-bars">

                {[

                  [
                    "Weather",
                    selectedAiObject.weather_score,
                  ],

                  [
                    "Light Pollution",
                    selectedAiObject.light_pollution_score,
                  ],

                  [
                    "Moon Suitability",
                    selectedAiObject.moon_suitability_score,
                  ],

                  [
                    "Object Visibility",
                    selectedAiObject.object_visibility_score,
                  ],

                  [
                    "Telescope",
                    selectedAiObject.telescope_score,
                  ],

                  [
                    "Preference",
                    selectedAiObject.preference_score,
                  ],

                  [
                    "Brightness",
                    selectedAiObject.brightness_score,
                  ],

                ].map(
                  ([
                    label,
                    value,
                  ]) => {

                    const numeric =
                      Number(value) || 0;

                    return (

                      <div
                        className="score-bar-row"
                        key={label}
                      >

                        <div className="score-bar-label">

                          <span>
                            {label}
                          </span>

                          <strong>
                            {value}
                          </strong>

                        </div>


                        <div className="score-track">

                          <div
                            className="score-fill"
                            style={{
                              width:
                                `${Math.max(
                                  0,
                                  Math.min(
                                    100,
                                    numeric
                                  )
                                )}%`,
                            }}
                          />

                        </div>

                      </div>

                    );

                  }
                )}

              </div>

            </section>

          )}


          {/* ==================================================
              OBSERVATION HISTORY
              ================================================== */}

          <section
            id="section-history"
            className="panel history-panel"
          >

            <div className="panel-header">

              <div>

                <span className="panel-kicker">
                  SAVED SESSIONS
                </span>

                <h2>
                  Observation History
                </h2>

                <p>
                  Click any previous observation
                  session to restore its complete
                  A-MARS analysis.
                </p>

              </div>


              <button
                type="button"
                className="panel-action"
                onClick={loadHistory}
              >
                ↻ Refresh
              </button>

            </div>


            {historyLoading ? (

              <div className="empty-panel">

                <div>
                  ◌
                </div>

                <h3>
                  Loading history...
                </h3>

              </div>

            ) : groupedHistory.length >
              0 ? (

              <div className="session-list">

                {groupedHistory
                  .slice(
                    0,
                    20
                  )
                  .map(
                    (
                      session,
                      index
                    ) => (

                      <button
                        type="button"
                        className={
                          selectedHistorySession?.session_id ===
                          session.session_id
                            ? "session-card selected"
                            : "session-card"
                        }
                        key={
                          session.session_id ||
                          `legacy-${index}`
                        }
                        onClick={() =>
                          openHistorySession(
                            session
                          )
                        }
                      >

                        <div className="session-left">

                          <div className="session-number">

                            {String(
                              index + 1
                            ).padStart(
                              2,
                              "0"
                            )}

                          </div>


                          <div>

                            <strong>

                              Observation
                              Session{" "}
                              {index + 1}

                            </strong>

                            <span>
                              {session.location}
                            </span>

                          </div>

                        </div>


                        <div className="session-middle">

                          <span>
                            📅{" "}
                            {session.date}
                          </span>

                          <span>
                            🕐{" "}
                            {
                              session.observation_window
                            }
                          </span>

                          <span>
                            ⭐{" "}
                            {
                              session.preferred_object_type
                            }
                          </span>

                        </div>


                        <div className="session-right">

                          <strong>

                            {
                              session
                                .recommendations
                                .length
                            }

                          </strong>

                          <span>

                            target

                            {
                              session
                                .recommendations
                                .length !==
                              1
                                ? "s"
                                : ""
                            }

                          </span>

                        </div>

                      </button>

                    )
                  )}

              </div>

            ) : (

              <div className="empty-panel large">

                <div>
                  ◷
                </div>

                <h3>
                  No observation history
                </h3>

                <p>
                  Generate your first
                  recommendation session.
                </p>

              </div>

            )}

          </section>


          {/* ==================================================
              FOOTER
              ================================================== */}

          <footer className="dashboard-footer">

            <div>

              <strong>
                AstroVerse AI
              </strong>

              <span>
                A-MARS · Adaptive Multi-Factor
                Astronomy Recommendation System
              </span>

            </div>


            <div>

              <span>
                Research Prototype
              </span>

              <span>
                SPPU MCA Project
              </span>

            </div>

          </footer>

        </main>

      </div>


      {/* ========================================================
          FULL-SCREEN REAL SKYFIELD MAP
          ONLY HERE WE ADD PAN / ZOOM / SEARCH
          ======================================================== */}

      {showFullSkyMap && (

        <div
          className="full-sky-overlay"
          role="dialog"
          aria-modal="true"
          aria-label="Full interactive Skyfield map"
        >


          {/* ====================================================
              HEADER
              ==================================================== */}

          <div className="full-sky-header">

            <div>

              <span className="panel-kicker">
                SKYFIELD ASTRONOMY ENGINE
              </span>

              <h2>
                Interactive Sky Map
              </h2>

              <p>

                {selectedHistorySession
                  ? `Historical observation · ${selectedHistorySession.date}`
                  : `${location.name} · ${form.date}`}

              </p>

            </div>


            <button
              type="button"
              className="full-sky-close"
              onClick={() => {

                setShowFullSkyMap(false);

                setSkyMapPanMode(false);

                setSkyMapDragging(false);

              }}
              aria-label="Back to dashboard"
            >
              ← Back to Dashboard
            </button>

          </div>


          {/* ====================================================
              LOADING
              ==================================================== */}

          {skyfieldLoading ? (

            <div className="full-sky-empty">

              <div>
                ◌
              </div>

              <h2>
                Loading Skyfield...
              </h2>

              <p>

                Calculating real celestial
                positions using Skyfield
                for your observation date,
                time and location.

              </p>

            </div>


          ) : skyfieldError ? (

            <div className="full-sky-empty">

              <div>
                ⚠
              </div>

              <h2>
                Skyfield map unavailable
              </h2>

              <p>
                {skyfieldError}
              </p>

              <button
                type="button"
                className="secondary-action"
                onClick={
                  fetchSkyfieldMap
                }
                style={{
                  marginTop:
                    "18px",
                }}
              >
                Retry Skyfield Map
              </button>

            </div>


          ) : skyfieldData ? (

            <div className="full-sky-content">


              {/* =================================================
                  LEFT MAP
                  ================================================= */}

              <div className="full-sky-map-panel">


                {/* =================================================
                    MAP TOOLBAR
                    ================================================= */}

                <div className="sky-map-toolbar">

                  <button
                    type="button"
                    className={
                      skyMapPanMode
                        ? "sky-map-tool active"
                        : "sky-map-tool"
                    }
                    onClick={() =>
                      setSkyMapPanMode(
                        (previous) =>
                          !previous
                      )
                    }
                    title="Pan map"
                    aria-label="Pan map"
                  >
                    ✋
                  </button>


                  <button
                    type="button"
                    className="sky-map-tool"
                    onClick={
                      resetSkyMapView
                    }
                    title="Reset view"
                    aria-label="Reset map"
                  >
                    ◎
                  </button>


                  <button
                    type="button"
                    className="sky-map-tool"
                    onClick={
                      zoomSkyMapIn
                    }
                    title="Zoom in"
                    aria-label="Zoom in"
                  >
                    +
                  </button>


                  <button
                    type="button"
                    className="sky-map-tool"
                    onClick={
                      zoomSkyMapOut
                    }
                    title="Zoom out"
                    aria-label="Zoom out"
                  >
                    −
                  </button>

                </div>


               {
               
    
    
   /* =================================================
    MAP SEARCH
    ================================================= */}

<div className="sky-map-search-wrapper">

  <div className="sky-map-search">

    <span>
      ⌕
    </span>

   <input
  type="text"
  value={skyMapSearch}
  placeholder="Search on map..."

  onChange={(event) => {

    setSkyMapSearch(
      event.target.value
    );

  }}

  onKeyDown={
    handleSkyMapSearchKeyDown
  }

  autoComplete="off"
/>

   {skyMapSearch && (
  <button
    type="button"
    className="sky-map-search-clear"
    onClick={clearSkyMapSearch}
    aria-label="Clear map search"
  >
    ×
  </button>
)}
</div>

{skyMapSearch.trim() &&
  skyMapSearchResults.length > 0 && (
    <div className="sky-map-search-results">
      {skyMapSearchResults.map((item, index) => (
        <button
          type="button"
          key={item.key}
          className={
            index === skyMapSearchActiveIndex
              ? "sky-map-search-result active"
              : "sky-map-search-result"
          }
          onMouseDown={(event) => {
            event.preventDefault();
            event.stopPropagation();
          }}
          onMouseEnter={() =>
            setSkyMapSearchActiveIndex(index)
          }
          onClick={(event) => {
            event.preventDefault();
            event.stopPropagation();
            selectSkyMapSearchResult(item);
          }}
        >
          <div className="sky-map-search-icon">
            {item.isTarget ? "✦" : "★"}
          </div>

          <div className="sky-map-search-info">
            <strong>{item.name}</strong>

            <span>
              {item.type}
              {item.constellation
                ? ` · ${item.constellation}`
                : ""}
            </span>
          </div>
        </button>
      ))}
    </div>
)}
</div>


                {/* =================================================
                    SVG
                    ================================================= */}

                <svg
                  viewBox="0 0 600 600"
                  className={`full-sky-svg ${
                    skyMapPanMode
                      ? "sky-map-pan-active"
                      : ""
                  } ${
                    skyMapDragging
                      ? "sky-map-dragging"
                      : ""
                  }`}
                  role="img"
                  aria-label="Real Skyfield star and constellation map"
                  onWheel={
                    handleSkyMapWheel
                  }
                  onPointerDown={
                    handleSkyMapPointerDown
                  }
                  onPointerMove={
                    handleSkyMapPointerMove
                  }
                  onPointerUp={
                    handleSkyMapPointerUp
                  }
                  onPointerCancel={
                    handleSkyMapPointerUp
                  }
                  onPointerLeave={
                    handleSkyMapPointerUp
                  }
                >


                  {/* =================================================
                      FIXED DIRECTIONS
                      N / E / S / W STAY VISIBLE
                      ================================================= */}

                  <text
                    x="300"
                    y="49"
                    textAnchor="middle"
                    className="full-sky-direction"
                  >
                    N
                  </text>

                  <text
                    x="557"
                    y="307"
                    textAnchor="middle"
                    className="full-sky-direction"
                  >
                    E
                  </text>

                  <text
                    x="300"
                    y="567"
                    textAnchor="middle"
                    className="full-sky-direction"
                  >
                    S
                  </text>

                  <text
                    x="40"
                    y="307"
                    textAnchor="middle"
                    className="full-sky-direction"
                  >
                    W
                  </text>


                  {/* =================================================
                      ZOOM + PAN LAYER
                      ================================================= */}

                  <g
                    transform={`
                      translate(
                        ${300 + skyMapOffset.x},
                        ${300 + skyMapOffset.y}
                      )
                      scale(${skyMapZoom})
                      translate(-300, -300)
                    `}
                  >


                    {/* ===============================================
                        HORIZON
                        =============================================== */}

                    <circle
                      cx="300"
                      cy="300"
                      r="245"
                      className="full-sky-horizon"
                    />


                    {/* ===============================================
                        GUIDE RINGS
                        =============================================== */}

                    <circle
                      cx="300"
                      cy="300"
                      r="165"
                      className="full-sky-guide"
                    />

                    <circle
                      cx="300"
                      cy="300"
                      r="82"
                      className="full-sky-guide"
                    />


                    {/* ===============================================
                        AXIS
                        =============================================== */}

                    <line
                      x1="300"
                      y1="55"
                      x2="300"
                      y2="545"
                      className="full-sky-axis"
                    />

                    <line
                      x1="55"
                      y1="300"
                      x2="545"
                      y2="300"
                      className="full-sky-axis"
                    />


                    {/* ===============================================
                        SUB-DIRECTIONS
                        =============================================== */}

                    <text
                      x="486"
                      y="125"
                      textAnchor="middle"
                      className="full-sky-subdirection"
                    >
                      NE
                    </text>

                    <text
                      x="475"
                      y="495"
                      textAnchor="middle"
                      className="full-sky-subdirection"
                    >
                      SE
                    </text>

                    <text
                      x="125"
                      y="495"
                      textAnchor="middle"
                      className="full-sky-subdirection"
                    >
                      SW
                    </text>

                    <text
                      x="114"
                      y="125"
                      textAnchor="middle"
                      className="full-sky-subdirection"
                    >
                      NW
                    </text>


                    {/* ===============================================
                        CONSTELLATION LINES
                        =============================================== */}

                    {Array.isArray(
                      skyfieldData.constellation_lines
                    ) &&
                      skyfieldData
                        .constellation_lines
                        .map(
                          (
                            line,
                            index
                          ) => {

                            const from =
                              skyfieldStarPositions[
                                line.from
                              ];

                            const to =
                              skyfieldStarPositions[
                                line.to
                              ];

                            if (
                              !from ||
                              !to
                            ) {

                              return null;

                            }

                            return (

                              <line
                                key={
                                  `constellation-${line.constellation}-${index}`
                                }
                                x1={
                                  from.x
                                }
                                y1={
                                  from.y
                                }
                                x2={
                                  to.x
                                }
                                y2={
                                  to.y
                                }
                                className="full-sky-constellation-line"
                              />

                            );

                          }
                        )}


                    {/* ===============================================
                        CONSTELLATION LABELS
                        =============================================== */}

                    {constellationLabelPositions.map(
                      (
                        item
                      ) => (

                        <text
                          key={
                            `constellation-label-${item.constellation}`
                          }
                          x={
                            item.x
                          }
                          y={
                            item.y
                          }
                          textAnchor="middle"
                          className="full-sky-constellation-label"
                        >
                          {
                            item.constellation
                          }
                        </text>

                      )
                    )}


                    {/* ===============================================
                        REAL SKYFIELD STARS
                        =============================================== */}

                    {Array.isArray(
                      skyfieldData.stars
                    ) &&
                      skyfieldData.stars.map(
                        (
                          star,
                          index
                        ) => {

                          const point =
                            skyfieldStarPositions[
                              star.name
                            ];

                          if (!point) {
                            return null;
                          }


                          const recommended =
                            isRecommendedObject(
                              star.name
                            );


                          const highlighted =
                            skyMapHighlightedObject?.name ===
                            star.name;


                          const magnitude =
                            Number(
                              star.magnitude
                            );

                          const safeMagnitude =
                            Number.isFinite(
                              magnitude
                            )
                              ? magnitude
                              : 3;


                          const starRadius =
                            Math.max(
                              2,
                              Math.min(
                                6,
                                5 -
                                safeMagnitude
                              )
                            );


                          return (

                            <g
                              key={
                                `skyfield-star-${star.name}-${index}`
                              }
                              className="skyfield-star-group"
                            >

                              <circle
                                cx={
                                  point.x
                                }
                                cy={
                                  point.y
                                }
                                r={
                                  highlighted
                                    ? starRadius * 4
                                    : starRadius * 2.2
                                }
                                className={
                                  highlighted
                                    ? "skyfield-star-glow highlighted"
                                    : "skyfield-star-glow"
                                }
                              />


                              <circle
                                cx={
                                  point.x
                                }
                                cy={
                                  point.y
                                }
                                r={
                                  highlighted
                                    ? starRadius * 1.7
                                    : starRadius
                                }
                                className={
                                  highlighted
                                    ? "skyfield-star highlighted"
                                    : "skyfield-star"
                                }
                              />


                              <text
                                x={
                                  point.x
                                }
                                y={
                                  point.y -
                                  (
                                    starRadius +
                                    7
                                  )
                                }
                                textAnchor="middle"
                                className={
                                  highlighted
                                    ? "skyfield-star-label highlighted"
                                    : "skyfield-star-label"
                                }
                              >

                                {star.name}

                                {recommended
                                  ? " ★"
                                  : ""}

                              </text>

                            </g>

                          );

                        }
                      )}


                    {/* ===============================================
                        OBSERVER
                        =============================================== */}

                    <circle
                      cx="300"
                      cy="300"
                      r="8"
                      className="full-sky-observer"
                    />


                    {/* ===============================================
                        A-MARS TARGETS
                        =============================================== */}

                    {fullSkyMapObjects.map(
                      (
                        object,
                        index
                      ) => {

                        const point =
                          skyPos(
                            object.altitude,
                            object.azimuth,
                            300,
                            245
                          );


                        const isSelected =
                          selectedAiObject?.name ===
                          object.name;


                        const isHighlighted =
                          skyMapHighlightedObject?.name ===
                          object.name;


                        return (

                          <g
                            key={
                              `full-target-${object.name}-${index}`
                            }
                            className={`
                              full-sky-object-group
                              ${
                                isSelected
                                  ? "selected"
                                  : ""
                              }
                              ${
                                isHighlighted
                                  ? "search-highlighted"
                                  : ""
                              }
                            `}
                            onPointerDown={(event) =>
                              event.stopPropagation()
                            }
                            onClick={(event) => {

                              event.stopPropagation();

                              setSelectedAiObject(
                                object
                              );

                            }}
                            role="button"
                            tabIndex={0}
                            onKeyDown={(event) => {

                              if (
                                event.key ===
                                  "Enter" ||
                                event.key ===
                                  " "
                              ) {

                                event.preventDefault();

                                setSelectedAiObject(
                                  object
                                );

                              }

                            }}
                            aria-label={
                              `Select ${object.name} for A-MARS explanation`
                            }
                          >

                            <circle
                              cx={
                                point.x
                              }
                              cy={
                                point.y
                              }
                              r={
                                isSelected ||
                                isHighlighted
                                  ? 32
                                  : 21
                              }
                              className="full-sky-glow"
                            />


                            <circle
                              cx={
                                point.x
                              }
                              cy={
                                point.y
                              }
                              r={
                                isSelected
                                  ? 13
                                  : isHighlighted
                                  ? 12
                                  : 10
                              }
                              className={
                                isSelected ||
                                isHighlighted
                                  ? "full-sky-object selected"
                                  : "full-sky-object"
                              }
                            />


                            <text
                              x={
                                point.x
                              }
                              y={
                                point.y -
                                20
                              }
                              textAnchor="middle"
                              className={
                                isSelected ||
                                isHighlighted
                                  ? "full-sky-label selected"
                                  : "full-sky-label"
                              }
                            >
                              {object.name}
                            </text>

                          </g>

                        );

                      }
                    )}

                  </g>

                </svg>


                {/* =================================================
                    LEGEND
                    ================================================= */}

                <div className="full-sky-legend">

                  <div>
                    <span className="legend-dot observer" />
                    Observer
                  </div>

                  <div>
                    <span className="legend-dot target" />
                    A-MARS target
                  </div>

                  <div>
                    <span className="legend-dot star" />
                    Skyfield star
                  </div>

                  <div>
                    ⦿{" "}
                    Click a target to update
                    Explainable AI
                  </div>

                </div>

              </div>


              {/* =================================================
                  RIGHT SIDE
                  ================================================= */}

              <aside className="full-sky-side">


                <div className="full-sky-side-header">

                  <span className="panel-kicker">
                    SKYFIELD LIVE POSITIONING
                  </span>

                  <h3>
                    Stars & Constellations
                  </h3>

                </div>


                {/* ===============================================
                    SKYFIELD INFORMATION
                    =============================================== */}

                <div
                  style={{
                    padding:
                      "10px 12px",

                    marginBottom:
                      "10px",

                    background:
                      "#0b142b",

                    border:
                      "1px solid #202e4d",

                    borderRadius:
                      "10px",

                    color:
                      "#8190b5",

                    fontSize:
                      "9px",

                    lineHeight:
                      "1.5",
                  }}
                >

                  <strong
                    style={{
                      display:
                        "block",

                      color:
                        "#cfd6ec",

                      fontSize:
                        "10px",

                      marginBottom:
                        "3px",

                    }}
                  >
                    Real Skyfield calculation
                  </strong>

                  <span>

                    {skyfieldData.date}
                    {" · "}
                    {skyfieldData.time}

                  </span>

                  <br />

                  <span>

                    {Number(
                      skyfieldData.latitude
                    ).toFixed(4)}

                    °,{" "}

                    {Number(
                      skyfieldData.longitude
                    ).toFixed(4)}

                    °

                  </span>

                  <br />

                  <span>

                    {Array.isArray(
                      skyfieldData.stars
                    )
                      ? skyfieldData.stars.length
                      : 0}

                    {" "}visible stars

                  </span>

                  <br />

                  <span>

                    {Array.isArray(
                      skyfieldData.constellations
                    )
                      ? skyfieldData.constellations.length
                      : 0}

                    {" "}constellations

                  </span>

                </div>


                {/* ===============================================
                    A-MARS TARGET LIST
                    =============================================== */}

                <div className="full-sky-target-list">

                  {fullSkyMapObjects.map(
                    (
                      object,
                      index
                    ) => {

                      const isSelected =
                        selectedAiObject?.name ===
                        object.name;


                      return (

                        <button
                          type="button"
                          key={
                            `full-side-target-${object.name}-${index}`
                          }
                          className={
                            isSelected
                              ? "full-sky-target selected"
                              : "full-sky-target"
                          }
                          onClick={() => {

                            setSelectedAiObject(
                              object
                            );

                            setSkyMapHighlightedObject(
                              null
                            );

                          }}
                        >

                          <div className="full-sky-target-rank">
                            #{index + 1}
                          </div>

                          <div className="full-sky-target-info">

                            <strong>
                              {object.name}
                            </strong>

                            <span>
                              {object.object_type}
                            </span>

                          </div>

                          <div className="full-sky-target-score">

                            <strong>
                              {object.altitude}°
                            </strong>

                            <span>
                              Altitude
                            </span>

                          </div>

                        </button>

                      );

                    }
                  )}

                </div>


                {/* ===============================================
                    SELECTED TARGET
                    =============================================== */}

                {selectedAiObject && (

                  <div className="full-sky-selected">

                    <span>
                      SELECTED TARGET
                    </span>

                    <h3>
                      {selectedAiObject.name}
                    </h3>

                    <p>
                      {selectedAiObject.object_type}
                    </p>


                    <div className="full-sky-selected-grid">

                      <div>

                        <span>
                          Altitude
                        </span>

                        <strong>
                          {selectedAiObject.altitude}°
                        </strong>

                      </div>


                      <div>

                        <span>
                          Azimuth
                        </span>

                        <strong>
                          {selectedAiObject.azimuth}°
                        </strong>

                      </div>


                      <div>

                        <span>
                          Best Time
                        </span>

                        <strong>

                          {
                            selectedAiObject
                              .best_observation_time ||
                            selectedAiObject.time
                          }

                        </strong>

                      </div>


                      <div>

                        <span>
                          AstroScore
                        </span>

                        <strong>

                          {
                            selectedAiObject.astro_score
                          }

                          /100

                        </strong>

                      </div>

                    </div>


                    <p className="full-sky-ai-hint">

                      This A-MARS target is shown
                      together with the real
                      Skyfield-calculated star field.

                    </p>

                  </div>

                )}

              </aside>

            </div>


          ) : (

            /* ==================================================
               NO DATA
               ================================================== */

            <div className="full-sky-empty">

              <div>
                ◎
              </div>

              <h2>
                No sky map data available
              </h2>

              <p>

                Generate an A-MARS recommendation
                first, then open the Skyfield map.

              </p>

            </div>

          )}

        </div>

      )}

      </div>
    </>

  );
}


export default App;