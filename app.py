import json
import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request


app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
DEPARTMENTS_PATH = BASE_DIR / "departments.json"
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
SAMPLE_RESUME = """Yubin Hwang
Master of Finance candidate at Shanghai Advanced Institute of Finance, Shanghai Jiao Tong University.
Business Administration graduate from Korea University.
Korean native speaker, fluent in Chinese and English.
Relevant experience includes:
- Cross-border investment research internship at a China-related venture capital firm.
- Researched Korean market entry opportunities for Chinese companies across AI, data centers, gaming, retail, cosmetics, and F&B.
- Built financial models including comparable company analysis and DCF valuation.
- Drafted investment committee materials and market research reports.
- M&A advisory internship at an accounting firm, supporting valuation and transaction-related analysis.
- Consulting internship experience involving market entry research and business development.
- Experience supporting Korea/China business communication, client meetings, and document translation.
- Current exposure to AI data center business, GPU cluster economics, pricing models, and capital market-related internal materials.
- Strong Excel, financial analysis, industry research, and multilingual communication skills.
"""


class EvaluationError(Exception):
    pass


def load_departments():
    with DEPARTMENTS_PATH.open("r", encoding="utf-8") as file:
        payload = json.load(file)
    return payload["departments"]


def clamp_score(score):
    return max(0, min(100, int(round(score))))


def score_band(score):
    if score >= 90:
        return "Very Strong Fit"
    if score >= 75:
        return "Strong Fit"
    if score >= 60:
        return "Moderate Fit"
    if score >= 40:
        return "Weak Fit"
    return "Poor Fit"


def build_response_schema(category_names):
    category_schema = {
        category_name: {
            "type": "object",
            "properties": {
                "score": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100,
                },
                "explanation": {
                    "type": "string",
                    "minLength": 1,
                },
            },
            "required": ["score", "explanation"],
            "additionalProperties": False,
        }
        for category_name in category_names
    }

    return {
        "type": "object",
        "properties": {
            "category_scores": {
                "type": "object",
                "properties": category_schema,
                "required": category_names,
                "additionalProperties": False,
            },
            "strengths": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "maxItems": 3,
            },
            "gaps": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "maxItems": 3,
            },
            "fit_summary": {
                "type": "string",
                "minLength": 1,
            },
        },
        "required": ["category_scores", "strengths", "gaps", "fit_summary"],
        "additionalProperties": False,
    }


def build_system_prompt():
    return (
        "You are an internal HR demo evaluator. "
        "This tool is only for decision support and must not make final hiring decisions. "
        "Evaluate only job-relevant evidence from the resume text. "
        "Do not use or infer protected or discriminatory attributes such as gender, age, nationality, "
        "marital status, appearance, religion, disability, family status, or health status. "
        "Language ability may be evaluated only when it is relevant to the selected department guidance. "
        "Return strict JSON only that matches the provided schema. "
        "Do not include markdown, labels, or extra commentary."
    )


def build_user_prompt(resume_text, department_name, department_config):
    categories_text = "\n".join(
        f"- {category_name} ({weight}% weight)"
        for category_name, weight in department_config["categories"].items()
    )
    return (
        f"Department: {department_name}\n"
        f"Language evaluation guidance: {department_config.get('language_guidance', '')}\n"
        "Score each category from 0 to 100 based only on the evidence in the resume.\n"
        "Provide short category explanations, 1 to 3 strengths, 1 to 3 potential gaps, and a short fit summary.\n"
        "Do not calculate the final weighted score.\n"
        "Categories:\n"
        f"{categories_text}\n\n"
        "Resume:\n"
        f"{resume_text}"
    )


def extract_response_text(response):
    output_text = getattr(response, "output_text", None)
    if output_text:
        return output_text

    for item in getattr(response, "output", []) or []:
        contents = getattr(item, "content", None)
        if contents is None and isinstance(item, dict):
            contents = item.get("content", [])

        for content in contents or []:
            content_type = getattr(content, "type", None)
            if content_type is None and isinstance(content, dict):
                content_type = content.get("type")

            if content_type == "output_text":
                text_value = getattr(content, "text", None)
                if text_value is None and isinstance(content, dict):
                    text_value = content.get("text")
                if text_value:
                    return text_value

            if content_type == "refusal":
                refusal_text = getattr(content, "refusal", None)
                if refusal_text is None and isinstance(content, dict):
                    refusal_text = content.get("refusal")
                raise EvaluationError(
                    refusal_text
                    or "The AI evaluator declined to score this resume. Please revise the input and try again."
                )

    raise EvaluationError("The AI evaluator did not return usable JSON.")


def validate_evaluation_payload(raw_payload, category_names):
    if not isinstance(raw_payload, dict):
        raise EvaluationError("The AI response was not a valid JSON object.")

    category_scores = raw_payload.get("category_scores")
    strengths = raw_payload.get("strengths")
    gaps = raw_payload.get("gaps")
    fit_summary = raw_payload.get("fit_summary")

    if not isinstance(category_scores, dict):
        raise EvaluationError("The AI response is missing category scores.")
    if not isinstance(strengths, list) or not strengths:
        raise EvaluationError("The AI response is missing strengths.")
    if not isinstance(gaps, list) or not gaps:
        raise EvaluationError("The AI response is missing gaps.")
    if not isinstance(fit_summary, str) or not fit_summary.strip():
        raise EvaluationError("The AI response is missing a fit summary.")

    validated_scores = {}
    for category_name in category_names:
        details = category_scores.get(category_name)
        if not isinstance(details, dict):
            raise EvaluationError(f"The AI response is missing the category '{category_name}'.")

        score = details.get("score")
        explanation = details.get("explanation")

        if not isinstance(score, (int, float)):
            raise EvaluationError(f"The score for '{category_name}' is invalid.")
        if not isinstance(explanation, str) or not explanation.strip():
            raise EvaluationError(f"The explanation for '{category_name}' is invalid.")

        validated_scores[category_name] = {
            "score": clamp_score(score),
            "explanation": explanation.strip(),
        }

    return {
        "category_scores": validated_scores,
        "strengths": [str(item).strip() for item in strengths if str(item).strip()][:3],
        "gaps": [str(item).strip() for item in gaps if str(item).strip()][:3],
        "fit_summary": fit_summary.strip(),
    }


def evaluate_with_openai(resume_text, department_name, department_config):
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise EvaluationError(
            "OPENAI_API_KEY is not set. Please add it to your local environment or Render environment variables."
        )

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise EvaluationError(
            "The OpenAI package is not installed. Run 'pip install -r requirements.txt' and try again."
        ) from exc

    category_names = list(department_config["categories"].keys())
    schema = build_response_schema(category_names)
    client = OpenAI(api_key=api_key)

    try:
        response = client.responses.create(
            model=DEFAULT_MODEL,
            input=[
                {"role": "system", "content": build_system_prompt()},
                {
                    "role": "user",
                    "content": build_user_prompt(resume_text, department_name, department_config),
                },
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "candidate_evaluation",
                    "strict": True,
                    "schema": schema,
                }
            },
        )
    except Exception as exc:
        raise EvaluationError(
            "The OpenAI evaluation request failed. Please check your API key and try again."
        ) from exc

    try:
        raw_payload = json.loads(extract_response_text(response))
    except json.JSONDecodeError as exc:
        raise EvaluationError("The AI response was not valid JSON.") from exc

    return validate_evaluation_payload(raw_payload, category_names)


def calculate_weighted_result(department_config, evaluation):
    breakdown = []
    total = 0.0

    for category_name, weight_percent in department_config["categories"].items():
        details = evaluation["category_scores"].get(category_name, {})
        clamped_score = clamp_score(details.get("score", 0))
        weighted_contribution = round(clamped_score * (weight_percent / 100), 2)
        total += weighted_contribution

        breakdown.append(
            {
                "category": category_name,
                "score": clamped_score,
                "weight_percent": weight_percent,
                "weighted_contribution": weighted_contribution,
                "explanation": details.get("explanation", "No explanation returned."),
            }
        )

    final_score = round(total, 2)
    return {
        "final_score": final_score,
        "score_band": score_band(final_score),
        "category_breakdown": breakdown,
        "strengths": evaluation.get("strengths", []),
        "gaps": evaluation.get("gaps", []),
        "fit_summary": evaluation.get("fit_summary", ""),
    }


@app.route("/")
def index():
    departments = load_departments()
    return render_template(
        "index.html",
        departments=departments,
        sample_resume=SAMPLE_RESUME.strip(),
    )


@app.post("/evaluate")
def evaluate():
    departments = load_departments()
    payload = request.get_json(silent=True) or {}

    department_name = (payload.get("department") or "").strip()
    resume_text = (payload.get("resume_text") or "").strip()

    if not department_name:
        return jsonify({"error": "Please select a department."}), 400

    if department_name not in departments:
        return jsonify({"error": "Selected department was not found."}), 400

    if not resume_text:
        return jsonify({"error": "Please provide resume text before evaluating."}), 400

    if len(resume_text) < 80:
        return jsonify(
            {"error": "Please provide a slightly longer resume sample for the demo evaluation."}
        ), 400

    try:
        evaluation = evaluate_with_openai(
            resume_text=resume_text,
            department_name=department_name,
            department_config=departments[department_name],
        )
    except EvaluationError as exc:
        return jsonify({"error": str(exc)}), 400

    result = calculate_weighted_result(departments[department_name], evaluation)
    result["department"] = department_name
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)
