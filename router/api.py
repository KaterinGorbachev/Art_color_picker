##--------------------------- 
## API for mobile app 
##---------------------------
from flask import Blueprint, jsonify
from color_service import init_cache
from color_service import color_for_search, pal_colors_info, palettes_to_list

api = Blueprint('api', __name__, url_prefix='/api')


@api.record_once
def setup_cache(state):
    """ Runs once when colorPicker.py calls app.register_blueprint(api):
    binds the API's own cache (color_service.cache) to the app """
    init_cache(state.app)

@api.route("/colors")
def api_colors(): 
    try: 
        data = color_for_search()
        return jsonify({"colors": data})
    except Exception: 
        return jsonify({"error": "Could not get colors"}), 500

@api.route("/palettes")
def api_palettes(): 
    try:
        data = palettes_to_list(pal_colors_info())
        return jsonify({"palletes": data})
    except Exception:
        return jsonify({"error": "Could not get palettes"}), 500
