'''
Color service module.

Shared data-access and color-distance functions copied from colorPicker.py,
intended to be imported by the JSON API for the React Native mobile app.

The web application (colorPicker.py) keeps its own copies and does not
depend on this module.

Copyright, All rights reserved, Ekaterina Gorbacheva, Valencia, 2025

'''
# =========================
# Standard library imports
# =========================
import sqlite3
import random
import math
import re

# =========================
# Third-party imports
# =========================
from flask import g
from flask_caching import Cache


DB_PATH = './Colors.db'
HEX_PATTERN = re.compile(r'^#?[0-9A-Fa-f]{6}$')
CACHE_TIMEOUT = 3600  # seconds

# API's own cache, independent from the web cache in colorPicker.py.
# Not bound to an app here - call init_cache(app) once (router/api.py does it
# when the blueprint is registered).
cache = Cache()


def init_cache(app):
    """ Binds the API cache to the Flask app """
    cache.init_app(app, config={'CACHE_TYPE': 'SimpleCache',
                                'CACHE_DEFAULT_TIMEOUT': CACHE_TIMEOUT})


# =========================
# Database helpers
# =========================

def get_db():
    """ Returns the SQLite connection for the current app context.
    Uses the same 'g._database' attribute as colorPicker.py, so the existing
    'close_connection' teardown closes it at the end of the request. """
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
    return db


@cache.memoize(timeout=CACHE_TIMEOUT)
def color_for_search():
    """ Gets from DB info about colors: [{'rgb', 'name', 'category'}].
    Cached for CACHE_TIMEOUT seconds. """
    cursor = get_db().cursor()
    cursor.execute("SELECT rgb, name, category FROM colors;")
    all_data = []
    for item in cursor.fetchall():
        all_data.append({
            'rgb': '#{0:06X}'.format(item[0]),
            'name': item[1],
            'category': item[2],
        })
    return all_data


@cache.memoize(timeout=CACHE_TIMEOUT)
def pal_colors_info():
    """ Gets info from DB about all palettes:
    {palette_number: [{'rgb', 'name', 'cmyk', 'category'}]}.
    Cached for CACHE_TIMEOUT seconds. """
    cursor = get_db().cursor()
    cursor.execute(
        "SELECT palletes_has_colors.palletes_number, palletes_has_colors.colors_rgb, "
        "colors.name, colors.cmyk, colors.category "
        "FROM palletes_has_colors "
        "LEFT JOIN colors ON palletes_has_colors.colors_rgb = colors.rgb;"
    )
    palettes_info = {}
    for item in cursor.fetchall():
        color_info = {
            'rgb': '#{0:06X}'.format(item[1]),
            'name': item[2],
            'cmyk': item[3],
            'category': item[4],
        }
        palettes_info.setdefault(item[0], []).append(color_info)
    return palettes_info


def get_collection(pal):
    """ Gets palettes with specific numbers: {palette_number: colors}.
    Raises KeyError if a number does not exist. """
    all_palettes = pal_colors_info()
    selection = {}
    for item in pal:
        selection[int(item)] = all_palettes[int(item)]
    return selection


def get_palettes(color):
    """ Gets numbers of palettes that contain a color with the given name """
    all_palettes = pal_colors_info()
    selection = []
    for k, colors in all_palettes.items():
        for c in colors:
            if c['name'] == color:
                selection.append(k)
    return selection


# =========================
# Color conversion utilities
# =========================

def hex_to_rgb(hex_code):
    """Converts a hex color string to a tuple of RGB values scaled [0–1]."""
    hex_code = hex_code.lstrip('#')
    r = int(hex_code[0:2], 16) / 255.0
    g = int(hex_code[2:4], 16) / 255.0
    b = int(hex_code[4:6], 16) / 255.0
    return (r, g, b)


def rgb_to_xyz(r, g, b):
    """Converts RGB [0–1] to CIE XYZ."""
    # Apply gamma correction (sRGB)
    def gamma_correct(c):
        return ((c / 12.92) if c <= 0.04045 else (((c + 0.055) / 1.055) ** 2.4))

    r = gamma_correct(r)
    g = gamma_correct(g)
    b = gamma_correct(b)

    # sRGB to XYZ (D65)
    x = r * 0.4124 + g * 0.3576 + b * 0.1805
    y = r * 0.2126 + g * 0.7152 + b * 0.0722
    z = r * 0.0193 + g * 0.1192 + b * 0.9505
    return (x, y, z)


def xyz_to_lab(x, y, z):
    """Converts XYZ to LAB (CIE 1976)."""
    # D65 reference white
    x /= 0.95047
    y /= 1.00000
    z /= 1.08883

    def f(t):
        return t ** (1/3) if t > 0.008856 else (7.787 * t + 16 / 116)

    fx = f(x)
    fy = f(y)
    fz = f(z)

    l = (116 * fy) - 16
    a = 500 * (fx - fy)
    b = 200 * (fy - fz)
    return (l, a, b)


def hex_to_lab(hex_code):
    """Converts a hex string to LAB color."""
    r, g, b = hex_to_rgb(hex_code)
    x, y, z = rgb_to_xyz(r, g, b)
    return xyz_to_lab(x, y, z)


def delta_e_cie1976(lab1, lab2):
    """Returns the Euclidean distance between two LAB colors."""
    return math.sqrt(
        (lab1[0] - lab2[0]) ** 2 +
        (lab1[1] - lab2[1]) ** 2 +
        (lab1[2] - lab2[2]) ** 2
    )


def find_closest_colors(input_hex, color_db, num_results=6):
    """Returns [(delta_e, color)] for the closest colors from DB to the input color."""
    input_lab = hex_to_lab(input_hex)
    distances = []

    for item in color_db:
        db_lab = hex_to_lab(item['rgb'])
        delta_e = delta_e_cie1976(input_lab, db_lab)
        distances.append((delta_e, item))

    distances.sort(key=lambda x: x[0])
    return distances[:num_results]


# =========================
# Helpers for the API
# =========================

def is_hex_color(value):
    """ Returns True if value is a 6-digit hex color, with or without '#' """
    return bool(value) and bool(HEX_PATTERN.match(value))


def search_colors(query, num_results=6):
    """ Searches colors by a hex code or by a part of the name.
    - hex ('#A0522D' or 'A0522D'): returns the closest colors by Delta E
    - text: returns colors whose name contains the text (case-insensitive)
    Returns a list of {'rgb', 'name', 'category'}. """
    query = (query or '').strip()
    if not query:
        return []

    db_colors = color_for_search()

    if is_hex_color(query):
        if not query.startswith('#'):
            query = '#' + query
        return [item[1] for item in find_closest_colors(query, db_colors, num_results)]

    text = query.lower()
    return [c for c in db_colors if text in c['name'].lower()]


def get_random_palettes(k=5):
    """ Returns {palette_number: colors} for k different random palettes """
    palettes = pal_colors_info()
    keys = random.sample(list(palettes.keys()), min(k, len(palettes)))
    return {key: palettes[key] for key in keys}


def palettes_to_list(palettes_dict):
    """ Converts {number: colors} into a JSON-friendly list
    [{'number': n, 'colors': [...]}] sorted by number """
    return [
        {'number': number, 'colors': palettes_dict[number]}
        for number in sorted(palettes_dict)
    ]
