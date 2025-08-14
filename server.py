import os
import re
import json
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from firebase_admin import credentials, initialize_app, db
import google.generativeai as genai

# Load environment variables
load_dotenv()

app = Flask(__name__, static_folder='static', template_folder='templates')

# Firebase setup
cred = credentials.Certificate("firebase-adminsdk.json")
initialize_app(cred, {
    'databaseURL': os.getenv('FIREBASE_DB_URL')
})

# Gemini setup
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("models/gemini-1.5-flash-8b-001")

# === ROUTES ===

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/signup')
def signup():
    return render_template('signup.html')


@app.route('/interview')
def interview():
    return render_template('interview.html')

@app.route('/feedback')
def feedback():
    return render_template('feedback.html')

# === ✅ Generate Questions Endpoint ===
@app.route('/api/generate-questions', methods=['POST'])
def generate_questions():
    app.logger.info("Received POST request to /api/generate-questions")

    data = request.json
    job_role = data.get('job_role')
    job_description = data.get('job_description')

    if not job_role or not job_description:
        return jsonify({"error": "Missing job_role or job_description"}), 400

    prompt = f"""
You are an AI interview simulator. 

## TASK: 
Based on the provided job role and description, generate 2-4 unique interview rounds. Each round should test a different skill area.

Each round must include:
- round_number
- round_name
- round_type (Technical, Behavioral, Tools, Domain Knowledge, etc.)
- questions[] (each question with question_number, question, correct_answer, explanation, options[] if MCQ)

Ensure variety and randomness. Different topics in each round.

Return ONLY a JSON object like:
{{
  "interview_rounds": [
    {{
      "round_number": 1,
      "round_name": "Sample Round",
      "round_type": "Technical",
      "questions": [
        {{
          "question_number": 1,
          "question": "Explain X?",
          "correct_answer": "Y",
          "explanation": "Because...",
          "options": ["opt1", "opt2", "opt3", "opt4"] // only if MCQ
        }}
      ]
    }}
  ]
}}

JOB ROLE: {job_role}
JOB DESCRIPTION: {job_description}
    """

    try:
        gemini_response = model.generate_content(prompt)
        raw_response = gemini_response.text.strip()

        json_match = re.search(r'\{.*\}', raw_response, re.DOTALL)
        if not json_match:
            raise ValueError("AI response missing valid JSON block.")

        interview_data = json.loads(json_match.group(0))
        return jsonify(interview_data), 200

    except Exception as e:
        app.logger.error(f"Error generating questions: {str(e)}")
        return jsonify({"error": str(e)}), 500

# === ✅ Submit Interview Answers Endpoint ===
@app.route('/submitInterviewAnswers', methods=['POST'])
def submit_interview_answers():
    app.logger.info("Received POST request to /submitInterviewAnswers")

    data = request.json
    answers = data.get('answers', [])

    feedback_data = []
    total_scores = {
        'grammar_score': 0,
        'tone_score': 0,
        'keyword_use_score': 0,
        'structure_analysis_score': 0
    }

    for answer in answers:
        prompt = f"""
You are an AI interview evaluator.

### TASK:
Evaluate the user's answer to the question, and ONLY return a JSON object exactly in the following format:

{{
  "summary": "short summary text",
  "tips": ["tip 1", "tip 2"],
  "resources": ["resource link 1", "resource link 2"],
  "analysis": {{
    "grammar_score": int (0-100),
    "tone_score": int (0-100),
    "keyword_use_score": int (0-100),
    "structure_analysis_score": int (0-100),
    "overall_performance_score": int (0-100)
  }}
}}

DO NOT include any explanation or extra text outside of JSON.

### Question:
{answer['question']}

### User's Answer:
{answer['answer']}
        """

        try:
            gemini_response = model.generate_content(prompt)
            raw_response = gemini_response.text.strip()

            json_match = re.search(r'\{.*\}', raw_response, re.DOTALL)
            if not json_match:
                raise ValueError("AI response missing valid JSON block.")

            feedback_json = json.loads(json_match.group(0))
            analysis = feedback_json.get('analysis', {})

            for key in total_scores:
                total_scores[key] += analysis.get(key, 0)

            feedback_data.append({
                'question': answer['question'],
                'user_answer': answer['answer'],
                **feedback_json
            })

        except Exception as e:
            app.logger.error(f"Error parsing Gemini response: {str(e)}")
            feedback_data.append({
                'question': answer['question'],
                'user_answer': answer['answer'],
                'summary': "No feedback available.",
                'tips': [],
                'resources': [],
                'analysis': {
                    'grammar_score': 0,
                    'tone_score': 0,
                    'keyword_use_score': 0,
                    'structure_analysis_score': 0,
                    'overall_performance_score': 0
                }
            })

    num_answers = len(answers) or 1
    avg_score = {
        key: round(total_scores[key] / num_answers)
        for key in total_scores
    }
    avg_score['overall_performance_score'] = round(sum(avg_score.values()) / 4)

    # Firebase Push
    try:
        new_ref = db.reference('interviews').push({
            'answers': answers,
            'feedback': feedback_data,
            'average_scores': avg_score
        })
        app.logger.info(f"Interview data pushed to Firebase with key: {new_ref.key}")
    except Exception as e:
        app.logger.error(f"Error pushing data to Firebase: {str(e)}")

    return jsonify({
        'feedback': feedback_data,
        'performance_score': avg_score
    })

# === ✅ API to Get Latest Feedback Data ===
@app.route('/api/feedback', methods=['GET'])
def get_feedback():
    try:
        ref = db.reference('interviews')
        all_feedback = ref.order_by_key().limit_to_last(1).get()

        if not all_feedback:
            return jsonify({'feedback': [], 'performance_score': {}}), 200

        latest_key = list(all_feedback.keys())[0]
        latest_entry = all_feedback[latest_key]

        return jsonify({
            'feedback': latest_entry.get('feedback', []),
            'performance_score': latest_entry.get('average_scores', {})
        }), 200
    except Exception as e:
        app.logger.error(f"Error fetching feedback: {str(e)}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
