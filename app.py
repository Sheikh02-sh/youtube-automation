import shutil
from flask import Flask, jsonify, render_template

import config
from routes.generation_routes import bp as generation_bp
from routes.video_routes import bp as video_bp
from routes.youtube_routes import bp as youtube_bp


def create_app():
    app = Flask(__name__)
    app.register_blueprint(generation_bp)
    app.register_blueprint(video_bp)
    app.register_blueprint(youtube_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Internal server error. See the terminal running app.py."}), 500

    return app


if __name__ == "__main__":
    print("=" * 60)
    print(" AI YouTube Shorts Automation Tool")
    print("=" * 60)
    print(" FFmpeg  :", "OK" if shutil.which(config.FFMPEG_BIN) else "NOT FOUND - install FFmpeg and add to PATH")
    print(" Pixabay :", "key set" if config.PIXABAY_API_KEY else "MISSING PIXABAY_API_KEY in .env")
    print(f" Open    : http://localhost:{config.PORT}")
    print("=" * 60)
    create_app().run(host=config.HOST, port=config.PORT, debug=False, threaded=True)
