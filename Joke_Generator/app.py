import json
import os
from flask import Flask, render_template, jsonify, request
import requests
import sseclient  # Ensure sseclient-py is installed

app = Flask(__name__)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/get_fact')
def get_fact():
    try:
        response = requests.get("https://uselessfacts.jsph.pl/api/v2/facts/random", timeout=10)
    except requests.RequestException:
        return jsonify({'error': 'Could not retrieve a fact.'}), 502

    if response.status_code == 200:
        fact = response.json().get('text', 'No fact found.')
        return jsonify({'fact': fact})
    else:
        return jsonify({'error': 'Could not retrieve a fact.'}), 500


@app.route('/generate_joke', methods=['POST'])
def generate_joke():
    payload = request.get_json(silent=True) or {}
    fact = payload.get('fact')
    if not fact:
        return jsonify({'error': 'Missing fact in request body.'}), 400
    # Simulate processing the fact to generate a joke
    joke = generate_joke_from_api(fact)
    return jsonify({'joke': joke})


def generate_joke_from_api(fact):
    url = os.environ.get("LLM_API_URL", "http://127.0.0.1:5000/v1/chat/completions")

    headers = {"Content-Type": "application/json"}

    # Use the fact as part of the user message for joke generation
    user_message = f"give me a one-liner complete joke about {fact}"
    history = [{"role": "user", "content": user_message}]

    data = {
        "mode": "instruct",
        "stream": True,
        "messages": history
    }

    try:
        stream_response = requests.post(url, headers=headers, json=data, stream=True, timeout=60)
        stream_response.raise_for_status()
        client = sseclient.SSEClient(stream_response)

        assistant_message = ''
        for event in client.events():
            if not event.data:
                continue
            if event.data.strip() == '[DONE]':
                break
            payload = json.loads(event.data)
            if 'choices' in payload and len(payload['choices']) > 0 and 'delta' in payload['choices'][0]:
                delta = payload['choices'][0].get('delta', {})
                assistant_message += delta.get('content', '')
            else:
                print("Error: Unexpected response structure:", payload)
        return assistant_message
    except (KeyError, json.JSONDecodeError, requests.RequestException) as e:
        print(f"Error encountered while generating joke: {e}")
        return "An error occurred while generating the joke."


if __name__ == '__main__':
    debug_mode = os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true")
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    app.run(host=host, port=9696, debug=debug_mode)
