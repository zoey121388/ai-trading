from app.schemas.models import Candidate


def explain_candidate(candidate: Candidate) -> Candidate:
    # First version keeps AI deterministic. Later this function can call an LLM with the same contract.
    style_notes = {
        "突破确认": "重点看突破后的承接，不适合无量追高。",
        "强势回踩": "重点看趋势未坏时的低吸确认，纪律性要求更高。",
        "1-2日反包": "重点看次日延续性，失败时要快速退出。",
    }
    note = style_notes.get(candidate.style)
    if note and note not in candidate.reasons:
        candidate.reasons.append(note)
    return candidate
