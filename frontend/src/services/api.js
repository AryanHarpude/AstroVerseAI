const API_BASE_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

// ============================================================
// AUTH TOKEN HELPERS
// ============================================================

// Store JWT token after successful login.
export function saveAccessToken(token) {
  if (!token) {
    throw new Error("Access token is required.");
  }

  localStorage.setItem("astroverse_access_token", token);
}

// Get saved JWT token.
export function getAccessToken() {
  return localStorage.getItem("astroverse_access_token");
}

// Clear JWT token during logout.
export function clearAccessToken() {
  localStorage.removeItem("astroverse_access_token");
}

// ============================================================
// COMMON API HELPER
// ============================================================

async function apiRequest(endpoint, options = {}) {
  try {
    const token = getAccessToken();

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,

      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",

        // Attach JWT token when available.
        ...(token
          ? { Authorization: `Bearer ${token}` }
          : {}),

        // Allow custom headers to override defaults.
        ...(options.headers || {}),
      },
    });

    const contentType =
      response.headers.get("content-type") || "";

    let data = null;

    if (contentType.includes("application/json")) {
      data = await response.json().catch(() => null);
    } else {
      data = await response.text().catch(() => "");
    }

    if (!response.ok) {
      let message = "API request failed.";

      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (data?.detail) {
        message = JSON.stringify(data.detail);
      } else if (
        typeof data === "string" &&
        data.trim()
      ) {
        message = data;
      } else {
        message =
          `Request failed with status ${response.status}.`;
      }

      // Remove an invalid/expired saved token.
      if (response.status === 401 && token) {
        clearAccessToken();
      }

      throw new Error(message);
    }

    return data;
  } catch (error) {
    console.error(`API error (${endpoint}):`, error);
    throw error;
  }
}

// ============================================================
// AUTHENTICATION API
// ============================================================

// Register a new user.
// Backend route: POST /users/
export async function registerUser(userData) {
  return apiRequest("/users/", {
    method: "POST",
    body: JSON.stringify(userData),
  });
}

// Login user.
// Backend expects: { email, password }
// Backend route: POST /users/login
export async function loginUser(email, password) {
  const response = await apiRequest("/users/login", {
    method: "POST",

    body: JSON.stringify({
      email,
      password,
    }),
  });

  if (response?.access_token) {
    saveAccessToken(response.access_token);
  }

  return response;
}

// Get currently logged-in user's profile.
export async function getCurrentUser() {
  return apiRequest("/users/me", {
    method: "GET",
  });
}

// Logout user from the frontend.
export function logoutUser() {
  clearAccessToken();
}

// Update currently logged-in user's profile.
export async function updateCurrentUser(userData) {
  return apiRequest("/users/me", {
    method: "PUT",
    body: JSON.stringify(userData),
  });
}

// Delete currently logged-in user's account.
// Call only after explicit user confirmation.
export async function deleteCurrentUser() {
  const result = await apiRequest("/users/me", {
    method: "DELETE",
  });

  clearAccessToken();

  return result;
}

// ============================================================
// GENERATE RECOMMENDATIONS
// ============================================================

export async function getRecommendations(data) {
  return apiRequest("/stargazing/recommend", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// ============================================================
// GET ALL OBSERVATION HISTORY
// ============================================================

export async function getObservationHistory() {
  return apiRequest("/stargazing/history", {
    method: "GET",
  });
}

// ============================================================
// GET ONE OBSERVATION SESSION
// ============================================================

export async function getHistorySession(sessionId) {
  if (!sessionId) {
    throw new Error("Session ID is required.");
  }

  return apiRequest(
    `/stargazing/history/session/${encodeURIComponent(sessionId)}`,
    {
      method: "GET",
    }
  );
}

// ============================================================
// GET ONE HISTORY RECORD
// ============================================================

export async function getHistoryRecord(id) {
  if (!id) {
    throw new Error("History record ID is required.");
  }

  return apiRequest(
    `/stargazing/history/${encodeURIComponent(id)}`,
    {
      method: "GET",
    }
  );
}

// ============================================================
// GET STORED STARGAZING DATA
// ============================================================

export async function getStargazingData() {
  return apiRequest("/stargazing/", {
    method: "GET",
  });
}

// ============================================================
// GET REAL SKYFIELD SKY MAP DATA
// ============================================================

export async function getSkyfieldMap({
  latitude,
  longitude,
  date,
  hour = 21,
  timezone_offset_hours = 5.5,
}) {
  // ----------------------------------------------------------
  // VALIDATION
  // ----------------------------------------------------------

  if (!Number.isFinite(Number(latitude))) {
    throw new Error("Invalid latitude.");
  }

  if (!Number.isFinite(Number(longitude))) {
    throw new Error("Invalid longitude.");
  }

  if (!date) {
    throw new Error("Observation date is required.");
  }

  if (
    !Number.isFinite(Number(hour)) ||
    Number(hour) < 0 ||
    Number(hour) > 23
  ) {
    throw new Error("Hour must be between 0 and 23.");
  }

  if (!Number.isFinite(Number(timezone_offset_hours))) {
    throw new Error("Invalid timezone offset.");
  }

  // ----------------------------------------------------------
  // QUERY PARAMETERS
  // ----------------------------------------------------------

  const params = new URLSearchParams({
    date: String(date),
    latitude: String(Number(latitude)),
    longitude: String(Number(longitude)),
    hour: String(Number(hour)),

    // Backend expects timezone_offset_hours.
    timezone_offset_hours: String(
      Number(timezone_offset_hours)
    ),
  });

  // ----------------------------------------------------------
  // CALL FASTAPI SKY-MAP ENDPOINT
  // ----------------------------------------------------------

  return apiRequest(
    `/stargazing/sky-map?${params.toString()}`,
    {
      method: "GET",
    }
  );
}