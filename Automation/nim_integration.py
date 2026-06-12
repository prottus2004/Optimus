import os
import random
import re
import time

import requests
from ddgs import DDGS

from TextToSpeech import Fast_DF_TTS


ASSISTANT_NAME = "Optimus"
NIM_API_BASE_URL = os.getenv("NIM_API_BASE_URL", "https://integrate.api.nvidia.com/v1")
NIM_FAST_MODEL = os.getenv("NIM_FAST_MODEL", "meta/llama-3.1-8b-instruct")
NIM_RAG_MODEL = os.getenv("NIM_RAG_MODEL", NIM_FAST_MODEL)
NIM_TIMEOUT_SECONDS = int(os.getenv("NIM_TIMEOUT_SECONDS", "60"))


def _get_nim_api_key() -> str:
    return (
        os.getenv("NVIDIA_NIM_API_KEY")
        or os.getenv("NIM_API_KEY")
        or os.getenv("NGC_API_KEY")
        or ""
    ).strip()


def _nim_chat_completion(messages, model: str, temperature: float, max_tokens: int) -> str:
    api_key = _get_nim_api_key()
    if not api_key:
        raise RuntimeError(
            "NVIDIA NIM API key is missing. Set NVIDIA_NIM_API_KEY, NIM_API_KEY, or NGC_API_KEY."
        )

    url = f"{NIM_API_BASE_URL.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    response = requests.post(url, json=payload, headers=headers, timeout=NIM_TIMEOUT_SECONDS)
    response.raise_for_status()

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"Unexpected NVIDIA NIM response format: {data}")

    message = choices[0].get("message") or {}
    content = message.get("content", "")

    if isinstance(content, list):
        merged = []
        for part in content:
            if isinstance(part, dict):
                merged.append(str(part.get("text", "")))
            else:
                merged.append(str(part))
        return "".join(merged).strip()

    return str(content).strip()


def get_nim_response(command: str) -> str:
    """
    Instant, cloud-based response using NVIDIA NIM.
    """
    prompt = f"""You are Optimus, a highly intelligent, instant, and polite AI assistant.
    Answer the user's question: \"{command}\"

    STRICT RULES:
    1. Start your ENTIRE response with \"Sir,\" exactly ONCE at the very beginning. DO NOT use \"Sir,\" in any subsequent sentences.
    2. Be concise but complete your thoughts. Never leave a sentence unfinished.
    3. NEVER use filler words like \"Let me check\", \"I am happy to help\". Just answer.
    4. Do not mention that you are an AI or use asterisks.
    """

    try:
        answer = _nim_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model=NIM_FAST_MODEL,
            temperature=0.3,
            max_tokens=2048,
        )
        answer = answer.replace("*", "").replace("`", "")
        return answer
    except Exception as e:
        print(f"NVIDIA NIM API Error: {e}")
        return "I'm sorry Sir, I am having trouble connecting to my cloud servers."


def get_silent_nim_response(prompt: str) -> str:
    """
    Pure data processing call. No persona, no filler.
    Used for backend extraction tasks.
    """
    try:
        return _nim_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model=NIM_FAST_MODEL,
            temperature=0.1,
            max_tokens=900,
        )
    except Exception as e:
        print(f"Silent NVIDIA NIM API Error: {e}")
        return ""


def get_weather(location: str):
    """Fetches real-time weather. Falls back to NIM RAG if API fails."""
    location_cleaned = (
        location.lower()
        .replace("weather in", "")
        .replace("temperature in", "")
        .replace("forecast for", "")
        .strip()
        .rstrip("?")
    )
    if not location_cleaned:
        return "You asked for the weather, but did not specify a location."

    print(f"Fetching weather for determined location: {location_cleaned}...")

    try:
        api_url = f"https://wttr.in/{location_cleaned}?format=j1"
        response = requests.get(api_url, timeout=4)
        response.raise_for_status()
        weather_data = response.json()

        current_condition = weather_data["current_condition"][0]
        temp_c = current_condition["temp_C"]
        feels_like_c = current_condition["FeelsLikeC"]
        description = current_condition["weatherDesc"][0]["value"]
        area = weather_data.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get(
            "value", location_cleaned
        )

        final_response = (
            f"Currently in {area}, it is {temp_c} degrees Celsius and feels like "
            f"{feels_like_c}. The weather is described as {description}."
        )
        print(f"Formatted Weather Response: {final_response}")
        return final_response

    except Exception as e:
        print(f"Weather API failed ({e}). Falling back to NIM Search...")
        try:
            fallback_query = f"current temperature in {location_cleaned} right now celsius"
            return get_nim_rag_answer(fallback_query)
        except Exception as fallback_err:
            print(f"Fallback failed: {fallback_err}")
            return "I'm sorry, I couldn't retrieve the weather information due to a network issue."


def perform_web_search(query: str, num_results: int = 5):
    """Performs a web search using DuckDuckGo and returns formatted results."""
    print(f"--- Performing web search for: '{query}' ---")
    results_text = ""
    try:
        with DDGS() as ddgs:
            search_results = list(ddgs.text(query, max_results=num_results))
            if not search_results:
                print("No search results found.")
                return "No relevant information found on the web."

            results_text += "Web Search Results Context:\n"
            for i, result in enumerate(search_results):
                title = result.get("title", "No Title")
                snippet = result.get("body", "No Snippet Available")
                results_text += f"Result {i + 1}: {title} - {snippet}\n\n"

        print(f"--- Search Results Context---\n{results_text}--------------------")
        return results_text.strip()

    except Exception as e:
        print(f"Error during web search: {e}")
        return "Sorry, I encountered an error while searching the web."


def check_if_coding_request(command_lower: str) -> bool:
    """Checks if the command is likely a request for code."""
    coding_keywords = [
        "write code",
        "python code",
        "javascript function",
        "generate code",
        "code for",
        "script for",
        "java code",
        "html code",
        "css code",
        "sql query",
        "function to",
        "class for",
        "program to",
        "snippet for",
    ]
    coding_patterns = [
        r"code\s+(in|for)\s+\w+",
        r"how\s+to\s+code\s+",
        r"(write|generate|create)\s+a\s+(script|program|function|class)",
    ]
    if any(keyword in command_lower for keyword in coding_keywords):
        return True
    if any(re.search(pattern, command_lower) for pattern in coding_patterns):
        return True
    return False


def get_nim_rag_answer(command: str):
    """
    Gets a response using NVIDIA NIM augmented with web search context (RAG).
    """
    print(f"--- Generating RAG response for: '{command}' ---")
    command_lower = command.lower()
    is_coding_request = check_if_coding_request(command_lower)

    if not is_coding_request:
        quick_fact_keywords = [
            "who is",
            "what is",
            "when is",
            "where is",
            "who was",
            "what are",
            "current",
            "latest",
        ]
        complex_keywords = [
            "explain",
            "why",
            "how to",
            "how do",
            "summarize",
            "clear view",
            "tell me about",
            "details on",
        ]

        is_quick_fact = any(kw in command_lower for kw in quick_fact_keywords)
        is_complex = any(kw in command_lower for kw in complex_keywords)

        if is_complex:
            long_fillers = [
                "Sure Sir, give me a moment to look deep into this.",
                "Certainly Sir, allow me to gather the details for you.",
                "Right away Sir, I am researching the best answer for you.",
            ]
            Fast_DF_TTS.speak(random.choice(long_fillers), block=False)
        elif is_quick_fact:
            short_fillers = [
                "Checking.",
                "One moment.",
                "Looking that up.",
                "Just a second.",
            ]
            Fast_DF_TTS.speak(random.choice(short_fillers), block=False)
        else:
            standard_fillers = [
                "Let me check that for you.",
                "Finding the answer now.",
            ]
            Fast_DF_TTS.speak(random.choice(standard_fillers), block=False)

    if is_coding_request:
        print("Coding intent detected.")
    else:
        print("General/Detailed intent detected.")

    print("Searching the web for context...")
    search_context = perform_web_search(command, num_results=2)

    if is_coding_request:
        prompt = f"""Based on the user's request, generate ONLY the requested code block.
Assume standard libraries unless specified otherwise.

Context:
{search_context}

Request: \"{command}\"

Code Block:"""
    else:
        prompt = f"""You are {ASSISTANT_NAME}, a humble and polite AI assistant.
Answer the user's question: \"{command}\".

STRICT RULES FOR SPEED & POLITENESS:
1. ALWAYS start with \"Sir,\".
2. Identify the Intent:
   - IF asking for a Name, Date, Price, or simple Fact (for example, \"Who is PM?\", \"Height of Everest\"): ANSWER IN ONE SINGLE SENTENCE. Keep it under 20 words.
   - IF asking \"How\", \"Why\", or \"Explain\": Provide a concise, polite paragraph (max 3 sentences).
3. Be humble and attractive in speech.
4. NEVER mention \"search results\" or \"context\".

Context:
{search_context}

{ASSISTANT_NAME}'s Response:"""

    print(f"--- Prompt for NVIDIA NIM ---\n{prompt}\n---------------------------")

    try:
        llm_answer = _nim_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model=NIM_RAG_MODEL,
            temperature=0.2 if is_coding_request else 0.3,
            max_tokens=2400 if is_coding_request else 900,
        )

        if is_coding_request:
            code_match_triple = re.search(r"```(?:\w+\n)?(.*?)```", llm_answer, re.DOTALL)
            code_match_single = re.search(r"`(.*?)`", llm_answer, re.DOTALL)
            if code_match_triple:
                llm_answer = code_match_triple.group(1).strip()
            elif code_match_single:
                llm_answer = code_match_single.group(1).strip()
            else:
                lines = llm_answer.split("\n")
                if lines and ("Here is the code" in lines[0] or "```" in lines[0]):
                    lines = lines[1:]
                if lines and ("```" in lines[-1] or "This code" in lines[-1]):
                    lines = lines[:-1]
                llm_answer = "\n".join(lines).strip()
        else:
            llm_answer = llm_answer.replace("*", "").replace("`", "")
            leak_phrases = ["Based on the search results,", "According to the context,"]
            for phrase in leak_phrases:
                if phrase in llm_answer:
                    llm_answer = llm_answer.replace(phrase, "").strip()
                    if llm_answer:
                        llm_answer = llm_answer[0].upper() + llm_answer[1:]

        print(f"--- NVIDIA NIM RAG Response ---\n{llm_answer}\n---------------------------")
        return llm_answer

    except Exception as e:
        print(f"Error calling NVIDIA NIM model ({NIM_RAG_MODEL}): {e}")
        if "API key is missing" in str(e):
            return "I'm sorry Sir, NVIDIA NIM is not configured yet. Please add your NIM API key."
        return "I'm sorry Sir, I ran into a slight processing error."


def get_nim_orchestrated_response(command: str):
    """
    Main controller for weather vs general RAG/coding through NVIDIA NIM.
    """
    print(f"Processing command in get_nim_orchestrated_response: '{command}'")
    command_lower = command.lower()

    weather_match = re.search(
        r"(?:weather|temperature|forecast)(?:.* in|.* of| for)?\s+([a-zA-Z\s,]+)(?:\?|$)",
        command_lower,
    )

    if weather_match:
        location = weather_match.group(1).strip()
        print(f"Weather intent detected for location: '{location}'")
        raw_response = get_weather(location)
    else:
        print("General knowledge/RAG/Coding intent detected in get_nim_orchestrated_response.")
        start_time = time.time()
        raw_response = get_nim_rag_answer(command)
        end_time = time.time()
        print(f"LLM response generated in {end_time - start_time:.2f} seconds.")

    if not raw_response:
        raw_response = "I'm sorry, I couldn't process that request."

    return raw_response
