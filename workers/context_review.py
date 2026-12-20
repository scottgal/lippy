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


def grammar_gap(words, i):
    # Only reconsider an ellipsis between two supported words on either side.
    return (i >= 2 and i + 2 < len(words)
            and all(o in GRAMMAR for o in words[i]["Options"])
            and all(words[j]["Votes"] >= 2 for j in (i-2, i-1, i+1, i+2)))


def review_slots(entries, allow_gaps=True):
    """Yield the same supported context before applying the request budget."""
    for _, group in groupby(entries, key=lambda w: (w.get("RegionStart", 0), w.get("Speaker", 0))):
        words = list(group)
        for i, word in enumerate(words):
            options = [o.lower() for o in word["Options"]]
            gap = word["Votes"] < 2
            if gap and not (allow_gaps and grammar_gap(words, i)):
                continue
            if (len(options) < 2 or not all(o.isalpha() for o in options)
                    or len(set(options)) != len(options) or "unsure" in options):
                continue
            window = words[max(0,i-12):i+13]
            if sum(w["Votes"] >= 2 for w in window) < 4:
                continue
            sentence = " ".join("___" if w is word else w["Word"].lower() if w["Votes"] >= 2
                                else "…" for w in window)
            yield word, sentence, options, gap


def rerank(entries, client, *, allow_gaps=True):
    import time
    deadline = time.monotonic() + 12
    try:
        for attempts, (word, sentence, options, gap) in enumerate(review_slots(entries, allow_gaps), 1):
            if attempts > 4 or time.monotonic() >= deadline:
                return
            first = choose(sentence, options, client, max(.01, deadline-time.monotonic()))
            if first is None or time.monotonic() >= deadline:
                continue
            second = choose(sentence, options[::-1], client, max(.01, deadline-time.monotonic()))
            if first != second or time.monotonic() >= deadline:
                continue
            # Reversing three choices leaves the middle one in place.
            if gap and len(options) > 2:
                third = choose(sentence, options[1:]+options[:1], client,
                               max(.01, deadline-time.monotonic()))
                if third != first or time.monotonic() >= deadline:
                    continue
            word["Choice"] = options.index(first)
    except (OSError, HTTPException, KeyError, TypeError, ValueError):
        # Offline, missing model, busy or malformed response. Keep visual choices.
        return
