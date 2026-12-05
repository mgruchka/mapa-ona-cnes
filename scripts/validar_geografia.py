"""Verifica coordenadas CNES contra a malha municipal do IBGE."""

import json
import math
from pathlib import Path


MALHA = Path(__file__).resolve().parents[1] / "data/malha_sp_ibge.geojson"


def contains_ring(ring, longitude, latitude):
    inside = False
    previous = ring[-1]
    for current in ring:
        x1, y1 = previous
        x2, y2 = current
        if (y1 > latitude) != (y2 > latitude):
            crossing = x1 + (latitude - y1) * (x2 - x1) / (y2 - y1)
            if longitude < crossing:
                inside = not inside
        previous = current
    return inside


def contains_geometry(geometry, longitude, latitude):
    polygons = (geometry["coordinates"] if geometry["type"] == "MultiPolygon"
                else [geometry["coordinates"]])
    for rings in polygons:
        if contains_ring(rings[0], longitude, latitude) and not any(
                contains_ring(hole, longitude, latitude) for hole in rings[1:]):
            return True
    return False


def distance_to_geometry_km(geometry, longitude, latitude):
    polygons = (geometry["coordinates"] if geometry["type"] == "MultiPolygon"
                else [geometry["coordinates"]])
    longitude_scale = 111.32 * math.cos(math.radians(latitude))
    best = math.inf
    for rings in polygons:
        for ring in rings:
            previous = ring[-1]
            for current in ring:
                x1 = (previous[0] - longitude) * longitude_scale
                y1 = (previous[1] - latitude) * 111.32
                x2 = (current[0] - longitude) * longitude_scale
                y2 = (current[1] - latitude) * 111.32
                dx, dy = x2 - x1, y2 - y1
                projection = max(0, min(1, -(x1 * dx + y1 * dy) / (dx * dx + dy * dy))) if dx or dy else 0
                best = min(best, math.hypot(x1 + projection * dx, y1 + projection * dy))
                previous = current
    return best


def municipal_geometries():
    collection = json.loads(MALHA.read_text(encoding="utf-8"))
    return {feature["properties"]["codarea"][:6]: feature["geometry"]
            for feature in collection["features"]}
