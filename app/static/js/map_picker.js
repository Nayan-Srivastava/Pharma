(function () {
  var DEFAULT_LAT = 26.8467; // Lucknow, UP
  var DEFAULT_LNG = 80.9462;

  function parseCoordsFromUrl(url) {
    if (!url) return null;
    var m = url.match(/[?&](?:q|query|ll)=(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/);
    if (m) {
      return [parseFloat(m[1]), parseFloat(m[2])];
    }
    var m2 = url.match(/@(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/);
    if (m2) {
      return [parseFloat(m2[1]), parseFloat(m2[2])];
    }
    return null;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var toggleBtn = document.getElementById("toggle-map-picker");
    var panel = document.getElementById("map-picker-panel");
    var mapInput = document.getElementById("map_url");
    var statusEl = document.getElementById("map-status");
    var searchInput = document.getElementById("map-search-input");
    var searchBtn = document.getElementById("map-search-btn");
    var gpsBtn = document.getElementById("map-gps-btn");

    if (!toggleBtn || !panel || !mapInput) return;

    var map = null;
    var marker = null;

    function setLocation(lat, lng, zoom) {
      var fixedLat = lat.toFixed(6);
      var fixedLng = lng.toFixed(6);
      mapInput.value = "https://www.google.com/maps?q=" + fixedLat + "," + fixedLng;
      if (statusEl) {
        statusEl.textContent = "Marked location: " + fixedLat + ", " + fixedLng + " (click Save Store Details below to publish).";
      }
      if (map) {
        if (!marker) {
          marker = L.marker([lat, lng], { draggable: true }).addTo(map);
          marker.on("dragend", function (ev) {
            var pos = ev.target.getLatLng();
            setLocation(pos.lat, pos.lng);
          });
        } else {
          marker.setLatLng([lat, lng]);
        }
        if (zoom) {
          map.setView([lat, lng], zoom);
        }
      }
    }

    function initMap() {
      if (map || typeof L === "undefined") return;
      var existing = parseCoordsFromUrl(mapInput.value);
      var startLat = existing ? existing[0] : DEFAULT_LAT;
      var startLng = existing ? existing[1] : DEFAULT_LNG;
      var startZoom = existing ? 16 : 12;

      map = L.map("store-map").setView([startLat, startLng], startZoom);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors"
      }).addTo(map);

      if (existing) {
        setLocation(existing[0], existing[1]);
      }

      map.on("click", function (e) {
        setLocation(e.latlng.lat, e.latlng.lng);
      });
    }

    toggleBtn.addEventListener("click", function () {
      var isHidden = panel.hasAttribute("hidden");
      if (isHidden) {
        panel.removeAttribute("hidden");
        toggleBtn.textContent = "Hide Map";
        initMap();
        if (map) {
          setTimeout(function () { map.invalidateSize(); }, 80);
        }
      } else {
        panel.setAttribute("hidden", "");
        toggleBtn.textContent = "Add / Mark on Map";
      }
    });

    if (searchBtn && searchInput) {
      searchBtn.addEventListener("click", function () {
        var q = searchInput.value.trim();
        if (!q) return;
        statusEl.textContent = "Searching...";
        fetch("https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + encodeURIComponent(q))
          .then(function (r) { return r.json(); })
          .then(function (results) {
            if (results && results.length > 0) {
              var lat = parseFloat(results[0].lat);
              var lng = parseFloat(results[0].lon);
              setLocation(lat, lng, 16);
            } else {
              statusEl.textContent = "Area not found. Try a broader city/locality name or tap directly on the map.";
            }
          })
          .catch(function () {
            statusEl.textContent = "Could not search right now. You can tap directly on the map.";
          });
      });
    }

    if (gpsBtn) {
      gpsBtn.addEventListener("click", function () {
        if (!navigator.geolocation) {
          statusEl.textContent = "GPS is not supported in this browser. Tap on the map instead.";
          return;
        }
        statusEl.textContent = "Getting current GPS location...";
        navigator.geolocation.getCurrentPosition(
          function (pos) {
            setLocation(pos.coords.latitude, pos.coords.longitude, 17);
          },
          function () {
            statusEl.textContent = "Could not read GPS location. Please allow location access or tap on the map.";
          },
          { enableHighAccuracy: true, timeout: 10000 }
        );
      });
    }
  });
})();
