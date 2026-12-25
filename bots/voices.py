"""Find accounts that several people speak through (a meeting room's microphone) and tell their voices apart.

The speech-to-text server describes every voice it hears in an utterance with a vector (specs/006-shared-microphones).
Vectors of one person are alike, so grouping an account's vectors shows how many people use its microphone.
"""

import logging

import numpy as np

logger = logging.getLogger(__name__)

# Cosine similarity of their centres above which two groups of vectors are one person. Measured, see specs/006-shared-microphones/research.md.
SAME_VOICE = 0.8
# Shorter speech does not start or join groups; it only goes to the voice it sounds most like.
CLEAR_SECONDS = 1.5
# A group is a person, not a cough or a bad cut, when it holds this much speech in this many utterances.
MIN_VOICE_SECONDS = 20
MIN_VOICE_UTTERANCES = 2


def from_diarized_json(result):
    """What to keep of a diarized_json answer with speaker embeddings, or None if it has none (another server)."""
    embeddings = result.get("speaker_embeddings")
    if not embeddings:
        return None
    segments = [{"start": s.get("start", 0.0), "end": s.get("end", 0.0), "text": s.get("text", ""), "speaker": s.get("speaker")} for s in result.get("segments", [])]
    return {"segments": segments, "embeddings": embeddings}


def group(vectors, seconds):
    """
    Join the two groups whose centres are most alike until none are alike enough. Returns lists of indices.
    Centres, not the average of all pairs: a noisy microphone makes single vectors less alike but hardly moves the centres, so one SAME_VOICE fits all rooms.
    """
    sums = vectors * seconds[:, None]
    centres = sums / np.linalg.norm(sums, axis=1, keepdims=True)
    groups = [[i] for i in range(len(vectors))]
    gone = np.zeros(len(vectors), dtype=bool)
    similarity = centres @ centres.T
    np.fill_diagonal(similarity, -np.inf)
    best = similarity.max(axis=1)  # of each row, so that a step costs O(n) and not O(n²)
    while best.max() >= SAME_VOICE:
        i = int(best.argmax())
        j = int(similarity[i].argmax())
        sums[i] += sums[j]
        centres[i] = sums[i] / np.linalg.norm(sums[i])
        groups[i] += groups[j]
        groups[j] = []
        gone[j] = True
        led_here = (similarity[:, i] == best) | (similarity[:, j] == best)
        row = centres @ centres[i]
        row[gone] = row[i] = -np.inf
        similarity[i] = similarity[:, i] = row
        similarity[j] = similarity[:, j] = -np.inf
        stale = np.union1d(np.flatnonzero(led_here & (row < best)), [i, j])
        best = np.maximum(best, row)
        best[stale] = similarity[stale].max(axis=1)
    return [g for g in groups if g]


def _centres(vectors, seconds, groups):
    sums = np.array([seconds[g] @ vectors[g] for g in groups])
    return sums / np.linalg.norm(sums, axis=1, keepdims=True)


def tell_apart(heard):
    """
    heard: [(utterance id, label, seconds, vector)] of one account, in the order spoken.
    Returns {(utterance id, label): voice number}, numbered from 1 in the order they first speak, or {} when one person uses the microphone.
    """
    if not heard:
        return {}
    vectors = np.array([h[3] for h in heard], dtype=np.float64)
    seconds = np.array([h[2] for h in heard], dtype=np.float64)
    clear = np.flatnonzero(seconds >= CLEAR_SECONDS)
    if len(clear) < 2 * MIN_VOICE_UTTERANCES:
        return {}
    people = []
    for members in group(vectors[clear], seconds[clear]):
        members = clear[members]
        if seconds[members].sum() >= MIN_VOICE_SECONDS and len({heard[i][0] for i in members}) >= MIN_VOICE_UTTERANCES:
            people.append(members)
    if len(people) < 2:
        return {}
    nearest = (vectors @ _centres(vectors, seconds, people).T).argmax(axis=1)
    for person, members in enumerate(people):
        nearest[members] = person
    # With everything they said, two groups can turn out to be one person after all
    people = [np.flatnonzero(nearest == person) for person in range(len(people))]
    joined = group(_centres(vectors, seconds, people), np.array([seconds[m].sum() for m in people]))
    if len(joined) < 2:
        return {}
    for person, parts in enumerate(joined):
        nearest[np.concatenate([people[p] for p in parts])] = person
    numbers = {}
    return {(uid, label): numbers.setdefault(int(person), len(numbers) + 1) for (uid, label, _, _), person in zip(heard, nearest)}


def _account(utterance):
    # By name: who leaves and joins again gets a new participant, and two people with one name are still told apart.
    return utterance.participant.full_name or utterance.participant.uuid


def _utterances(recording):
    return recording.utterances.filter(async_transcription=None, voices__isnull=False).select_related("participant").order_by("timestamp_ms", "id")


def label(recording):
    """{utterance id: [{"voice", "start_ms", "end_ms", "text"}]} for the utterances of shared microphones."""
    accounts = {}
    labelled = {}
    for u in _utterances(recording):
        if "embeddings" in u.voices:
            accounts.setdefault(_account(u), []).append(u)
        else:
            labelled[u.id] = u.voices["parts"]
    for utterances in accounts.values():
        heard = [(u.id, name, e["seconds"], e["embedding"]) for u in utterances for name, e in u.voices["embeddings"].items()]
        numbers = tell_apart(heard)
        if not numbers:
            continue
        for u in utterances:
            parts = []
            for s in u.voices["segments"]:
                voice = numbers.get((u.id, s["speaker"]))
                if parts and parts[-1]["voice"] == voice:
                    parts[-1]["end_ms"] = round(s["end"] * 1000)
                    parts[-1]["text"] += " " + s["text"]
                else:
                    parts.append({"voice": voice, "start_ms": round(s["start"] * 1000), "end_ms": round(s["end"] * 1000), "text": s["text"]})
            labelled[u.id] = parts
    return labelled


def settle(recording):
    """Keep the final voice numbers and forget the vectors: they describe people's voices, so they do not outlive the transcription."""
    from bots.models import Utterance

    try:
        labelled = label(recording)
    except Exception:
        logger.exception(f"Could not tell the voices of recording {recording.id} apart")
        labelled = {}
    utterances = list(_utterances(recording))
    for u in utterances:
        u.voices = {"parts": labelled[u.id]} if u.id in labelled else None
    Utterance.objects.bulk_update(utterances, ["voices"], batch_size=500)
