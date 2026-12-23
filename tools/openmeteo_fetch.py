# from modules.config import get_config
from modules.server import mcp


import openmeteo_requests
import requests_cache
import pandas as pd
from retry_requests import retry


# Setup the Open-Meteo API client with cache and retry on error (done once at import)
cache_session = requests_cache.CachedSession('.cache', expire_after=3600)
retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
openmeteo = openmeteo_requests.Client(session=retry_session)


# WMO weather code descriptions (for documentation; used in advisory output)
WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

# Subset used for heuristic hazard advisories
HAZARD_CODES = {
    56: "Freezing drizzle",
    57: "Dense freezing drizzle",
    66: "Freezing rain",
    67: "Heavy freezing rain",
    75: "Heavy snow",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with heavy hail",
    45: "Fog",
    48: "Depositing rime fog",
}

# Hourly variables requested in a fixed order. The order MUST match the
# Variables(i) indexing below.
HOURLY_VARS = [
    "temperature_2m",
    "apparent_temperature",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
    "wind_gusts_10m",
    "relative_humidity_2m",
    "uv_index",
    "pressure_msl",
]

# Daily variables requested in a fixed order. The order MUST match the
# Variables(i) indexing below.
DAILY_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "apparent_temperature_max",
    "apparent_temperature_min",
    "precipitation_sum",
    "precipitation_hours",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "uv_index_max",
    "sunrise",
    "sunset",
    "weather_code",
]

# Current-conditions variables requested in a fixed order.
CURRENT_VARS = [
    "temperature_2m",
    "apparent_temperature",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
    "wind_gusts_10m",
    "relative_humidity_2m",
    "is_day",
]


@mcp.tool()
def openmeteo_fetch(latitude, longitude):
    """Get a detailed weather forecast from the Open-Meteo API for a given location.
    In order to use this tool, you will need to know the user's location first.
    If you do not know, and have no reliable access to the user's location, directly ask the user.
    Never assume the user's location from timezone or interests.

    Make a single API call that returns current conditions, an hourly forecast
    for the next 24 hours, a 7-day daily forecast, and heuristic advisories
    for extreme weather, precipitation, and hazards. Open-Meteo does not
    publish official government weather alerts; advisories here are
    generated from the forecast data using thresholds.

    The output is ordered so the model can present it top-to-bottom:

    1. **Current conditions** (shown first) — temperature, apparent
       temperature ("feels like"), weather code description, precipitation,
       wind speed, wind gusts, humidity, and day/night flag.

    2. **Location details** — coordinates, elevation, timezone offset.

    3. **Hourly forecast (next 24 hours)** — temperature, apparent
       temperature, precipitation, weather code, wind speed, wind gusts,
       humidity, UV index, and pressure. Falls back to the remaining
       hours of today if fewer than 24 hours of forecast remain.

    4. **Daily forecast (next 7 days)** — daily high/low temperature and
       apparent temperature, total precipitation, hours of precipitation,
       max wind speed, max wind gusts, max UV index, sunrise, sunset,
       and a weather code description for each day.

    5. **Advisories** — generated warnings about:
       - Extreme heat (>= 30 °C) and extreme cold (<= -10 °C)
       - Strong winds (gusts >= 50 km/h)
       - Significant precipitation (>= 20 mm/day or >= 50 mm/week)
       - Heavy rain, snow, thunderstorms, fog, or freezing precipitation

    Args:
        latitude: Latitude of the location in decimal degrees (e.g. 52.52).
        longitude: Longitude of the location in decimal degrees (e.g. 13.41).

    Returns:
        A text summary containing current conditions first, then location
        metadata, the next-24-hour hourly forecast, a 7-day daily forecast,
        and any generated advisories.
    """
    if latitude is None or longitude is None:
        return "Error: both latitude and longitude must be provided."

    # ---------- Single API call: current + hourly + daily ----------
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": ",".join(CURRENT_VARS),
        "hourly": ",".join(HOURLY_VARS),
        "daily": ",".join(DAILY_VARS),
        "timezone": "auto",
        "forecast_days": 7,
    }
    responses = openmeteo.weather_api(url, params=params)
    response = responses[0]

    lines = []

    # ---------- 1. Current conditions (FIRST) ----------
    current = response.Current()
    cur_temp       = current.Variables(0).Value()
    cur_apparent   = current.Variables(1).Value()
    cur_precip     = current.Variables(2).Value()
    cur_code       = int(current.Variables(3).Value())
    cur_wind       = current.Variables(4).Value()
    cur_gusts      = current.Variables(5).Value()
    cur_humidity   = current.Variables(6).Value()
    cur_is_day     = bool(current.Variables(7).Value())

    lines.append("Current conditions")
    lines.append(f"  Temperature: {cur_temp:.1f}°C (feels like {cur_apparent:.1f}°C)")
    lines.append(f"  Conditions: {WMO_CODES.get(cur_code, f'Code {cur_code}')}")
    lines.append(f"  Precipitation: {cur_precip:.1f} mm")
    lines.append(f"  Wind: {cur_wind:.1f} km/h (gusts {cur_gusts:.1f} km/h)")
    lines.append(f"  Humidity: {cur_humidity:.0f}%")
    lines.append(f"  Time of day: {'Day' if cur_is_day else 'Night'}")

    # ---------- 2. Location details ----------
    lat_abs = abs(response.Latitude())
    lon_abs = abs(response.Longitude())
    lat_dir = 'S' if response.Latitude() < 0 else 'N'
    lon_dir = 'W' if response.Longitude() < 0 else 'E'

    lines.append("\nLocation details")
    lines.append(f"  Coordinates: {lat_abs}°{lat_dir} {lon_abs}°{lon_dir}")
    lines.append(f"  Elevation: {response.Elevation()} m asl")
    lines.append(f"  Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")

    # ---------- 3. Hourly forecast (next 24h) ----------
    hourly = response.Hourly()
    times = pd.date_range(
        start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
        end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
        freq=pd.Timedelta(seconds=hourly.Interval()),
        inclusive="left",
    )
    hourly_df = pd.DataFrame({
        "temperature_2m":     hourly.Variables(0).ValuesAsNumpy(),
        "apparent_temp":      hourly.Variables(1).ValuesAsNumpy(),
        "precipitation":      hourly.Variables(2).ValuesAsNumpy(),
        "weather_code":       hourly.Variables(3).ValuesAsNumpy(),
        "wind_speed_10m":     hourly.Variables(4).ValuesAsNumpy(),
        "wind_gusts_10m":     hourly.Variables(5).ValuesAsNumpy(),
        "relative_humidity_2m": hourly.Variables(6).ValuesAsNumpy(),
        "uv_index":           hourly.Variables(7).ValuesAsNumpy(),
        "pressure_msl":       hourly.Variables(8).ValuesAsNumpy(),
    }, index=times)
    hourly_df.index.name = "date"

    # Convert index to local time using the timezone offset reported by Open-Meteo
    utc_offset = response.UtcOffsetSeconds()
    local_index = hourly_df.index.tz_convert("UTC").tz_localize(None) + pd.Timedelta(seconds=utc_offset)
    hourly_df.index = local_index

    # Filter to "next 24 hours from now". If fewer than 24 hours remain
    # (e.g. late in the day), fall back to the rest of today.
    now_local = pd.Timestamp.now(tz="UTC").tz_localize(None) + pd.Timedelta(seconds=utc_offset)
    next_24h = hourly_df[hourly_df.index >= now_local].head(24)
    if next_24h.empty:
        next_24h = hourly_df.head(24)

    lines.append(f"\nHourly forecast (next {len(next_24h)} hours)\n")
    lines.append(next_24h.to_string())

    # ---------- 4. Daily forecast (next 7 days) ----------
    daily = response.Daily()
    daily_times = pd.date_range(
        start=pd.to_datetime(daily.Time(), unit="s", utc=True),
        end=pd.to_datetime(daily.TimeEnd(), unit="s", utc=True),
        freq=pd.Timedelta(seconds=daily.Interval()),
        inclusive="left",
    )
    daily_df = pd.DataFrame({
        "temp_max":         daily.Variables(0).ValuesAsNumpy(),
        "temp_min":         daily.Variables(1).ValuesAsNumpy(),
        "apparent_max":     daily.Variables(2).ValuesAsNumpy(),
        "apparent_min":     daily.Variables(3).ValuesAsNumpy(),
        "precip_sum":       daily.Variables(4).ValuesAsNumpy(),
        "precip_hours":     daily.Variables(5).ValuesAsNumpy(),
        "wind_max":         daily.Variables(6).ValuesAsNumpy(),
        "wind_gust_max":    daily.Variables(7).ValuesAsNumpy(),
        "uv_max":           daily.Variables(8).ValuesAsNumpy(),
        "sunrise":          daily.Variables(9).ValuesAsNumpy(),
        "sunset":           daily.Variables(10).ValuesAsNumpy(),
        "weather_code":     daily.Variables(11).ValuesAsNumpy(),
    }, index=daily_times)
    daily_df.index = daily_df.index.date
    daily_df.index.name = "date"

    lines.append("\nDaily forecast (next 7 days)\n")
    lines.append(daily_df.to_string())

    # ---------- 5. Heuristic advisories ----------
    lines.append("\nAdvisories\n")
    advisories = _build_advisories(hourly_df, daily_df)
    lines.extend(advisories if advisories else ["No significant advisories."])

    return "\n".join(lines)


def _build_advisories(hourly_df, daily_df):
    """Generate heuristic advisories for extreme weather, precipitation, hazards."""
    advisories = []

    # --- Extreme heat / cold ---
    max_t = float(hourly_df["temperature_2m"].max())
    min_t = float(hourly_df["temperature_2m"].min())

    if max_t >= 35:
        advisories.append(f"⚠️ EXTREME HEAT: Peak temperature {max_t:.1f}°C — high heat risk.")
    elif max_t >= 30:
        advisories.append(f"🌡️ Heat advisory: Peak temperature {max_t:.1f}°C.")

    if min_t <= -20:
        advisories.append(f"⚠️ EXTREME COLD: Minimum temperature {min_t:.1f}°C — severe freeze risk.")
    elif min_t <= -10:
        advisories.append(f"❄️ Cold advisory: Minimum temperature {min_t:.1f}°C.")

    # --- Strong winds ---
    max_gust = float(hourly_df["wind_gusts_10m"].max())
    if max_gust >= 70:
        advisories.append(f"⚠️ STRONG WINDS: Gusts up to {max_gust:.0f} km/h — damaging winds possible.")
    elif max_gust >= 50:
        advisories.append(f"💨 Wind advisory: Gusts up to {max_gust:.0f} km/h.")

    # --- Precipitation ---
    total_precip = float(daily_df["precip_sum"].sum())
    max_daily_precip = float(daily_df["precip_sum"].max())

    if max_daily_precip >= 50:
        advisories.append(f"⚠️ HEAVY PRECIPITATION: Up to {max_daily_precip:.1f} mm in a single day — flood risk.")
    elif max_daily_precip >= 20:
        advisories.append(f"🌧️ Precipitation advisory: Up to {max_daily_precip:.1f} mm in a single day.")

    if total_precip >= 100:
        advisories.append(f"⚠️ SIGNIFICANT RAINFALL: {total_precip:.1f} mm expected over the week.")
    elif total_precip >= 50:
        advisories.append(f"🌧️ Significant precipitation: {total_precip:.1f} mm expected over the week.")

    # --- Hazardous weather codes ---
    seen = set()
    for code in list(hourly_df["weather_code"].unique()) + list(daily_df["weather_code"].unique()):
        code = int(code)
        if code in HAZARD_CODES and code not in seen:
            advisories.append(f"⚠️ Hazard: {HAZARD_CODES[code]} expected.")
            seen.add(code)

    return advisories
