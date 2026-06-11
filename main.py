import os
import json
import io
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
import pypdf
from dotenv import load_dotenv
import traceback

load_dotenv()

app = Flask(__name__)
CORS(app)  # Membenarkan akses dari antaramuka web

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Mengekstrak teks daripada fail PDF."""
    text = ""
    try:
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"
        return text
    except Exception as e:
        print(f"Error extracting PDF: {e}")
        return ""

@app.route("/generate-quiz", methods=["POST"])
def generate_quiz():
    try:
        # Periksa fail
        if 'file' not in request.files:
            return jsonify({"error": "Tiada fail dimuat naik"}), 400
        
        file = request.files['file']
        num_questions = request.form.get('num_questions', 5)
        difficulty = request.form.get('difficulty', 'Medium')
        
        if file.filename == '':
            return jsonify({"error": "Tiada fail dipilih"}), 400
            
        file_bytes = file.read()
        filename = file.filename.lower()
        extracted_text = ""

        # Baca format
        if filename.endswith(".pdf"):
            extracted_text = extract_text_from_pdf(file_bytes)
        elif filename.endswith(".txt"):
            extracted_text = file_bytes.decode("utf-8")
        else:
            return jsonify({"error": "Sila muat naik fail format PDF atau TXT sahaja."}), 400

        if not extracted_text.strip():
            return jsonify({"error": "Fail kosong atau teks tidak berjaya dibaca."}), 400

        # Hadkan panjang teks
        max_chars = 12000
        if len(extracted_text) > max_chars:
            extracted_text = extracted_text[:max_chars] + "... [Teks dipotong kerana terlalu panjang]"

        # Sediakan Prompt
        prompt = f"""
You are an expert AI Study Companion. Your task is to generate a quiz based on the provided text.
Create exactly {num_questions} questions with a {difficulty} difficulty level.

Provided Text:
-----------------
{extracted_text}
-----------------

Output your response ONLY in valid JSON format matching this schema:
{{
  "quiz": [
    {{
      "question": "string",
      "options": ["string", "string", "string", "string"],
      "correct_answer": "string",
      "explanation": "string"
    }}
  ]
}}

Ensure there are exactly 4 options per question, and the correct_answer matches one of the options exactly.
Do not output any markdown formatting, only the raw JSON.
"""
        
        # Panggil Groq API menggunakan HTTP Requests biasa
        api_key = os.getenv("GROQ_API_KEY")
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "response_format": {"type": "json_object"}
        }
        
        response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
        response.raise_for_status()
        
        response_json = response.json()
        response_content = response_json['choices'][0]['message']['content'].strip()
        
        # Buang format markdown (cth: ```json ... ```) jika Groq memulangkannya
        if response_content.startswith("```json"):
            response_content = response_content[7:]
        elif response_content.startswith("```"):
            response_content = response_content[3:]
        if response_content.endswith("```"):
            response_content = response_content[:-3]
        response_content = response_content.strip()
        
        # Parse JSON
        quiz_data = json.loads(response_content)
        return jsonify(quiz_data)

    except Exception as e:
        print("Error processing request:")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
