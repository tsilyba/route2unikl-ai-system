# backend/services/assessment_providers.py
"""
AI assessment question providers (Student Batch 2). SEPARATE from the OCR configuration (services/ocr_providers.py).

Configuration (server environment only; never VITE_*):
  ROUTE2UNIKL_ASSESSMENT_PROVIDER   exactly one of PROVIDERS, or unset (= no question generation)
  ROUTE2UNIKL_ASSESSMENT_MODEL      the exact model to request (external providers); there is NO default model
  OPENAI_API_KEY / OLLAMA_API_KEY   the provider key (backend/.env or the server environment)

Rules:
  * Exactly one provider per process. There is no fallback chain, no retry with another model and no static
    fallback questions: a failure is reported as a failure.
  * The model that answered must be the model that was requested (a dated snapshot of it is accepted for OpenAI);
    anything else is refused as a silent substitution.
  * Gemini / Gemma through the Gemini API is NOT permitted for the student-facing assessment: its terms require
    users to be 18 or older (the same restriction as the OCR policy). It cannot be configured.
  * `synthetic_demo` is a fixed, server-held bank of demonstration questions (no AI, no network), available only
    in Firebase emulator mode. Its sessions and scores are labelled as a demonstration everywhere.
  * Choosing an external provider and model for students is an owner decision (provider terms for under-18 users,
    privacy, cost). Nothing here selects one.
"""
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")   # keys stay in backend/.env (never overrides the shell)

logger = logging.getLogger(__name__)

PROVIDER_ENV = "ROUTE2UNIKL_ASSESSMENT_PROVIDER"
MODEL_ENV = "ROUTE2UNIKL_ASSESSMENT_MODEL"
SYNTHETIC, OPENAI, OLLAMA, GEMINI = "synthetic_demo", "openai", "ollama_cloud", "gemini"
OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"
OLLAMA_BASE_URL_ENV = "OLLAMA_BASE_URL"
OLLAMA_DEFAULT_BASE = "https://api.ollama.com"
TIMEOUT_SECONDS = 45.0
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}")
_KEY = re.compile(r"[!-~]{20,256}")


class Policy(NamedTuple):
    provider_id: str
    label: str
    external: bool
    student_use_permitted: bool
    emulator_only: bool
    key_env: Optional[str]
    note: str


POLICIES = {
    SYNTHETIC: Policy(SYNTHETIC, "Synthetic demonstration questions (no AI)", False, True, True, None,
                      "Fixed server-held questions for local development and demonstration only."),
    OPENAI: Policy(OPENAI, "OpenAI API", True, True, False, "OPENAI_API_KEY",
                   "Owner decision: configure only after reviewing the provider's terms for users under 18."),
    OLLAMA: Policy(OLLAMA, "Ollama Cloud", True, True, False, "OLLAMA_API_KEY",
                   "Owner decision: configure only after reviewing the provider's terms for users under 18."),
    GEMINI: Policy(GEMINI, "Google Gemini API (Gemma / Gemini)", True, False, False, None,
                   "Not permitted for students: the Gemini API terms require users to be 18 or older."),
}
PROVIDERS = (SYNTHETIC, OPENAI, OLLAMA)            # configurable values (Gemini is listed only to be refused)


class ProviderError(Exception):
    """code: not_configured | not_permitted | unavailable | invalid_output | model_mismatch"""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Configuration(NamedTuple):
    provider_id: Optional[str]
    model: Optional[str]
    ready: bool
    reason: Optional[str]          # None when ready


def configuration(emulator: bool) -> Configuration:
    """The configured provider from the server environment. Never raises; never returns a key."""
    provider = os.environ.get(PROVIDER_ENV, "")
    model = os.environ.get(MODEL_ENV, "")
    if not provider:
        return Configuration(None, None, False, "not_configured")
    if provider == GEMINI:
        return Configuration(GEMINI, None, False, "not_permitted")
    if provider not in PROVIDERS:
        return Configuration(None, None, False, "not_configured")
    policy = POLICIES[provider]
    if not policy.student_use_permitted:
        return Configuration(provider, None, False, "not_permitted")
    if policy.emulator_only and not emulator:
        return Configuration(provider, None, False, "not_permitted")
    if not policy.external:
        return Configuration(provider, "synthetic-question-bank-v1", True, None)
    # Google's hosted models are never requested through another provider's name (Gemma weights on Ollama are fine).
    if not _MODEL_NAME.fullmatch(model) or "gemini" in model.lower() or ("gemma" in model.lower() and provider != OLLAMA):
        return Configuration(provider, None, False, "not_configured")
    if not _KEY.fullmatch(os.environ.get(policy.key_env, "")):
        return Configuration(provider, model, False, "not_configured")
    return Configuration(provider, model, True, None)


def _model_matches(requested: str, returned: Any) -> bool:
    return isinstance(returned, str) and (returned == requested or returned.startswith(requested + "-"))


async def generate(provider_id: str, model: str, prompt: str) -> Tuple[Dict[str, Any], str]:
    """(parsed JSON object, model that answered) from ONE external request. Raises ProviderError."""
    policy = POLICIES[provider_id]
    key = os.environ.get(policy.key_env or "", "")
    if provider_id == OPENAI:
        url, headers = OPENAI_ENDPOINT, {"Authorization": f"Bearer {key}"}
        body = {"model": model, "temperature": 0.4, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": "Return only one JSON object that follows the instructions."},
                             {"role": "user", "content": prompt}]}
    elif provider_id == OLLAMA:
        url = os.environ.get(OLLAMA_BASE_URL_ENV, OLLAMA_DEFAULT_BASE).rstrip("/") + "/api/chat"
        headers = {"Authorization": f"Bearer {key}"}
        body = {"model": model, "stream": False, "format": "json",
                "messages": [{"role": "system", "content": "Return only one JSON object that follows the instructions."},
                             {"role": "user", "content": prompt}]}
    else:
        raise ProviderError("not_configured")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.post(url, headers=headers, json=body)
    except Exception as exc:                       # never log the message: it can contain the request
        logger.warning("Assessment provider %s request failed: %s", provider_id, type(exc).__name__)
        raise ProviderError("unavailable") from None
    if response.status_code != 200:
        logger.warning("Assessment provider %s returned HTTP %s", provider_id, response.status_code)
        raise ProviderError("unavailable")
    try:
        data = response.json()
        if provider_id == OPENAI:
            returned, text = data.get("model"), data["choices"][0]["message"]["content"]
        else:
            returned, text = data.get("model"), data["message"]["content"]
        parsed = json.loads(text)
    except Exception:
        raise ProviderError("invalid_output") from None
    if not _model_matches(model, returned):
        logger.warning("Assessment provider %s answered with a different model", provider_id)
        raise ProviderError("model_mismatch")
    if not isinstance(parsed, dict):
        raise ProviderError("invalid_output")
    return parsed, returned


# ------------------------------------------------------------------------------------------------ synthetic bank
# Fixed demonstration questions (MQF C1 knowledge, C2 cognitive skills, C3 practical skills), written for SPM-level
# students. They are NOT a validated instrument; scores from them are labelled as a demonstration.
def _q(skill: str, domain: str, question: str, options: List[str], correct: int, explanation: str) -> Dict[str, Any]:
    return {"skill": skill, "mqf_domain": domain, "question": question, "options": options, "correct_index": correct,
            "explanation": explanation}


GENERAL_BANK = [
    _q("numerical_reasoning", "C2", "A shirt costs RM40 and is sold at 25% off. What is the sale price?",
       ["RM10", "RM30", "RM35", "RM50"], 1, "25% of RM40 is RM10, so the price is RM30."),
    _q("logical_reasoning", "C2", "What is the next number in the sequence 3, 6, 12, 24, ...?",
       ["30", "36", "48", "60"], 2, "Each number doubles the one before it."),
    _q("verbal_reasoning", "C2", "'Reluctant' is closest in meaning to which word?",
       ["Eager", "Unwilling", "Angry", "Careful"], 1, "Reluctant means unwilling or hesitant."),
    _q("numerical_reasoning", "C2", "A bus travels 120 km in 2 hours. What is its average speed?",
       ["40 km/h", "60 km/h", "80 km/h", "240 km/h"], 1, "120 km divided by 2 hours is 60 km/h."),
    _q("logical_reasoning", "C2", "All club members wear a badge. Aina wears a badge. What can be concluded?",
       ["Aina is a club member", "Aina is not a club member", "Nothing certain about Aina's membership",
        "Every badge wearer is a member"], 2, "Others may also wear badges, so membership is not certain."),
    _q("practical_problem_solving", "C3", "Your group project file will not open the night before submission. "
       "What is the best first step?", ["Start the whole project again", "Check for a backup or an earlier saved "
       "version", "Submit nothing", "Wait until the morning"], 1, "Recovering a saved version is fastest and safest."),
    _q("numerical_reasoning", "C2", "In a class of 30 students, 12 are boys. What fraction are girls?",
       ["2/5", "1/2", "3/5", "2/3"], 2, "18 of 30 students are girls, which is 3/5."),
    _q("verbal_reasoning", "C2", "Which sentence is written correctly?",
       ["She don't like durian.", "She doesn't likes durian.", "She doesn't like durian.", "She not like durian."],
       2, "'Doesn't' is followed by the base form 'like'."),
    _q("logical_reasoning", "C2", "If today is Wednesday, what day will it be 10 days from now?",
       ["Friday", "Saturday", "Sunday", "Monday"], 1, "10 days is one week and 3 days: Wednesday + 3 = Saturday."),
    _q("practical_problem_solving", "C3", "You must study for three tests in two days. What is the most effective plan?",
       ["Study only the easiest subject", "Divide the time by test date and difficulty", "Study all night before "
        "each test", "Skip the hardest subject"], 1, "Planning by date and difficulty uses the time best."),
]

FIELD_BANK = {
    "Computing & Digital Technology": [
        _q("field_knowledge", "C1", "Which part of a computer temporarily holds data that is being worked on?",
           ["Hard disk", "RAM", "Monitor", "Keyboard"], 1, "RAM is the computer's short-term working memory."),
        _q("logical_reasoning", "C2", "A program adds 2 to a number three times, starting from 5. What is the result?",
           ["7", "9", "11", "15"], 2, "5 + 2 + 2 + 2 = 11."),
        _q("practical_problem_solving", "C3", "A website loads slowly only on your phone. What should you check first?",
           ["Buy a new phone", "The phone's internet connection", "The website's colours", "Your password"], 1,
           "A device-specific slowdown usually points to its connection."),
    ],
    "Engineering & Technology": [
        _q("field_knowledge", "C1", "What is the SI unit of electric current?", ["Volt", "Ohm", "Ampere", "Watt"], 2,
           "Electric current is measured in amperes."),
        _q("numerical_reasoning", "C2", "A 12 V supply drives a current of 2 A through a resistor. What is its resistance?",
           ["3 ohm", "6 ohm", "10 ohm", "24 ohm"], 1, "R = V / I = 12 / 2 = 6 ohm."),
        _q("practical_problem_solving", "C3", "A machine part keeps overheating. What is a sensible first check?",
           ["Paint it", "Lubrication and cooling", "Run it faster", "Ignore it"], 1,
           "Friction and poor cooling are common causes of overheating."),
    ],
    "Aviation, Automotive & Transportation": [
        _q("field_knowledge", "C1", "Which force lifts an aircraft's wings upwards?", ["Drag", "Thrust", "Lift", "Weight"],
           2, "Lift acts upwards on the wings."),
        _q("numerical_reasoning", "C2", "A car uses 8 litres of fuel per 100 km. How much fuel does 250 km need?",
           ["16 L", "20 L", "25 L", "32 L"], 1, "250 / 100 x 8 = 20 litres."),
        _q("practical_problem_solving", "C3", "A car's warning light shows low tyre pressure. What should be done?",
           ["Keep driving fast", "Check and inflate the tyre", "Turn off the light", "Wash the car"], 1,
           "Low pressure is unsafe and should be corrected."),
    ],
    "Marine & Maritime": [
        _q("field_knowledge", "C1", "What does a ship's compass mainly help the crew to find?",
           ["Water depth", "Direction", "Speed", "Weather"], 1, "A compass shows direction."),
        _q("numerical_reasoning", "C2", "A ship sails at 15 knots for 4 hours. How far does it travel?",
           ["19 nautical miles", "45 nautical miles", "60 nautical miles", "75 nautical miles"], 2,
           "Distance = speed x time = 15 x 4 = 60 nautical miles."),
        _q("practical_problem_solving", "C3", "Bad weather is forecast on a planned route. What is the safest decision?",
           ["Sail anyway", "Delay or change the route", "Switch off the radio", "Sail faster"], 1,
           "Avoiding the weather protects the crew and the vessel."),
    ],
    "Chemical & Food Technology": [
        _q("field_knowledge", "C1", "What is the pH of pure water at room temperature?", ["1", "5", "7", "14"], 2,
           "Pure water is neutral, pH 7."),
        _q("numerical_reasoning", "C2", "A recipe needs 200 g of flour for 4 servings. How much for 10 servings?",
           ["400 g", "450 g", "500 g", "800 g"], 2, "50 g per serving x 10 = 500 g."),
        _q("practical_problem_solving", "C3", "A food sample smells sour before testing. What should a technician do?",
           ["Taste it", "Record it and follow the testing procedure", "Throw it away silently", "Add sugar"], 1,
           "Observations are recorded and procedures followed."),
    ],
    "Health & Medical Sciences": [
        _q("field_knowledge", "C1", "Which organ pumps blood around the body?", ["Lungs", "Liver", "Heart", "Kidney"], 2,
           "The heart pumps blood."),
        _q("numerical_reasoning", "C2", "A patient's heart beats 18 times in 15 seconds. What is the rate per minute?",
           ["54", "66", "72", "90"], 2, "18 x 4 = 72 beats per minute."),
        _q("practical_problem_solving", "C3", "Before helping a patient, what is the most important hygiene step?",
           ["Wear perfume", "Wash or sanitise your hands", "Remove your shoes", "Open a window"], 1,
           "Hand hygiene prevents the spread of infection."),
    ],
    "Business Management & Logistics": [
        _q("field_knowledge", "C1", "What is profit?", ["Sales plus costs", "Sales minus costs", "Total sales",
           "Total costs"], 1, "Profit is revenue minus costs."),
        _q("numerical_reasoning", "C2", "A shop buys an item for RM20 and sells it for RM26. What is the profit margin on cost?",
           ["6%", "20%", "26%", "30%"], 3, "RM6 profit on RM20 cost is 30%."),
        _q("practical_problem_solving", "C3", "Deliveries are often late on one route. What is a good first step?",
           ["Fire all drivers", "Record delivery times to find where delays happen", "Raise prices",
            "Stop delivering"], 1, "Data shows where the delay occurs."),
    ],
    "Creative, Arts, Design & Multimedia": [
        _q("field_knowledge", "C1", "Which colours are the primary colours of light used on screens?",
           ["Red, yellow, blue", "Red, green, blue", "Cyan, magenta, yellow", "Black and white"], 1,
           "Screens mix red, green and blue light."),
        _q("logical_reasoning", "C2", "An animation shows 24 frames per second. How many frames are in 3 seconds?",
           ["27", "48", "72", "96"], 2, "24 x 3 = 72 frames."),
        _q("practical_problem_solving", "C3", "A client says a poster's text is hard to read. What should you change first?",
           ["The paper size", "Text size and contrast with the background", "The printer", "Nothing"], 1,
           "Size and contrast decide readability."),
    ],
}


def synthetic_questions(blueprint: List[Tuple[str, int]]) -> Dict[str, Any]:
    """The demonstration bank arranged to the blueprint [(field or 'general', count), ...] in the provider format."""
    questions = []
    general = iter(GENERAL_BANK)
    for field, count in blueprint:
        source = iter(FIELD_BANK[field]) if field in FIELD_BANK else general
        for _ in range(count):
            questions.append(dict(next(source), field=field, source_program_ids=[]))      # not grounded: a fixed bank
    return {"questions": questions}
