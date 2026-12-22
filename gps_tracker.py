# ============================================================
# GPS / GEOLOCATION FRAUD DETECTION
# ============================================================

import math
from datetime import datetime

from config import (
    GPS_LOCATION_MISMATCH_SCORE,
    GPS_IMPOSSIBLE_TRAVEL_SCORE,
    GPS_HIGH_DISTANCE_SCORE,
    MAX_TRAVEL_SPEED_KMH,
    GPS_DISTANCE_HIGH_KM,
    GPS_DISTANCE_EXTREME_KM,
    GPS_GEOFENCE_RADIUS_KM,
)


# ============================================================
# SAFE DB WRAPPERS
# ============================================================

def _safe_get_last_customer_location(customer_id):
    try:
        from database import get_last_customer_location
        return get_last_customer_location(customer_id)
    except Exception:
        return None


def _safe_save_customer_location(customer_id, latitude, longitude,
                                 city, transaction_time):
    try:
        from database import save_customer_location
        save_customer_location(
            customer_id=customer_id,
            latitude=latitude,
            longitude=longitude,
            city=city,
            transaction_time=transaction_time
        )
    except Exception:
        pass


# ============================================================
# HAVERSINE
# ============================================================

def haversine_km(lat1, lon1, lat2, lon2):
    """
    Great-circle distance between two points (km).
    """
    R = 6371.0

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2)
        * math.sin(dlambda / 2) ** 2
    )

    return 2 * R * math.asin(math.sqrt(a))


# ============================================================
# EXTRACT GPS
# ============================================================

def _extract_gps(transaction):
    """
    Returns (lat, lon) or (None, None).
    Accepts several field-name conventions.
    """
    if not transaction:
        return None, None

    pairs = [
        ("latitude", "longitude"),
        ("lat", "lon"),
        ("gps_lat", "gps_lon"),
        ("transaction_latitude", "transaction_longitude"),
    ]

    for lat_key, lon_key in pairs:

        if lat_key not in transaction or lon_key not in transaction:
            continue

        lat_raw = transaction.get(lat_key)
        lon_raw = transaction.get(lon_key)

        if lat_raw is None or lon_raw is None:
            continue

        try:
            lat = float(lat_raw)
            lon = float(lon_raw)
        except (TypeError, ValueError):
            continue

        # Sanity-check ranges
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon

    return None, None


# ============================================================
# SCORE
# ============================================================

def calculate_gps_score(transaction, customer_id, profile):
    """
    Compute GPS-based fraud score (0-100).
    """

    lat, lon = _extract_gps(transaction)

    # --------------------------------------------------------
    # NO GPS → NEUTRAL
    # --------------------------------------------------------

    if lat is None or lon is None:
        return {
            "gps_score": 0,
            "gps_reasons": [],
            "latitude": None,
            "longitude": None,
            "distance_from_usual_km": None,
            "distance_from_last_km": None,
            "impossible_travel": False
        }

    reasons = []
    score = 0

    result = {
        "gps_score": 0,
        "gps_reasons": reasons,
        "latitude": lat,
        "longitude": lon,
        "distance_from_usual_km": None,
        "distance_from_last_km": None,
        "impossible_travel": False
    }

    # --------------------------------------------------------
    # 1. DISTANCE FROM CUSTOMER'S USUAL LOCATION
    # --------------------------------------------------------

    usual_lat = None
    usual_lon = None

    if profile is not None:
        usual_lat = profile.get("usual_latitude")
        usual_lon = profile.get("usual_longitude")

    if usual_lat is not None and usual_lon is not None:
        try:
            d = haversine_km(
                float(usual_lat), float(usual_lon),
                lat, lon
            )
            result["distance_from_usual_km"] = round(d, 2)

            if d > GPS_DISTANCE_EXTREME_KM:
                score += GPS_LOCATION_MISMATCH_SCORE
                reasons.append(
                    f"GPS extreme distance from usual location: "
                    f"{d:.1f} km"
                )
            elif d > GPS_DISTANCE_HIGH_KM:
                score += 15
                reasons.append(
                    f"GPS far from usual location: {d:.1f} km"
                )
            elif d > GPS_GEOFENCE_RADIUS_KM:
                score += 8
                reasons.append(
                    f"GPS outside usual geofence: {d:.1f} km"
                )
        except (TypeError, ValueError):
            pass

    # --------------------------------------------------------
    # 2. IMPOSSIBLE TRAVEL (distance from last txn / time)
    # --------------------------------------------------------

    last = _safe_get_last_customer_location(customer_id)

    if last is not None:
        try:
            last_lat = float(last["latitude"])
            last_lon = float(last["longitude"])
            last_time_str = last["transaction_time"]

            d = haversine_km(last_lat, last_lon, lat, lon)
            result["distance_from_last_km"] = round(d, 2)

            last_time = None

            try:
                last_time = datetime.fromisoformat(str(last_time_str))
            except ValueError:
                last_time = None

            txn_time = transaction.get("transaction_time")

            if txn_time is not None and hasattr(txn_time, "to_pydatetime"):
                txn_time = txn_time.to_pydatetime()

            if last_time is not None and txn_time is not None:
                try:
                    dt_hours = abs(
                        (txn_time - last_time).total_seconds()
                    ) / 3600.0

                    if dt_hours > 0:
                        speed = d / dt_hours

                        if speed > MAX_TRAVEL_SPEED_KMH:
                            score += GPS_IMPOSSIBLE_TRAVEL_SCORE
                            result["impossible_travel"] = True
                            reasons.append(
                                f"Impossible travel: {d:.1f} km in "
                                f"{dt_hours:.2f} h "
                                f"(~{speed:.0f} km/h)"
                            )
                        elif d > GPS_DISTANCE_HIGH_KM:
                            score += GPS_HIGH_DISTANCE_SCORE
                            reasons.append(
                                f"Large jump from previous location: "
                                f"{d:.1f} km"
                            )
                except Exception:
                    pass
        except (TypeError, ValueError, KeyError):
            pass

    result["gps_score"] = min(score, 100)

    return result


# ============================================================
# RECORD LOCATION FOR BASELINE
# ============================================================

def record_location(transaction, customer_id):
    """
    Persist the GPS location for future comparisons.
    """
    lat, lon = _extract_gps(transaction)

    if lat is None or lon is None:
        return

    _safe_save_customer_location(
        customer_id=customer_id,
        latitude=lat,
        longitude=lon,
        city=str(transaction.get("location", "")),
        transaction_time=str(transaction.get("transaction_time", ""))
    )