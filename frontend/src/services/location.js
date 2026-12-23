
const NOMINATIM_URL =
  "https://nominatim.openstreetmap.org/search";

/* ============================================================
   LOCATION SEARCH
   ============================================================ */

export async function searchLocation(query) {
  if (!query || query.trim().length < 2) {
    return [];
  }

  const url =
    `${NOMINATIM_URL}?q=${encodeURIComponent(query)}` +
    `&format=json&limit=5&addressdetails=1`;

  const response = await fetch(url, {
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Unable to search location");
  }

  const data = await response.json();

  return data.map((item) => ({
    name: item.display_name,
    latitude: Number(item.lat),
    longitude: Number(item.lon),
  }));
}


/* ============================================================
   CURRENT LOCATION
   ============================================================ */

// Store the last reliable location.
// This prevents a poor reading from replacing
// a previously accurate location.

let lastGoodLocation = null;


export function getCurrentLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(
        new Error(
          "Geolocation is not supported by this browser."
        )
      );
      return;
    }

    let watchId = null;
    let bestPosition = null;
    let finished = false;


    /* ========================================================
       FINISH WITH RELIABLE LOCATION
       ======================================================== */

    const finishWithLocation = (position) => {
      if (finished) {
        return;
      }

      finished = true;

      clearTimeout(overallTimeout);

      if (watchId !== null) {
        navigator.geolocation.clearWatch(watchId);
      }

      const latitude = position.coords.latitude;
      const longitude = position.coords.longitude;
      const accuracy = position.coords.accuracy;

      lastGoodLocation = {
        latitude,
        longitude,
        accuracy,
      };

      console.log(
        "Reliable current location:",
        latitude,
        longitude
      );

      console.log(
        "Reliable location accuracy:",
        accuracy,
        "meters"
      );

      resolve(lastGoodLocation);
    };


    /* ========================================================
       OVERALL TIMEOUT
       ======================================================== */

    const overallTimeout = setTimeout(() => {
      if (finished) {
        return;
      }

      // Accept a newly obtained location only if
      // its accuracy is 200 metres or better.

      if (
        bestPosition &&
        bestPosition.coords.accuracy <= 200
      ) {
        finishWithLocation(bestPosition);
        return;
      }


      // Keep the previous reliable location
      // if a new accurate location is unavailable.

      if (lastGoodLocation) {
        finished = true;

        if (watchId !== null) {
          navigator.geolocation.clearWatch(watchId);
        }

        console.log(
          "No new reliable location."
        );

        console.log(
          "Keeping previous location:",
          lastGoodLocation.latitude,
          lastGoodLocation.longitude
        );

        console.log(
          "Previous location accuracy:",
          lastGoodLocation.accuracy,
          "meters"
        );

        resolve(lastGoodLocation);
        return;
      }


      // No reliable location has ever been obtained.

      finished = true;

      if (watchId !== null) {
        navigator.geolocation.clearWatch(watchId);
      }

      reject(
        new Error(
          "Unable to determine an accurate current location."
        )
      );
    }, 30000);


    /* ========================================================
       LOCATION UPDATE
       ======================================================== */

    const handlePosition = (position) => {
      if (finished) {
        return;
      }

      const latitude = position.coords.latitude;
      const longitude = position.coords.longitude;
      const accuracy = position.coords.accuracy;

      console.log(
        "Location update:",
        latitude,
        longitude
      );

      console.log(
        "Location accuracy:",
        accuracy,
        "meters"
      );


      // Do not allow inaccurate readings to reach the UI.
      // Example: 50,000 metres = 50 km.

      if (accuracy > 200) {
        console.log(
          "Keeping current UI location. New reading is not accurate enough:",
          accuracy,
          "meters"
        );

        return;
      }


      // A reliable location has been received.

      bestPosition = position;

      finishWithLocation(bestPosition);
    };


    /* ========================================================
       LOCATION ERROR
       ======================================================== */

    const handleError = (error) => {
      console.error(
        "Geolocation error:",
        error
      );

      // Permission denied is a permanent error
      // for this request, so stop immediately.

      if (
        error.code === error.PERMISSION_DENIED &&
        !finished
      ) {
        finished = true;

        clearTimeout(overallTimeout);

        if (watchId !== null) {
          navigator.geolocation.clearWatch(watchId);
        }

        reject(
          new Error(
            "Location permission was denied."
          )
        );

        return;
      }

      // POSITION_UNAVAILABLE and TIMEOUT are temporary.
      // Keep watching for another location update.
    };


    /* ========================================================
       START WATCHING LOCATION
       ======================================================== */

    watchId = navigator.geolocation.watchPosition(
      handlePosition,
      handleError,
      {
        enableHighAccuracy: true,
        maximumAge: 0,
        timeout: 30000,
      }
    );
  });
}