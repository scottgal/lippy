"""Local text-only tie breaker for silent playback."""
import json
import urllib.request
from itertools import groupby
from http.client import HTTPException

GRAMMAR = set("IN ON AT BY TO OF FOR FROM WITH A AN THE IS AS WAS HAS ARE OR AND".split())


def add_alternatives(entries, peaks):
    for word in entries:
        token, candidates = peaks.get(word["Frame"], (None, []))
        if token == word["Word"] and word["Strength"] < .85:
            for candidate in candidates:
                if candidate not in word["Options"]:
                    word["Options"].append(candidate)


def choose(sentence, options, client, timeout):
    prompt = ("Fill the blank with the idiomatic English word. If both are equally plausible choose unsure. "
              f"Options: {options}. Sentence: {sentence}")
    schema = dict(type="object", required=["word"],
                  properties=dict(word=dict(type="string", enum=options+["unsure"])))
    body = dict(model="gemma4:e2b", stream=False, think=False, format=schema,
                options=dict(temperature=0, seed=7, num_predict=32),
                messages=[dict(role="user", content=prompt)])
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(),
                                 {"Content-Type":"application/json"})
    with client.open(req, timeout=timeout) as response:
        output = json.loads(json.load(response)["message"]["content"])
    if isinstance(output, dict) and output.get("word") in options:
        return output["word"]
    return None


def rerank(entries, client):
    import time
    deadline = time.monotonic() + 12
    attempts = 0
    try:
        for _, group in groupby(entries, key=lambda w: w.get("RegionStart", 0)):
            words = list(group)
            for i, word in enumerate(words):
                options = [o.lower() for o in word["Options"]]
                if (word["Votes"] < 2 or len(options) < 2 or not all(o.isalpha() for o in options)
                        or len(set(options)) != len(options) or "unsure" in options):
                    continue
                window = words[max(0,i-12):i+13]
                if sum(w["Votes"] >= 2 for w in window) < 4:
                    continue
                sentence = " ".join("___" if w is word else w["Word"].lower() if w["Votes"] >= 2
                                    else "…" for w in window)
                attempts += 1
                if attempts > 4 or time.monotonic() >= deadline:
                    return
                first = choose(sentence, options, client, max(.01, deadline-time.monotonic()))
                if first is None or time.monotonic() >= deadline:
                    continue
                second = choose(sentence, options[::-1], client, max(.01, deadline-time.monotonic()))
                if first == second:
                    word["Choice"] = options.index(first)
    except (OSError, HTTPException, KeyError, TypeError, ValueError):
        # Offline, missing model, busy or malformed response. Keep visual choices.
        return
