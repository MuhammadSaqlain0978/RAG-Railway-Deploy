# // # server.py
import os
import threading
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename

# // # Import your class (put your full UniversityRAGBot in rag_bot.py)
from rag_bot import UniversityRAGBot

# // # Config (Railway will set env vars in project)
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")
ADMIN_KEY = os.getenv("ADMIN_KEY", "dev-admin-key")
DATABASE_FOLDER = os.getenv("DATABASE_FOLDER", "/data/database")
VECTOR_STORE_PATH = os.getenv("VECTOR_STORE_PATH", "/data/vector_store")
MODEL_NAME = os.getenv("MODEL_NAME", "mistral-small-latest")

os.makedirs(DATABASE_FOLDER, exist_ok=True)
os.makedirs(VECTOR_STORE_PATH, exist_ok=True)

app = Flask(__name__)
CORS(app)

bot = UniversityRAGBot(api_key=MISTRAL_API_KEY, model_name=MODEL_NAME)

# // # Try to load existing vector store (if index files present). If not, start background build.
def try_load_or_build():
    # // # If FAISS index exists in VECTOR_STORE_PATH, load it.
    try:
        index_file = os.path.join(VECTOR_STORE_PATH, "index.faiss")
        if os.path.exists(index_file):
            bot.load_university_data(database_folder=DATABASE_FOLDER, vector_store_path=VECTOR_STORE_PATH)
            print("Loaded existing vector store at startup.")
            return
    except Exception as e:
        print("Error loading vector store:", e)

    # Else build in background (so startup doesn't block)
    def build():
        try:
            bot.load_university_data(database_folder=DATABASE_FOLDER, vector_store_path=VECTOR_STORE_PATH)
            print("Background indexing completed.")
        except Exception as e:
            print("Background indexing failed:", e)

    threading.Thread(target=build, daemon=True).start()

try_load_or_build()

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/query", methods=["POST"])
def query():
    data = request.get_json() or {}
    q = data.get("question") or data.get("query")
    if not q:
        return jsonify({"error": "no question provided"}), 400
    if not bot.vector_store:
        return jsonify({"error": "vector store not ready"}), 503
    result = bot.answer_query(q)
    return jsonify(result)

@app.route("/upload", methods=["POST"])
def upload():
    # simple admin check
    key = request.headers.get("x-admin-key") or request.args.get("admin_key")
    if key != ADMIN_KEY:
        return jsonify({"error": "unauthorized"}), 401
    if 'file' not in request.files:
        return jsonify({"error": "no file uploaded"}), 400
    f = request.files['file']
    fname = secure_filename(f.filename)
    save_path = os.path.join(DATABASE_FOLDER, fname)
    f.save(save_path)

    # trigger background reindex (safe short-running)
    def reindex_task():
        try:
            bot.load_university_data(database_folder=DATABASE_FOLDER, vector_store_path=VECTOR_STORE_PATH)
            print("Reindex done after upload.")
        except Exception as e:
            print("Reindex failed:", e)

    threading.Thread(target=reindex_task, daemon=True).start()
    return jsonify({"status": "uploaded, reindex started"}), 202

@app.route("/reindex", methods=["POST"])
def reindex():
    key = request.headers.get("x-admin-key") or request.args.get("admin_key")
    if key != ADMIN_KEY:
        return jsonify({"error": "unauthorized"}), 401

    def reindex_task():
        try:
            bot.load_university_data(database_folder=DATABASE_FOLDER, vector_store_path=VECTOR_STORE_PATH)
            print("Manual reindex completed.")
        except Exception as e:
            print("Manual reindex failed:", e)

    threading.Thread(target=reindex_task, daemon=True).start()
    return jsonify({"status": "reindex started"}), 202

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
