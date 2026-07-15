"""Rule-based trail recommender — the no-API-key fallback path.

Mirrors the reasoning the Claude agent does: fit the run into the free
morning window, then prefer trails whose surroundings suit the weather.
"""

from __future__ import annotations

from datetime import date

from . import tools

# How well a surrounding type suits each weather condition (higher is better).
def _weather_fit(surrounding: str, condition: str) -> int:
    s = surrounding.lower()
    shaded = "shaded" in s or "canyon" in s or "forest" in s or "creek" in s
    exposed = "exposed" in s or "open" in s or "ridge" in s
    if condition == "Sunny":
        return 2 if shaded else 0
    if condition == "Cloudy":
        return 2 if exposed else 1  # views and open paths shine when it's cool
    # "Shaded" weather (overcast-with-shade) — everything works, mild preference open
    return 1 if exposed else 1


def recommend(day: date) -> dict:
    schedule = tools.get_morning_schedule(day)
    window = tools.get_available_time(day)
    weather = tools.get_weather(day)
    trails = tools.get_approved_trails()

    scored = []
    for trail in trails:
        duration = tools.estimated_duration_min(trail)
        if duration > window["available_minutes"]:
            continue
        fit = _weather_fit(trail.surrounding_type, weather["condition"])
        # Prefer using more of the window, weighted under weather fit.
        time_use = duration / max(window["available_minutes"], 1)
        scored.append((fit + time_use, trail, duration))

    scored.sort(key=lambda t: t[0], reverse=True)

    result = {
        "date": day.isoformat(),
        "weather": weather,
        "window": window,
        "morning_events": schedule,
    }
    if not scored:
        result["suggestion"] = None
        result["reason"] = (
            f"No approved trail fits the {window['available_minutes']} free minutes "
            f"this morning. Consider a short street run instead."
        )
        return result

    _, best, duration = scored[0]
    result["suggestion"] = best.as_dict()
    result["estimated_duration_min"] = duration
    result["reason"] = (
        f"{best.name} ({best.length_km} km, {best.strenuous_level.lower()}, "
        f"{best.surrounding_type.lower()}) takes about {duration} min, which fits your "
        f"{window['available_minutes']}-minute window ({window['window_start']}-"
        f"{window['window_end']}) and suits {weather['condition'].lower()} conditions."
    )
    result["alternatives"] = [t.as_dict() | {"estimated_duration_min": d} for _, t, d in scored[1:3]]
    return result


def format_report(result: dict) -> str:
    lines = [
        f"Morning run suggestion for {result['date']}",
        "=" * 44,
        f"Weather:   {result['weather']['condition']} ({result['weather']['source']})",
        f"Free time: {result['window']['available_minutes']} min "
        f"({result['window']['window_start']}-{result['window']['window_end']}; "
        f"{result['window']['constraint']})",
    ]
    if result["morning_events"]:
        lines.append("Morning schedule:")
        for e in result["morning_events"]:
            lines.append(f"  {e['start']}-{e['end']}  {e['title']}")
    else:
        lines.append("Morning schedule: clear")
    lines.append("")
    if result["suggestion"]:
        s = result["suggestion"]
        lines.append(
            f">> {s['name']} — {s['length_km']} km, {s['strenuous_level']}, "
            f"{s['surrounding_type']} (~{result['estimated_duration_min']} min)"
        )
        lines.append(result["reason"])
        if result.get("alternatives"):
            lines.append("")
            lines.append("Alternatives:")
            for a in result["alternatives"]:
                lines.append(
                    f"  - {a['name']} ({a['length_km']} km, ~{a['estimated_duration_min']} min)"
                )
    else:
        lines.append(result["reason"])
    return "\n".join(lines)
