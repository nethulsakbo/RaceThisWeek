#!/usr/bin/env python3
"""Build the committed calendar and standings snapshot from verified source files.

This script is for maintainers. The app itself only reads the generated JSON.
It never invents session times: a session is stored only when a source published one.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("/tmp/rtw-data")
OUT_DATA = ROOT / "src" / "data"
OUT_PUBLIC = ROOT / "public"
SNAPSHOT_AT = "2026-12-27T17:00:00Z"

COUNTRY_CODES = {
    "Australia": "AU",
    "China": "CN",
    "Japan": "JP",
    "United States": "US",
    "USA": "US",
    "Canada": "CA",
    "Monaco": "MC",
    "Spain": "ES",
    "Austria": "AT",
    "United Kingdom": "GB",
    "UK": "GB",
    "Great Britain": "GB",
    "Belgium": "BE",
    "Hungary": "HU",
    "Netherlands": "NL",
    "Italy": "IT",
    "Azerbaijan": "AZ",
    "Singapore": "SG",
    "Mexico": "MX",
    "Brazil": "BR",
    "Qatar": "QA",
    "United Arab Emirates": "AE",
    "UAE": "AE",
    "Bahrain": "BH",
    "Saudi Arabia": "SA",
    "Portugal": "PT",
    "Turkey": "TR",
    "Türkiye": "TR",
    "Thailand": "TH",
    "France": "FR",
    "Germany": "DE",
    "Czechia": "CZ",
    "Argentina": "AR",
    "Malaysia": "MY",
    "Indonesia": "ID",
    "Sweden": "SE",
    "Kenya": "KE",
    "Croatia": "HR",
    "Greece": "GR",
    "Estonia": "EE",
    "Finland": "FI",
    "Paraguay": "PY",
    "Chile": "CL",
    "Saudi Arabia": "SA",
}

F1_TZ = {
    "albert_park": "Australia/Melbourne",
    "shanghai": "Asia/Shanghai",
    "suzuka": "Asia/Tokyo",
    "miami": "America/New_York",
    "villeneuve": "America/Toronto",
    "monaco": "Europe/Monaco",
    "catalunya": "Europe/Madrid",
    "red_bull_ring": "Europe/Vienna",
    "silverstone": "Europe/London",
    "spa": "Europe/Brussels",
    "hungaroring": "Europe/Budapest",
    "zandvoort": "Europe/Amsterdam",
    "monza": "Europe/Rome",
    "madring": "Europe/Madrid",
    "baku": "Asia/Baku",
    "marina_bay": "Asia/Singapore",
    "americas": "America/Chicago",
    "rodriguez": "America/Mexico_City",
    "interlagos": "America/Sao_Paulo",
    "vegas": "America/Los_Angeles",
    "losail": "Asia/Qatar",
    "yas_marina": "Asia/Dubai",
    "bahrain": "Asia/Bahrain",
    "jeddah": "Asia/Riyadh",
    "istanbul": "Europe/Istanbul",
    "sepang": "Asia/Kuala_Lumpur",
}


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_bound(date_str: str, tz_name: str, end: bool = False) -> str:
    year, month, day = (int(part) for part in date_str.split("-"))
    tz = ZoneInfo(tz_name)
    if end:
        local = datetime(year, month, day, 23, 59, 59, tzinfo=tz)
    else:
        local = datetime(year, month, day, 0, 0, 0, tzinfo=tz)
    return iso_utc(local)


def combine_utc(date_str: str, time_str: str | None) -> str | None:
    if not date_str or not time_str:
        return None
    stamp = time_str if time_str.endswith("Z") else f"{time_str}Z"
    return f"{date_str}T{stamp.replace('Z', '')}Z" if "T" not in stamp else stamp


def slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "event"


def fold(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def event_status(end_iso: str) -> str:
    end = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
    now = datetime(2026, 12, 27, 17, 0, tzinfo=timezone.utc)
    return "completed" if end < now else "upcoming"


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def f1_results_by_round() -> dict[str, list[dict]]:
    raw = json.loads((DATA / "f1-2026-all-results.json").read_text())
    out: dict[str, list[dict]] = {}
    for round_id, race in raw.items():
        rows = []
        for item in race.get("Results", []):
            driver = item["Driver"]
            time_info = item.get("Time") or {}
            status = item.get("status") or ""
            published_time = time_info.get("time")
            if status == "Lapped" and published_time:
                gap = f"Lapped {published_time}"
            elif status and status != "Finished":
                gap = status
            else:
                gap = published_time or status or "Unavailable"
            rows.append(
                {
                    "position": int(item["position"]),
                    "driver": f"{driver['givenName']} {driver['familyName']}",
                    "driverCode": driver.get("code"),
                    "driverNumber": item.get("number"),
                    "team": item["Constructor"]["name"],
                    "timeOrGap": gap,
                    "points": int(float(item.get("points") or 0)),
                    "status": None if status == "Finished" else status,
                }
            )
        out[str(round_id)] = rows
    return out


def build_f1_2026() -> list[dict]:
    calendar = json.loads((DATA / "f1-2026.json").read_text())
    results = f1_results_by_round()
    races = calendar["MRData"]["RaceTable"]["Races"]
    total = len(races)
    events = []
    session_map = [
        ("FirstPractice", "Practice 1"),
        ("SecondPractice", "Practice 2"),
        ("ThirdPractice", "Practice 3"),
        ("SprintQualifying", "Sprint Shootout"),
        ("Sprint", "Sprint"),
        ("Qualifying", "Qualifying"),
    ]
    for race in races:
        circuit = race["Circuit"]
        circuit_id = circuit["circuitId"]
        tz = F1_TZ.get(circuit_id, "UTC")
        sessions = []
        for key, name in session_map:
            block = race.get(key)
            if not block:
                continue
            start = combine_utc(block.get("date"), block.get("time"))
            if not start:
                continue
            sessions.append(
                {
                    "id": f"f1-2026-{race['round']}-{slug(name)}",
                    "name": name,
                    "startTime": start,
                }
            )
        race_start = combine_utc(race.get("date"), race.get("time"))
        race_session = {
            "id": f"f1-2026-{race['round']}-race",
            "name": "Race",
            "startTime": race_start,
            "results": results.get(str(race["round"]), []),
        }
        sessions.append(race_session)
        sessions.sort(key=lambda item: item["startTime"])
        start = sessions[0]["startTime"]
        end = sessions[-1]["startTime"]
        country = circuit["Location"]["country"]
        events.append(
            {
                "id": f"f1-2026-{slug(race['raceName'])}",
                "seriesId": "f1",
                "season": 2026,
                "round": int(race["round"]),
                "totalRounds": total,
                "name": race["raceName"],
                "officialName": race["raceName"],
                "circuit": circuit["circuitName"],
                "location": circuit["Location"]["locality"],
                "country": country,
                "countryCode": COUNTRY_CODES.get(country, "UN"),
                "venueTimeZone": tz,
                "officialScheduleUrl": f"https://www.formula1.com/en/racing/2026",
                "startDate": start,
                "endDate": end,
                "sessions": sessions,
                "status": event_status(end),
            }
        )
    return events


def parse_meeting_sessions(html: str) -> list[dict]:
    match = re.search(r"meetingSessions\\\":(\[.*?\])", html)
    if not match:
        match = re.search(r'"meetingSessions":(\[.*?\])', html)
    if not match:
        return []
    raw = match.group(1).replace('\\"', '"')
    return json.loads(raw)


def local_offset_to_utc(start: str, offset: str) -> str:
    sign = 1 if offset.startswith("+") else -1
    hours, minutes = offset[1:].split(":")
    delta = timedelta(hours=int(hours), minutes=int(minutes)) * sign
    local = datetime.fromisoformat(start)
    utc = local - delta
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")


F1_2027_META = {
    "bahrain": ("Bahrain Grand Prix", "Bahrain International Circuit", "Sakhir", "Bahrain", "BH", "Asia/Bahrain"),
    "saudi-arabia": ("Saudi Arabian Grand Prix", "Jeddah Corniche Circuit", "Jeddah", "Saudi Arabia", "SA", "Asia/Riyadh"),
    "australia": ("Australian Grand Prix", "Albert Park Grand Prix Circuit", "Melbourne", "Australia", "AU", "Australia/Melbourne"),
    "japan": ("Japanese Grand Prix", "Suzuka Circuit", "Suzuka", "Japan", "JP", "Asia/Tokyo"),
    "china": ("Chinese Grand Prix", "Shanghai International Circuit", "Shanghai", "China", "CN", "Asia/Shanghai"),
    "miami": ("Miami Grand Prix", "Miami International Autodrome", "Miami", "United States", "US", "America/New_York"),
    "canada": ("Canadian Grand Prix", "Circuit Gilles Villeneuve", "Montreal", "Canada", "CA", "America/Toronto"),
    "monaco": ("Monaco Grand Prix", "Circuit de Monaco", "Monte Carlo", "Monaco", "MC", "Europe/Monaco"),
    "portugal": ("Portuguese Grand Prix", "Algarve International Circuit", "Portimão", "Portugal", "PT", "Europe/Lisbon"),
    "great-britain": ("British Grand Prix", "Silverstone Circuit", "Silverstone", "United Kingdom", "GB", "Europe/London"),
    "austria": ("Austrian Grand Prix", "Red Bull Ring", "Spielberg", "Austria", "AT", "Europe/Vienna"),
    "belgium": ("Belgian Grand Prix", "Circuit de Spa-Francorchamps", "Stavelot", "Belgium", "BE", "Europe/Brussels"),
    "hungary": ("Hungarian Grand Prix", "Hungaroring", "Budapest", "Hungary", "HU", "Europe/Budapest"),
    "italy": ("Italian Grand Prix", "Autodromo Nazionale Monza", "Monza", "Italy", "IT", "Europe/Rome"),
    "spain": ("Spanish Grand Prix", "Madring", "Madrid", "Spain", "ES", "Europe/Madrid"),
    "azerbaijan": ("Azerbaijan Grand Prix", "Baku City Circuit", "Baku", "Azerbaijan", "AZ", "Asia/Baku"),
    "turkey": ("Turkish Grand Prix", "Istanbul Park", "Istanbul", "Türkiye", "TR", "Europe/Istanbul"),
    "singapore": ("Singapore Grand Prix", "Marina Bay Street Circuit", "Singapore", "Singapore", "SG", "Asia/Singapore"),
    "united-states": ("United States Grand Prix", "Circuit of the Americas", "Austin", "United States", "US", "America/Chicago"),
    "mexico": ("Mexico City Grand Prix", "Autódromo Hermanos Rodríguez", "Mexico City", "Mexico", "MX", "America/Mexico_City"),
    "brazil": ("São Paulo Grand Prix", "Autódromo José Carlos Pace", "São Paulo", "Brazil", "BR", "America/Sao_Paulo"),
    "las-vegas": ("Las Vegas Grand Prix", "Las Vegas Strip Circuit", "Las Vegas", "United States", "US", "America/Los_Angeles"),
    "qatar": ("Qatar Grand Prix", "Lusail International Circuit", "Lusail", "Qatar", "QA", "Asia/Qatar"),
    "united-arab-emirates": ("Abu Dhabi Grand Prix", "Yas Marina Circuit", "Abu Dhabi", "United Arab Emirates", "AE", "Asia/Dubai"),
}

SESSION_NAMES = {
    "Practice 1": "Practice 1",
    "Practice 2": "Practice 2",
    "Practice 3": "Practice 3",
    "Sprint Qualifying": "Sprint Shootout",
    "Sprint": "Sprint",
    "Qualifying": "Qualifying",
    "Race": "Race",
}


def build_f1_2027() -> list[dict]:
    events = []
    files = sorted((DATA / "f1-2027").glob("*.html"))
    round_no = 0
    parsed = []
    for path in files:
        if path.name == "pre-season-testing.html":
            continue
        meta = F1_2027_META.get(path.stem)
        if not meta:
            continue
        sessions_raw = parse_meeting_sessions(path.read_text(errors="replace"))
        parsed.append((path.stem, meta, sessions_raw))
    parsed.sort(key=lambda item: item[2][0]["startTime"] if item[2] else "9999")
    total = len(parsed)
    for stem, meta, sessions_raw in parsed:
        round_no += 1
        name, circuit, location, country, code, tz = meta
        sessions = []
        for item in sessions_raw:
            label = SESSION_NAMES.get(item.get("description") or "", item.get("description") or item.get("shortName"))
            start = local_offset_to_utc(item["startTime"], item["gmtOffset"])
            end = local_offset_to_utc(item["endTime"], item["gmtOffset"]) if item.get("endTime") else None
            session = {
                "id": f"f1-2027-{round_no}-{slug(label)}",
                "name": label,
                "startTime": start,
            }
            if end:
                session["endTime"] = end
            sessions.append(session)
        if sessions:
            start = sessions[0]["startTime"]
            end = sessions[-1].get("endTime") or sessions[-1]["startTime"]
        else:
            start = local_bound("2027-01-01", tz)
            end = start
        note = None
        if stem == "turkey":
            note = "Listed on the official 2027 Formula 1 calendar. Session times come from the official race page."
        events.append(
            {
                "id": f"f1-2027-{stem}",
                "seriesId": "f1",
                "season": 2027,
                "round": round_no,
                "totalRounds": total,
                "name": name,
                "officialName": name,
                "circuit": circuit,
                "location": location,
                "country": country,
                "countryCode": code,
                "venueTimeZone": tz,
                "officialScheduleUrl": f"https://www.formula1.com/en/racing/2027/{stem}",
                "startDate": start,
                "endDate": end,
                "sessions": sessions,
                "status": "upcoming",
                **({"scheduleNote": note} if note else {}),
            }
        )
    return events


MOTOGP_SESSION_NAMES = {
    ("FP", 1): "Practice 1",
    ("FP", 2): "Practice 2",
    ("PR", None): "Practice",
    ("Q", 1): "Qualifying 1",
    ("Q", 2): "Qualifying 2",
    ("SPR", None): "Sprint",
    ("WUP", None): "Warm Up",
    ("RAC", None): "Race",
    ("RAC", 2): "Race restart",
}


def motogp_classification(session_id: str) -> list[dict]:
    path = DATA / "motogp-classifications" / f"{session_id}.json"
    if not path.exists():
        return []
    rows = []
    for item in json.loads(path.read_text()).get("classification") or []:
        rider = item.get("rider") or {}
        team = item.get("team") or {}
        status = item.get("status") or ""
        gap = item.get("gap") or {}
        position = item.get("position")
        laps_down = str(gap.get("lap") or "0")
        published_gap = gap.get("first")
        if status == "INSTND" and position == 1:
            time_or_gap = item.get("time") or "Winner"
        elif status == "INSTND" and laps_down not in ("0", ""):
            time_or_gap = f"+{laps_down} lap" if laps_down == "1" else f"+{laps_down} laps"
        elif status == "INSTND" and published_gap:
            time_or_gap = f"+{published_gap}"
        elif item.get("time"):
            time_or_gap = item["time"]
        else:
            time_or_gap = status or "Unavailable"
        rows.append(
            {
                "position": position if isinstance(position, int) else None,
                "driver": rider.get("full_name") or "Unavailable",
                "driverNumber": rider.get("number"),
                "team": team.get("name") or "Unavailable",
                "timeOrGap": time_or_gap,
                "points": item.get("points"),
                "status": None
                if status == "INSTND"
                else {
                    "OUTSTND": "Not classified",
                    "NOTSTARTED": "Not started",
                    "NOTFINISHFIRST": "Did not finish the first race",
                    "NOTONRESTARTGRID": "Not on the restart grid",
                }.get(status, status or None),
            }
        )
    return rows


def build_motogp_2026() -> list[dict]:
    events_raw = json.loads((DATA / "motogp-events-2026.json").read_text())
    races = [item for item in events_raw if not item.get("test")]
    total = len(races)
    events = []
    for index, item in enumerate(races, start=1):
        short = item.get("short_name") or item["id"]
        sessions_raw = json.loads((DATA / "motogp-sessions" / f"{short}.json").read_text())
        sessions = []
        for session in sessions_raw:
            key = (session.get("type"), session.get("number"))
            name = MOTOGP_SESSION_NAMES.get(key) or MOTOGP_SESSION_NAMES.get((session.get("type"), None)) or session.get("type")
            start = session["date"].replace("+00:00", "Z")
            entry = {
                "id": f"motogp-2026-{short.lower()}-{slug(name)}-{session['id'][:8]}",
                "name": name if session.get("status") != "CANCELLED" else f"{name} (cancelled)",
                "startTime": start,
            }
            if session.get("status") == "CANCELLED":
                entry["completed"] = True
            elif session.get("type") in ("RAC", "SPR") and session.get("status") == "FINISHED":
                results = motogp_classification(session["id"])
                if results:
                    entry["results"] = results
                    entry["completed"] = True
            sessions.append(entry)
        sessions.sort(key=lambda row: row["startTime"])
        circuit = item["circuit"]
        country = item["country"]["name"]
        start = sessions[0]["startTime"] if sessions else f"{item['date_start']}T00:00:00Z"
        end = sessions[-1]["startTime"] if sessions else f"{item['date_end']}T23:59:00Z"
        note = None
        if short == "AUS":
            note = "The MotoGP race was cancelled on 25 October 2026 because poor visibility prevented the medical helicopter from operating. No race classification was published."
        events.append(
            {
                "id": f"motogp-2026-{slug(item['name'])}",
                "seriesId": "motogp",
                "season": 2026,
                "round": index,
                "totalRounds": total,
                "name": item["name"].title().replace("Grand Prix", "Grand Prix"),
                "officialName": item.get("sponsored_name") or item["name"],
                "circuit": circuit["name"],
                "location": circuit.get("place") or country,
                "country": country,
                "countryCode": item["country"].get("iso") or COUNTRY_CODES.get(country, "UN"),
                "officialScheduleUrl": "https://www.motogp.com/en/calendar",
                "startDate": start,
                "endDate": end,
                "sessions": sessions,
                "status": event_status(end),
                **({"scheduleNote": note} if note else {}),
            }
        )
    return events


def build_motogp_2027() -> list[dict]:
    html = (DATA / "pages" / "motogp-calendar.html").read_text(errors="replace")
    titles = re.findall(r'data-structured-title="([^"]+)"', html)
    starts = re.findall(r'data-structured-start-date="([^"]+)"', html)
    ends = re.findall(r'data-structured-end-date="([^"]+)"', html)
    locs = re.findall(r'data-structured-location="([^"]*)"', html)
    rows = []
    for title, start, end, loc in zip(titles, starts, ends, locs):
        if "TEST" in title.upper() or "SHAKEDOWN" in title.upper():
            continue
        if not start.startswith("2027"):
            continue
        rows.append((title.strip(), start, end, loc))
    events = []
    total = len(rows)
    for index, (title, start, end, loc) in enumerate(rows, start=1):
        start_utc = iso_utc(datetime.fromisoformat(start))
        end_utc = iso_utc(datetime.fromisoformat(end))
        events.append(
            {
                "id": f"motogp-2027-{slug(title)}",
                "seriesId": "motogp",
                "season": 2027,
                "round": index,
                "totalRounds": total,
                "name": title.title(),
                "officialName": title,
                "circuit": loc,
                "location": loc,
                "country": title.replace("GRAND PRIX OF ", "").replace("GRAND PRIX ", "").title(),
                "countryCode": "UN",
                "officialScheduleUrl": "https://www.motogp.com/en/calendar",
                "startDate": start_utc,
                "endDate": end_utc,
                "sessions": [],
                "status": "upcoming",
                "scheduleNote": "Official weekend dates are published. Session times are not yet listed by the MotoGP results API.",
            }
        )
    return events


def simple_event(**kwargs) -> dict:
    tz = kwargs.pop("tz")
    start_day = kwargs.pop("start_day")
    end_day = kwargs.pop("end_day")
    sessions = kwargs.pop("sessions", [])
    start = sessions[0]["startTime"] if sessions else local_bound(start_day, tz)
    end = sessions[-1].get("endTime") or sessions[-1]["startTime"] if sessions else local_bound(end_day, tz, end=True)
    payload = {
        **kwargs,
        "venueTimeZone": tz,
        "startDate": start,
        "endDate": end,
        "sessions": sessions,
        "status": event_status(end),
    }
    return payload


def winner_result(driver: str, team: str = "Unavailable") -> list[dict]:
    return [
        {
            "position": 1,
            "driver": driver,
            "team": team,
            "timeOrGap": "Winner",
        }
    ]


def build_curated() -> list[dict]:
    events: list[dict] = []

    f2_2026 = [
        (1, "Melbourne", "Albert Park", "Melbourne", "Australia", "AU", "Australia/Melbourne", "2026-03-06", "2026-03-08", "N. Tsolov"),
        (2, "Miami", "Miami International Autodrome", "Miami Gardens", "United States", "US", "America/New_York", "2026-05-01", "2026-05-03", "G. Mini"),
        (3, "Montreal", "Circuit Gilles Villeneuve", "Montreal", "Canada", "CA", "America/Toronto", "2026-05-22", "2026-05-24", "M. Stenshorne"),
        (4, "Monaco", "Circuit de Monaco", "Monte Carlo", "Monaco", "MC", "Europe/Monaco", "2026-06-04", "2026-06-07", "N. Tsolov"),
        (5, "Barcelona", "Circuit de Barcelona-Catalunya", "Barcelona", "Spain", "ES", "Europe/Madrid", "2026-06-12", "2026-06-14", "R. Camara"),
        (6, "Spielberg", "Red Bull Ring", "Spielberg", "Austria", "AT", "Europe/Vienna", "2026-06-26", "2026-06-28", "N. Tsolov"),
        (7, "Silverstone", "Silverstone Circuit", "Silverstone", "United Kingdom", "GB", "Europe/London", "2026-07-03", "2026-07-05", "N. Tsolov"),
        (8, "Spa-Francorchamps", "Circuit de Spa-Francorchamps", "Stavelot", "Belgium", "BE", "Europe/Brussels", "2026-07-17", "2026-07-19", "R. Camara"),
        (9, "Budapest", "Hungaroring", "Budapest", "Hungary", "HU", "Europe/Budapest", "2026-07-24", "2026-07-26", "N. Leon"),
        (10, "Monza", "Autodromo Nazionale Monza", "Monza", "Italy", "IT", "Europe/Rome", "2026-09-04", "2026-09-06", "J. Dürksen"),
        (11, "Madrid", "Madring", "Madrid", "Spain", "ES", "Europe/Madrid", "2026-09-11", "2026-09-13", "D. Beganovic"),
        (12, "Baku", "Baku City Circuit", "Baku", "Azerbaijan", "AZ", "Asia/Baku", "2026-09-24", "2026-09-26", "R. Camara"),
        (13, "Lusail", "Lusail International Circuit", "Lusail", "Qatar", "QA", "Asia/Qatar", "2026-11-27", "2026-11-29", "A. Dunne"),
        (14, "Yas Marina", "Yas Marina Circuit", "Abu Dhabi", "United Arab Emirates", "AE", "Asia/Dubai", "2026-12-04", "2026-12-06", "A. Dunne"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end, winner in f2_2026:
        note = "Feature-race winner from the official F2 2026 calendar. Session times were not published on that calendar page."
        if round_no == 12:
            note = "Baku listed two feature races. Feature Race 2 winner: R. Camara. Feature Race 1 winner: A. Dunne. Session times were not published on the calendar page."
        events.append(
            simple_event(
                id=f"f2-2026-{slug(name)}",
                seriesId="f2",
                season=2026,
                round=round_no,
                totalRounds=14,
                name=f"Formula 2 {name}",
                officialName=f"FIA Formula 2 {name} 2026",
                circuit=circuit,
                location=location,
                country=country,
                countryCode=code,
                officialScheduleUrl="https://www.fiaformula2.com/en/racing/2026",
                tz=tz,
                start_day=start,
                end_day=end,
                scheduleNote=note,
            )
        )

    f3_2026 = [
        (1, "Melbourne", "Albert Park", "Melbourne", "Australia", "AU", "Australia/Melbourne", "2026-03-06", "2026-03-08"),
        (2, "Monaco", "Circuit de Monaco", "Monte Carlo", "Monaco", "MC", "Europe/Monaco", "2026-06-04", "2026-06-07"),
        (3, "Barcelona", "Circuit de Barcelona-Catalunya", "Barcelona", "Spain", "ES", "Europe/Madrid", "2026-06-12", "2026-06-14"),
        (4, "Spielberg", "Red Bull Ring", "Spielberg", "Austria", "AT", "Europe/Vienna", "2026-06-26", "2026-06-28"),
        (5, "Silverstone", "Silverstone Circuit", "Silverstone", "United Kingdom", "GB", "Europe/London", "2026-07-03", "2026-07-05"),
        (6, "Spa-Francorchamps", "Circuit de Spa-Francorchamps", "Stavelot", "Belgium", "BE", "Europe/Brussels", "2026-07-17", "2026-07-19"),
        (7, "Budapest", "Hungaroring", "Budapest", "Hungary", "HU", "Europe/Budapest", "2026-07-24", "2026-07-26"),
        (8, "Monza", "Autodromo Nazionale Monza", "Monza", "Italy", "IT", "Europe/Rome", "2026-09-04", "2026-09-06"),
        (9, "Madrid", "Madring", "Madrid", "Spain", "ES", "Europe/Madrid", "2026-09-11", "2026-09-13"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end in f3_2026:
        events.append(
            simple_event(
                id=f"f3-2026-{slug(name)}",
                seriesId="f3",
                season=2026,
                round=round_no,
                totalRounds=9,
                name=f"Formula 3 {name}",
                officialName=f"FIA Formula 3 {name} 2026",
                circuit=circuit,
                location=location,
                country=country,
                countryCode=code,
                officialScheduleUrl="https://www.fiaformula3.com/en/racing/2026",
                tz=tz,
                start_day=start,
                end_day=end,
                scheduleNote="Official F3 2026 weekend dates. Session times were not published on the calendar page.",
            )
        )

    f2_2027 = [
        (1, "Sakhir", "Bahrain International Circuit", "Sakhir", "Bahrain", "BH", "Asia/Bahrain", "2027-03-12", "2027-03-14"),
        (2, "Jeddah", "Jeddah Corniche Circuit", "Jeddah", "Saudi Arabia", "SA", "Asia/Riyadh", "2027-03-19", "2027-03-21"),
        (3, "Melbourne", "Albert Park", "Melbourne", "Australia", "AU", "Australia/Melbourne", "2027-04-02", "2027-04-04"),
        (4, "Montreal", "Circuit Gilles Villeneuve", "Montreal", "Canada", "CA", "America/Toronto", "2027-05-20", "2027-05-23"),
        (5, "Monaco", "Circuit de Monaco", "Monte Carlo", "Monaco", "MC", "Europe/Monaco", "2027-06-03", "2027-06-06"),
        (6, "Silverstone", "Silverstone Circuit", "Silverstone", "United Kingdom", "GB", "Europe/London", "2027-07-02", "2027-07-04"),
        (7, "Spielberg", "Red Bull Ring", "Spielberg", "Austria", "AT", "Europe/Vienna", "2027-07-09", "2027-07-11"),
        (8, "Monza", "Autodromo Nazionale Monza", "Monza", "Italy", "IT", "Europe/Rome", "2027-09-03", "2027-09-05"),
        (9, "Madrid", "Madring", "Madrid", "Spain", "ES", "Europe/Madrid", "2027-09-10", "2027-09-12"),
        (10, "Baku", "Baku City Circuit", "Baku", "Azerbaijan", "AZ", "Asia/Baku", "2027-09-24", "2027-09-26"),
        (11, "Istanbul", "Istanbul Park", "Istanbul", "Türkiye", "TR", "Europe/Istanbul", "2027-10-01", "2027-10-03"),
        (12, "Mexico City", "Autódromo Hermanos Rodríguez", "Mexico City", "Mexico", "MX", "America/Mexico_City", "2027-10-29", "2027-10-31"),
        (13, "Lusail", "Lusail International Circuit", "Lusail", "Qatar", "QA", "Asia/Qatar", "2027-12-03", "2027-12-05"),
        (14, "Yas Island", "Yas Marina Circuit", "Abu Dhabi", "United Arab Emirates", "AE", "Asia/Dubai", "2027-12-10", "2027-12-12"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end in f2_2027:
        events.append(
            simple_event(
                id=f"f2-2027-{slug(name)}",
                seriesId="f2",
                season=2027,
                round=round_no,
                totalRounds=14,
                name=f"Formula 2 {name}",
                officialName=f"FIA Formula 2 {name} 2027",
                circuit=circuit,
                location=location,
                country=country,
                countryCode=code,
                officialScheduleUrl="https://www.fia.com/news/fia-formula-2-and-formula-3-championships-announce-2027-calendars",
                tz=tz,
                start_day=start,
                end_day=end,
                scheduleNote="Official 2027 F2 weekend dates from the FIA announcement. Session times are not yet published.",
            )
        )

    f3_2027 = f2_2027[:9] + [
        (10, "Istanbul", "Istanbul Park", "Istanbul", "Türkiye", "TR", "Europe/Istanbul", "2027-10-01", "2027-10-03")
    ]
    # f3 round numbers differ after Madrid
    f3_2027 = [
        (1, "Sakhir", "Bahrain International Circuit", "Sakhir", "Bahrain", "BH", "Asia/Bahrain", "2027-03-12", "2027-03-14"),
        (2, "Jeddah", "Jeddah Corniche Circuit", "Jeddah", "Saudi Arabia", "SA", "Asia/Riyadh", "2027-03-19", "2027-03-21"),
        (3, "Melbourne", "Albert Park", "Melbourne", "Australia", "AU", "Australia/Melbourne", "2027-04-02", "2027-04-04"),
        (4, "Montreal", "Circuit Gilles Villeneuve", "Montreal", "Canada", "CA", "America/Toronto", "2027-05-20", "2027-05-23"),
        (5, "Monaco", "Circuit de Monaco", "Monte Carlo", "Monaco", "MC", "Europe/Monaco", "2027-06-03", "2027-06-06"),
        (6, "Silverstone", "Silverstone Circuit", "Silverstone", "United Kingdom", "GB", "Europe/London", "2027-07-02", "2027-07-04"),
        (7, "Spielberg", "Red Bull Ring", "Spielberg", "Austria", "AT", "Europe/Vienna", "2027-07-09", "2027-07-11"),
        (8, "Monza", "Autodromo Nazionale Monza", "Monza", "Italy", "IT", "Europe/Rome", "2027-09-03", "2027-09-05"),
        (9, "Madrid", "Madring", "Madrid", "Spain", "ES", "Europe/Madrid", "2027-09-10", "2027-09-12"),
        (10, "Istanbul", "Istanbul Park", "Istanbul", "Türkiye", "TR", "Europe/Istanbul", "2027-10-01", "2027-10-03"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end in f3_2027:
        events.append(
            simple_event(
                id=f"f3-2027-{slug(name)}",
                seriesId="f3",
                season=2027,
                round=round_no,
                totalRounds=10,
                name=f"Formula 3 {name}",
                officialName=f"FIA Formula 3 {name} 2027",
                circuit=circuit,
                location=location,
                country=country,
                countryCode=code,
                officialScheduleUrl="https://www.fia.com/news/fia-formula-2-and-formula-3-championships-announce-2027-calendars",
                tz=tz,
                start_day=start,
                end_day=end,
                scheduleNote="Official 2027 F3 weekend dates from the FIA announcement. Session times are not yet published.",
            )
        )

    return events


def parse_espn_races(path: Path, race_marker: str) -> list[dict]:
    text = path.read_text(errors="replace")
    rows = []
    for line in text.splitlines():
        if not line.startswith("|") or race_marker not in line:
            continue
        cols = [col.strip() for col in line.strip("|").split("|")]
        if len(cols) < 5:
            continue
        rows.append({"date": cols[0], "match": cols[1], "status": cols[2], "detail": cols[3], "venue": cols[4]})
    return rows


MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}


def parse_espn_date(label: str, year: int) -> str | None:
    match = re.search(r"([A-Z][a-z]{2}), ([A-Z][a-z]{2}) (\d{1,2})", label)
    if not match:
        return None
    month = MONTHS[match.group(2)]
    day = int(match.group(3))
    return f"{year:04d}-{month:02d}-{day:02d}"


def build_nascar_and_indy() -> list[dict]:
    events = []
    nascar_path = Path("/home/ubuntu/.cursor/projects/agent/agent-tools/589ae6bd-9cd9-4be4-b20e-b9894ab93f33.txt")
    # Use the Match Details section for ISO start times.
    text = nascar_path.read_text(errors="replace")
    blocks = re.split(r"\n### ", text)
    points_round = 0
    nascar_events = []
    for block in blocks:
        if "Status: Final" not in block and "Status:Final" not in block:
            continue
        title = block.splitlines()[0]
        if "Qualifying" in title or "Duel" in title or "Last Chance" in title or "Heat Race" in title:
            continue
        iso = re.search(r"Start Time ISO: ([0-9T:\-+]+)", block)
        venue = re.search(r"Venue: (.+)", block)
        winner = re.search(r": ([^:]+)$", title)
        if not iso:
            continue
        start = iso_utc(datetime.fromisoformat(iso.group(1)))
        exhibition = "Clash" in title or "All-Star" in title
        if not exhibition:
            points_round += 1
        name = title.split(":")[0]
        name = re.sub(r"^\d+\.\s*", "", name)
        nascar_events.append((start, name, venue.group(1).strip() if venue else "Unavailable", winner.group(1).strip() if winner else None, exhibition, points_round))

    total_points = sum(1 for item in nascar_events if not item[4])
    exhibition_index = 0
    for start, name, venue, winner, exhibition, round_no in nascar_events:
        if exhibition:
            exhibition_index += 1
            round_label = 0
        else:
            round_label = round_no
        sessions = [{"id": f"nascar-2026-{slug(name)}-{start[:10]}-race", "name": "Race", "startTime": start}]
        if winner:
            # winner text looks like "Tyler Reddick (23XI Racing)"
            driver = winner
            team = "Unavailable"
            parsed = re.match(r"(.+?) \((.+)\)$", winner)
            if parsed:
                driver, team = parsed.group(1), parsed.group(2)
            sessions[0]["results"] = winner_result(driver, team)
        events.append(
            {
                "id": f"nascar-2026-{slug(name)}-{start[:10]}",
                "seriesId": "nascar",
                "season": 2026,
                "round": round_label if not exhibition else exhibition_index,
                "totalRounds": total_points,
                "name": name,
                "officialName": name,
                "circuit": venue,
                "location": venue,
                "country": "United States",
                "countryCode": "US",
                "venueTimeZone": "America/New_York",
                "officialScheduleUrl": "https://www.nascar.com/nascar-cup-series/2026/schedule/",
                "startDate": start,
                "endDate": start,
                "sessions": sessions,
                "status": event_status(start),
                "scheduleNote": "Exhibition race; not a championship points round." if exhibition else "Race start time and winner from the published 2026 Cup results listing. Practice and qualifying times are not stored here.",
            }
        )

    indy_path = Path("/home/ubuntu/.cursor/projects/agent/agent-tools/ff5583a1-4f27-448d-90a8-c08e6bc6d252.txt")
    indy_text = indy_path.read_text(errors="replace")
    indy_blocks = re.split(r"\n### ", indy_text)
    indy_races = []
    for block in indy_blocks:
        title = block.splitlines()[0]
        if "— Race:" not in title and " - Race:" not in title:
            continue
        iso = re.search(r"Start Time ISO: ([0-9T:\-+]+)", block)
        venue = re.search(r"Venue: (.+)", block)
        winner = title.split("Race:")[-1].strip()
        name = title.split("—")[0].strip()
        name = re.sub(r"^\d+\.\s*", "", name)
        if not iso:
            continue
        indy_races.append((iso_utc(datetime.fromisoformat(iso.group(1))), name, venue.group(1).strip() if venue else name, winner))
    for index, (start, name, venue, winner) in enumerate(indy_races, start=1):
        sessions = [{
            "id": f"indycar-2026-{index}-race",
            "name": "Race",
            "startTime": start,
            "results": winner_result(winner),
        }]
        events.append(
            {
                "id": f"indycar-2026-{slug(name)}-{index}",
                "seriesId": "indycar",
                "season": 2026,
                "round": index,
                "totalRounds": len(indy_races),
                "name": name,
                "officialName": name,
                "circuit": venue,
                "location": venue,
                "country": "United States" if "Markham" not in venue else "Canada",
                "countryCode": "CA" if "Markham" in venue else "US",
                "officialScheduleUrl": "https://www.indycar.com/Schedule",
                "startDate": start,
                "endDate": start,
                "sessions": sessions,
                "status": event_status(start),
                "scheduleNote": "Race start and winner from the published 2026 IndyCar results listing. Team names were blank on the official standings table, so the winner team is marked unavailable.",
            }
        )
    return events


def build_indy_2027() -> list[dict]:
    # Official IndyCar schedule page, race start times in ET, fetched 27 Dec 2026.
    races = [
        (1, "Firestone Grand Prix of St. Petersburg", "Streets of St. Petersburg", "St. Petersburg", "US", "America/New_York", "2027-03-07", "12:00"),
        (2, "Wurth 250", "Phoenix Raceway", "Avondale", "US", "America/Phoenix", "2027-03-13", "21:00"),
        (3, "Java House Grand Prix of Arlington", "Streets of Arlington", "Arlington", "US", "America/Chicago", "2027-03-21", "12:30"),
        (4, "Children's of Alabama Indy Grand Prix", "Barber Motorsports Park", "Birmingham", "US", "America/Chicago", "2027-04-04", "13:00"),
        (5, "Acura Grand Prix of Long Beach", "Streets of Long Beach", "Long Beach", "US", "America/Los_Angeles", "2027-04-18", "17:30"),
        (6, "Kansas Speedway", "Kansas Speedway", "Kansas City", "US", "America/Chicago", "2027-05-08", "15:00"),
        (7, "Sonsio Grand Prix", "IMS Road Course", "Indianapolis", "US", "America/Indiana/Indianapolis", "2027-05-15", "14:00"),
        (8, "Indianapolis 500", "Indianapolis Motor Speedway", "Indianapolis", "US", "America/Indiana/Indianapolis", "2027-05-30", "10:00"),
        (9, "Chevrolet Detroit Grand Prix", "Streets of Detroit", "Detroit", "US", "America/Detroit", "2027-06-06", "12:30"),
        (10, "Bommarito Automotive Group 500", "World Wide Technology Raceway", "Madison", "US", "America/Chicago", "2027-06-13", "20:00"),
        (11, "XPEL Grand Prix at Road America", "Road America", "Elkhart Lake", "US", "America/Chicago", "2027-06-27", "14:00"),
        (12, "Honda Indy 200 at Mid-Ohio", "Mid-Ohio Sports Car Course", "Lexington", "US", "America/New_York", "2027-07-04", "13:00"),
        (13, "Circuit de Barcelona-Catalunya", "Circuit de Barcelona-Catalunya", "Barcelona", "ES", "Europe/Madrid", "2027-07-18", "11:00"),
        (14, "OnlyBulls Grand Prix of Portland", "Portland International Raceway", "Portland", "US", "America/Los_Angeles", "2027-08-01", "14:30"),
        (15, "Ontario Honda Dealers Indy at Markham", "Streets of Markham", "Markham", "CA", "America/Toronto", "2027-08-15", "12:00"),
        (16, "Snap-on IndyCar Weekend Race 1", "Milwaukee Mile", "West Allis", "US", "America/Chicago", "2027-08-28", "15:30"),
        (17, "Snap-on IndyCar Weekend Race 2", "Milwaukee Mile", "West Allis", "US", "America/Chicago", "2027-08-29", "13:00"),
        (18, "IndyCar Grand Prix of Monterey", "WeatherTech Raceway Laguna Seca", "Monterey", "US", "America/Los_Angeles", "2027-09-05", "14:30"),
    ]
    events = []
    eastern = ZoneInfo("America/New_York")
    for round_no, name, circuit, location, code, tz, day, hhmm in races:
        hour, minute = (int(part) for part in hhmm.split(":"))
        year, month, date = (int(part) for part in day.split("-"))
        # Official page lists these clock times as ET.
        start = iso_utc(datetime(year, month, date, hour, minute, tzinfo=eastern))
        events.append(
            {
                "id": f"indycar-2027-{round_no}",
                "seriesId": "indycar",
                "season": 2027,
                "round": round_no,
                "totalRounds": 18,
                "name": name,
                "officialName": name,
                "circuit": circuit,
                "location": location,
                "country": "Spain" if code == "ES" else "Canada" if code == "CA" else "United States",
                "countryCode": code,
                "venueTimeZone": tz,
                "officialScheduleUrl": "https://www.indycar.com/Schedule",
                "startDate": start,
                "endDate": start,
                "sessions": [{"id": f"indycar-2027-{round_no}-race", "name": "Race", "startTime": start}],
                "status": "upcoming",
                "scheduleNote": "Race start time from the official IndyCar schedule, listed in Eastern Time.",
            }
        )
    return events


def build_nascar_2027() -> list[dict]:
    races = [
        ("2027-02-13", "Wheatley Vodka Clash", "Daytona International Speedway", True),
        ("2027-02-21", "Daytona 500", "Daytona International Speedway", False),
        ("2027-02-28", "Autotrader 400", "EchoPark Speedway", False),
        ("2027-03-07", "DuraMAX Texas Grand Prix", "Circuit of the Americas", False),
        ("2027-03-14", "Phoenix Raceway", "Phoenix Raceway", False),
        ("2027-03-21", "Las Vegas Motor Speedway", "Las Vegas Motor Speedway", False),
        ("2027-04-04", "Darlington Raceway", "Darlington Raceway", False),
        ("2027-04-11", "Bristol Motor Speedway", "Bristol Motor Speedway", False),
        ("2027-04-18", "Cook Out 400", "Martinsville Speedway", False),
        ("2027-04-25", "Jack Link's 500", "Talladega Superspeedway", False),
        ("2027-05-02", "Würth 400", "Texas Motor Speedway", False),
        ("2027-05-09", "Kansas Speedway", "Kansas Speedway", False),
        ("2027-05-16", "Dover Motor Speedway", "Dover Motor Speedway", False),
        ("2027-05-23", "All-Star Race", "North Wilkesboro Speedway", True),
        ("2027-05-30", "Coca-Cola 600", "Charlotte Motor Speedway", False),
        ("2027-06-06", "Nashville Superspeedway", "Nashville Superspeedway", False),
        ("2027-06-13", "Great American Getaway 400", "Pocono Raceway", False),
        ("2027-06-20", "Michigan International Speedway", "Michigan International Speedway", False),
        ("2027-06-27", "Chicagoland Speedway", "Chicagoland Speedway", False),
        ("2027-07-04", "Iowa Speedway", "Iowa Speedway", False),
        ("2027-07-11", "Toyota/Save Mart 350", "Sonoma Raceway", False),
        ("2027-07-18", "Dollar Tree 400", "EchoPark Speedway", False),
        ("2027-07-25", "Brickyard 400", "Indianapolis Motor Speedway", False),
        ("2027-08-01", "Naval Base Coronado", "Naval Base Coronado", False),
        ("2027-08-14", "Bass Pro Shops Night Race", "Bristol Motor Speedway", False),
        ("2027-08-22", "Enjoy Illinois 300", "World Wide Technology Raceway", False),
        ("2027-08-28", "Coke Zero Sugar 400", "Daytona International Speedway", False),
        ("2027-09-05", "Southern 500", "Darlington Raceway", False),
        ("2027-09-11", "Richmond Raceway", "Richmond Raceway", False),
        ("2027-09-19", "Watkins Glen International", "Watkins Glen International", False),
        ("2027-09-26", "New Hampshire Motor Speedway", "New Hampshire Motor Speedway", False),
        ("2027-10-03", "Kansas Speedway", "Kansas Speedway", False),
        ("2027-10-10", "Las Vegas Motor Speedway", "Las Vegas Motor Speedway", False),
        ("2027-10-17", "Charlotte Motor Speedway", "Charlotte Motor Speedway", False),
        ("2027-10-24", "Freeway Insurance 500", "Phoenix Raceway", False),
        ("2027-10-31", "YellaWood 500", "Talladega Superspeedway", False),
        ("2027-11-07", "Xfinity 500", "Martinsville Speedway", False),
        ("2027-11-14", "Homestead-Miami Speedway", "Homestead-Miami Speedway", False),
    ]
    events = []
    points = 0
    exhibition = 0
    total_points = sum(1 for item in races if not item[3])
    for day, name, venue, is_exhibition in races:
        if is_exhibition:
            exhibition += 1
            round_no = exhibition
        else:
            points += 1
            round_no = points
        start = local_bound(day, "America/New_York")
        end = local_bound(day, "America/New_York", end=True)
        events.append(
            {
                "id": f"nascar-2027-{slug(name)}-{day}",
                "seriesId": "nascar",
                "season": 2027,
                "round": round_no,
                "totalRounds": total_points,
                "name": name,
                "officialName": name,
                "circuit": venue,
                "location": venue,
                "country": "United States",
                "countryCode": "US",
                "venueTimeZone": "America/New_York",
                "officialScheduleUrl": "https://www.nascar.com/news-media/2026/08/26/2027-nascar-schedule-confirmed-dates-tracks-for-all-three-national-series/",
                "startDate": start,
                "endDate": end,
                "sessions": [],
                "status": "upcoming",
                "scheduleNote": "Official 2027 date only. NASCAR has not published start times. Exhibition race." if is_exhibition else "Official 2027 date only. NASCAR has not published start times.",
            }
        )
    return events


def build_other_series() -> list[dict]:
    events = []
    wec_2026 = [
        (1, "6 Hours of Imola", "Autodromo Enzo e Dino Ferrari", "Imola", "Italy", "IT", "Europe/Rome", "2026-04-17", "2026-04-19"),
        (2, "6 Hours of Spa-Francorchamps", "Circuit de Spa-Francorchamps", "Stavelot", "Belgium", "BE", "Europe/Brussels", "2026-05-07", "2026-05-09"),
        (3, "24 Hours of Le Mans", "Circuit de la Sarthe", "Le Mans", "France", "FR", "Europe/Paris", "2026-06-10", "2026-06-14"),
        (4, "6 Hours of São Paulo", "Interlagos", "São Paulo", "Brazil", "BR", "America/Sao_Paulo", "2026-07-10", "2026-07-12"),
        (5, "Lone Star Le Mans", "Circuit of the Americas", "Austin", "United States", "US", "America/Chicago", "2026-09-04", "2026-09-06"),
        (6, "6 Hours of Fuji", "Fuji Speedway", "Oyama", "Japan", "JP", "Asia/Tokyo", "2026-09-25", "2026-09-27"),
        (7, "6 Hours of Barcelona", "Circuit de Barcelona-Catalunya", "Barcelona", "Spain", "ES", "Europe/Madrid", "2026-10-16", "2026-10-18"),
        (8, "6 Hours of Monza", "Autodromo Nazionale Monza", "Monza", "Italy", "IT", "Europe/Rome", "2026-11-06", "2026-11-08"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end in wec_2026:
        events.append(simple_event(
            id=f"wec-2026-{slug(name)}", seriesId="wec", season=2026, round=round_no, totalRounds=8,
            name=name, officialName=name, circuit=circuit, location=location, country=country, countryCode=code,
            officialScheduleUrl="https://www.fiawec.com/en/page/official-programme", tz=tz, start_day=start, end_day=end,
            scheduleNote="Official 2026 WEC event dates. Qatar and Bahrain were replaced by Barcelona and Monza. Session times are stored only when copied from an official timetable; otherwise they are unavailable here.",
        ))
    # Attach published local session times for Imola and Le Mans only.
    for event in events:
        if event["id"] == "wec-2026-6-hours-of-imola":
            event["sessions"] = [
                {"id": "wec-imola-fp1", "name": "Practice 1", "startTime": iso_utc(datetime(2026, 4, 17, 10, 15, tzinfo=ZoneInfo("Europe/Rome")))},
                {"id": "wec-imola-fp2", "name": "Practice 2", "startTime": iso_utc(datetime(2026, 4, 17, 15, 15, tzinfo=ZoneInfo("Europe/Rome")))},
                {"id": "wec-imola-fp3", "name": "Practice 3", "startTime": iso_utc(datetime(2026, 4, 18, 10, 30, tzinfo=ZoneInfo("Europe/Rome")))},
                {"id": "wec-imola-race", "name": "Race", "startTime": iso_utc(datetime(2026, 4, 19, 13, 0, tzinfo=ZoneInfo("Europe/Rome")))},
            ]
            event["startDate"] = event["sessions"][0]["startTime"]
            event["endDate"] = event["sessions"][-1]["startTime"]
        if event["id"] == "wec-2026-24-hours-of-le-mans":
            event["sessions"] = [
                {"id": "wec-lemans-fp1", "name": "Practice 1", "startTime": iso_utc(datetime(2026, 6, 10, 14, 0, tzinfo=ZoneInfo("Europe/Paris")))},
                {"id": "wec-lemans-race", "name": "Race", "startTime": iso_utc(datetime(2026, 6, 13, 16, 0, tzinfo=ZoneInfo("Europe/Paris")))},
            ]

    wec_2027 = [
        (1, "Qatar 1812km", "Lusail International Circuit", "Lusail", "Qatar", "QA", "Asia/Qatar", "2027-03-25", "2027-03-27"),
        (2, "6 Hours of Imola", "Autodromo Enzo e Dino Ferrari", "Imola", "Italy", "IT", "Europe/Rome", "2027-04-09", "2027-04-11"),
        (3, "6 Hours of Silverstone", "Silverstone Circuit", "Silverstone", "United Kingdom", "GB", "Europe/London", "2027-04-23", "2027-04-25"),
        (4, "6 Hours of Spa-Francorchamps", "Circuit de Spa-Francorchamps", "Stavelot", "Belgium", "BE", "Europe/Brussels", "2027-05-13", "2027-05-15"),
        (5, "24 Hours of Le Mans", "Circuit de la Sarthe", "Le Mans", "France", "FR", "Europe/Paris", "2027-06-09", "2027-06-13"),
        (6, "6 Hours of São Paulo", "Interlagos", "São Paulo", "Brazil", "BR", "America/Sao_Paulo", "2027-07-09", "2027-07-11"),
        (7, "Lone Star Le Mans", "Circuit of the Americas", "Austin", "United States", "US", "America/Chicago", "2027-09-10", "2027-09-12"),
        (8, "6 Hours of Fuji", "Fuji Speedway", "Oyama", "Japan", "JP", "Asia/Tokyo", "2027-09-24", "2027-09-26"),
        (9, "8 Hours of Bahrain", "Bahrain International Circuit", "Sakhir", "Bahrain", "BH", "Asia/Bahrain", "2027-11-04", "2027-11-06"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end in wec_2027:
        events.append(simple_event(
            id=f"wec-2027-{slug(name)}", seriesId="wec", season=2027, round=round_no, totalRounds=9,
            name=name, officialName=name, circuit=circuit, location=location, country=country, countryCode=code,
            officialScheduleUrl="https://www.fiawec.com/en/news/fia-wec-reveals-nine-round-2027-calendar-as-series-expands/13598",
            tz=tz, start_day=start, end_day=end,
            scheduleNote="Official 2027 WEC dates. Session times are not yet stored.",
        ))

    wrc_2026 = [
        (1, "Rallye Monte-Carlo", "Monaco", "MC", "Europe/Monaco", "2026-01-22", "2026-01-25", "Oliver Solberg"),
        (2, "Rally Sweden", "Sweden", "SE", "Europe/Stockholm", "2026-02-12", "2026-02-15", "Elfyn Evans"),
        (3, "Safari Rally Kenya", "Kenya", "KE", "Africa/Nairobi", "2026-03-12", "2026-03-15", "Takamoto Katsuta"),
        (4, "Croatia Rally", "Croatia", "HR", "Europe/Zagreb", "2026-04-09", "2026-04-12", "Takamoto Katsuta"),
        (5, "Rally Islas Canarias", "Spain", "ES", "Atlantic/Canary", "2026-04-23", "2026-04-26", "Sébastien Ogier"),
        (6, "Rally de Portugal", "Portugal", "PT", "Europe/Lisbon", "2026-05-07", "2026-05-10", "Thierry Neuville"),
        (7, "Rally Japan", "Japan", "JP", "Asia/Tokyo", "2026-05-28", "2026-05-31", "Elfyn Evans"),
        (8, "Acropolis Rally Greece", "Greece", "GR", "Europe/Athens", "2026-06-25", "2026-06-28", "Sébastien Ogier"),
        (9, "Rally Estonia", "Estonia", "EE", "Europe/Tallinn", "2026-07-16", "2026-07-19", "Sami Pajari"),
        (10, "Rally Finland", "Finland", "FI", "Europe/Helsinki", "2026-07-30", "2026-08-02", "Sami Pajari"),
        (11, "Rally del Paraguay", "Paraguay", "PY", "America/Asuncion", "2026-08-27", "2026-08-30", "Sami Pajari"),
        (12, "Rally Chile Biobío", "Chile", "CL", "America/Santiago", "2026-09-10", "2026-09-13", "Oliver Solberg"),
        (13, "Rally Italia Sardegna", "Italy", "IT", "Europe/Rome", "2026-10-01", "2026-10-04", "Oliver Solberg"),
    ]
    for round_no, name, country, code, tz, start, end, winner in wrc_2026:
        events.append(simple_event(
            id=f"wrc-2026-{slug(name)}", seriesId="wrc", season=2026, round=round_no, totalRounds=13,
            name=name, officialName=f"WRC {name} 2026", circuit=name, location=country, country=country, countryCode=code,
            officialScheduleUrl="https://www.wrc.com/en/results-and-standings", tz=tz, start_day=start, end_day=end,
            scheduleNote=f"Official 2026 dates and winner: {winner}. Stage times are not stored. Saudi Arabia was not on the completed 2026 calendar.",
        ))

    wrc_2027 = [
        (1, "Rallye Monte-Carlo", "Monaco", "MC", "Europe/Monaco", "2027-01-21", "2027-01-24"),
        (2, "Rally Sweden", "Sweden", "SE", "Europe/Stockholm", "2027-02-18", "2027-02-21"),
        (3, "Safari Rally Kenya", "Kenya", "KE", "Africa/Nairobi", "2027-03-18", "2027-03-21"),
        (4, "Croatia Rally", "Croatia", "HR", "Europe/Zagreb", "2027-04-08", "2027-04-11"),
        (5, "Rally Islas Canarias", "Spain", "ES", "Atlantic/Canary", "2027-05-06", "2027-05-09"),
        (6, "Rally Japan", "Japan", "JP", "Asia/Tokyo", "2027-06-03", "2027-06-06"),
        (7, "Acropolis Rally Greece", "Greece", "GR", "Europe/Athens", "2027-06-24", "2027-06-27"),
        (8, "Rally d'Italia", "Italy", "IT", "Europe/Rome", "2027-07-08", "2027-07-11"),
        (9, "Rally Estonia", "Estonia", "EE", "Europe/Tallinn", "2027-07-22", "2027-07-25"),
        (10, "Rally Finland", "Finland", "FI", "Europe/Helsinki", "2027-07-29", "2027-08-01"),
        (11, "Rally US", "United States", "US", "America/New_York", "2027-08-26", "2027-08-29"),
        (12, "Rally Scotland", "United Kingdom", "GB", "Europe/London", "2027-09-30", "2027-10-03"),
        (13, "Rally del Paraguay", "Paraguay", "PY", "America/Asuncion", "2027-10-21", "2027-10-24"),
        (14, "Rally Chile Biobío", "Chile", "CL", "America/Santiago", "2027-11-04", "2027-11-07"),
        (15, "Rally Saudi Arabia", "Saudi Arabia", "SA", "Asia/Riyadh", "2027-11-24", "2027-11-27"),
    ]
    for round_no, name, country, code, tz, start, end in wrc_2027:
        events.append(simple_event(
            id=f"wrc-2027-{slug(name)}", seriesId="wrc", season=2027, round=round_no, totalRounds=15,
            name=name, officialName=f"WRC {name} 2027", circuit=name, location=country, country=country, countryCode=code,
            officialScheduleUrl="https://www.wrc.com/en/calendar", tz=tz, start_day=start, end_day=end,
            scheduleNote="Official 2027 WRC dates. Stage times are not published on the calendar page.",
        ))

    fe_2026 = [
        (1, "São Paulo", "São Paulo Street Circuit", "São Paulo", "Brazil", "BR", "America/Sao_Paulo", "2025-12-06", "2025-12-06", "Dennis"),
        (2, "Mexico City", "Autódromo Hermanos Rodríguez", "Mexico City", "Mexico", "MX", "America/Mexico_City", "2026-01-10", "2026-01-10", "Cassidy"),
        (3, "Miami", "Miami", "Miami", "United States", "US", "America/New_York", "2026-01-31", "2026-01-31", "Evans"),
        (4, "Jeddah", "Jeddah Corniche Circuit", "Jeddah", "Saudi Arabia", "SA", "Asia/Riyadh", "2026-02-13", "2026-02-13", "Wehrlein"),
        (5, "Jeddah", "Jeddah Corniche Circuit", "Jeddah", "Saudi Arabia", "SA", "Asia/Riyadh", "2026-02-14", "2026-02-14", "Da Costa"),
        (6, "Madrid", "Madrid", "Madrid", "Spain", "ES", "Europe/Madrid", "2026-03-21", "2026-03-21", "Da Costa"),
        (7, "Berlin", "Tempelhof", "Berlin", "Germany", "DE", "Europe/Berlin", "2026-05-02", "2026-05-02", "Müller"),
        (8, "Berlin", "Tempelhof", "Berlin", "Germany", "DE", "Europe/Berlin", "2026-05-03", "2026-05-03", "Evans"),
        (9, "Monaco", "Circuit de Monaco", "Monaco", "Monaco", "MC", "Europe/Monaco", "2026-05-16", "2026-05-16", "De Vries"),
        (10, "Monaco", "Circuit de Monaco", "Monaco", "Monaco", "MC", "Europe/Monaco", "2026-05-17", "2026-05-17", "Rowland"),
        (11, "Sanya", "Sanya", "Sanya", "China", "CN", "Asia/Shanghai", "2026-06-20", "2026-06-20", "Dennis"),
        (12, "Shanghai", "Shanghai", "Shanghai", "China", "CN", "Asia/Shanghai", "2026-07-04", "2026-07-04", "Wehrlein"),
        (13, "Shanghai", "Shanghai", "Shanghai", "China", "CN", "Asia/Shanghai", "2026-07-05", "2026-07-05", "Di Grassi"),
        (14, "Tokyo", "Tokyo", "Tokyo", "Japan", "JP", "Asia/Tokyo", "2026-07-25", "2026-07-25", "Ticktum"),
        (15, "Tokyo", "Tokyo", "Tokyo", "Japan", "JP", "Asia/Tokyo", "2026-07-26", "2026-07-26", "De Vries"),
        (16, "London", "London", "London", "United Kingdom", "GB", "Europe/London", "2026-08-15", "2026-08-15", "Wehrlein"),
        (17, "London", "London", "London", "United Kingdom", "GB", "Europe/London", "2026-08-16", "2026-08-16", "Barnard"),
    ]
    for round_no, name, circuit, location, country, code, tz, start, end, winner in fe_2026:
        events.append(simple_event(
            id=f"formula-e-2026-{round_no}", seriesId="formula-e", season=2026, round=round_no, totalRounds=17,
            name=f"Formula E {name}", officialName=f"Formula E {name} 2026", circuit=circuit, location=location,
            country=country, countryCode=code, officialScheduleUrl="https://www.fiaformulae.com/en/calendar?season=12",
            tz=tz, start_day=start, end_day=end,
            scheduleNote=f"Official Season 12 date. Winner listed by the official calendar: {winner}. Race start time was not stored.",
        ))

    fe_2027 = [
        (1, "Mexico City", "2027-01-16", "2027-01-16", "Mexico", "MX", "America/Mexico_City"),
        (2, "Austin", "2027-02-06", "2027-02-06", "United States", "US", "America/Chicago"),
        (3, "Miami", "2027-02-20", "2027-02-20", "United States", "US", "America/New_York"),
        (4, "São Paulo", "2027-03-13", "2027-03-13", "Brazil", "BR", "America/Sao_Paulo"),
        (5, "Sanya", "2027-04-03", "2027-04-03", "China", "CN", "Asia/Shanghai"),
        (6, "Jeddah", "2027-04-16", "2027-04-16", "Saudi Arabia", "SA", "Asia/Riyadh"),
        (7, "Jeddah", "2027-04-17", "2027-04-17", "Saudi Arabia", "SA", "Asia/Riyadh"),
        (8, "Monaco", "2027-05-01", "2027-05-01", "Monaco", "MC", "Europe/Monaco"),
        (9, "Monaco", "2027-05-02", "2027-05-02", "Monaco", "MC", "Europe/Monaco"),
        (10, "Berlin", "2027-05-08", "2027-05-08", "Germany", "DE", "Europe/Berlin"),
        (11, "Berlin", "2027-05-09", "2027-05-09", "Germany", "DE", "Europe/Berlin"),
        (12, "Brands Hatch", "2027-05-29", "2027-05-29", "United Kingdom", "GB", "Europe/London"),
        (13, "Brands Hatch", "2027-05-30", "2027-05-30", "United Kingdom", "GB", "Europe/London"),
        (14, "Zandvoort", "2027-06-18", "2027-06-18", "Netherlands", "NL", "Europe/Amsterdam"),
        (15, "Zandvoort", "2027-06-19", "2027-06-19", "Netherlands", "NL", "Europe/Amsterdam"),
        (16, "Madrid", "2027-06-26", "2027-06-26", "Spain", "ES", "Europe/Madrid"),
        (17, "Madrid", "2027-06-27", "2027-06-27", "Spain", "ES", "Europe/Madrid"),
        (18, "Shanghai", "2027-07-10", "2027-07-10", "China", "CN", "Asia/Shanghai"),
        (19, "Shanghai", "2027-07-11", "2027-07-11", "China", "CN", "Asia/Shanghai"),
        (20, "Tokyo", "2027-07-24", "2027-07-24", "Japan", "JP", "Asia/Tokyo"),
        (21, "Tokyo", "2027-07-25", "2027-07-25", "Japan", "JP", "Asia/Tokyo"),
    ]
    for round_no, name, start, end, country, code, tz in fe_2027:
        note = "Official 2027 Formula E date."
        sessions = []
        if round_no == 1:
            # Official calendar: race local time 15:05 Mexico City.
            start_time = iso_utc(datetime(2027, 1, 16, 15, 5, tzinfo=ZoneInfo("America/Mexico_City")))
            sessions = [{"id": "formula-e-2027-1-race", "name": "Race", "startTime": start_time}]
            note = "Official calendar lists the Mexico City race at 15:05 local time."
        events.append(simple_event(
            id=f"formula-e-2027-{round_no}", seriesId="formula-e", season=2027, round=round_no, totalRounds=21,
            name=f"Formula E {name}", officialName=f"Formula E {name} 2027", circuit=name, location=name,
            country=country, countryCode=code, officialScheduleUrl="https://www.fiaformulae.com/en/calendar",
            tz=tz, start_day=start, end_day=end, sessions=sessions, scheduleNote=note,
        ))

    imsa_2026 = [
        (1, "Rolex 24 At Daytona", "Daytona International Speedway", "Daytona Beach", "America/New_York", "2026-01-21", "2026-01-25"),
        (2, "Mobil 1 Twelve Hours of Sebring", "Sebring International Raceway", "Sebring", "America/New_York", "2026-03-18", "2026-03-21"),
        (3, "Acura Grand Prix of Long Beach", "Long Beach Street Circuit", "Long Beach", "America/Los_Angeles", "2026-04-17", "2026-04-18"),
        (4, "Monterey SportsCar Championship", "WeatherTech Raceway Laguna Seca", "Monterey", "America/Los_Angeles", "2026-05-02", "2026-05-03"),
        (5, "Chevrolet Detroit Sports Car Classic", "Detroit Street Circuit", "Detroit", "America/Detroit", "2026-05-29", "2026-05-30"),
        (6, "Sahlen's Six Hours of The Glen", "Watkins Glen International", "Watkins Glen", "America/New_York", "2026-06-25", "2026-06-28"),
        (7, "Chevrolet Grand Prix", "Canadian Tire Motorsport Park", "Bowmanville", "America/Toronto", "2026-07-10", "2026-07-12"),
        (8, "Motul SportsCar Endurance Grand Prix", "Road America", "Elkhart Lake", "America/Chicago", "2026-07-30", "2026-08-02"),
        (9, "Michelin GT Challenge at VIR", "Virginia International Raceway", "Alton", "America/New_York", "2026-08-21", "2026-08-23"),
        (10, "Battle on the Bricks", "Indianapolis Motor Speedway", "Indianapolis", "America/Indiana/Indianapolis", "2026-09-18", "2026-09-20"),
        (11, "Motul Petit Le Mans", "Michelin Raceway Road Atlanta", "Braselton", "America/New_York", "2026-09-30", "2026-10-03"),
    ]
    for round_no, name, circuit, location, tz, start, end in imsa_2026:
        country = "Canada" if "Bowmanville" in location else "United States"
        events.append(simple_event(
            id=f"imsa-2026-{slug(name)}", seriesId="imsa", season=2026, round=round_no, totalRounds=11,
            name=name, officialName=name, circuit=circuit, location=location, country=country,
            countryCode="CA" if country == "Canada" else "US",
            officialScheduleUrl="https://www.imsa.com/competitors/2026-imsa-weathertech-sportscar-championship-event-information/",
            tz=tz, start_day=start, end_day=end,
            scheduleNote="Official 2026 IMSA event window. Session times are not stored except where noted on the event page.",
        ))

    imsa_2027 = [
        (1, "Rolex 24 At Daytona", "Daytona International Speedway", "Daytona Beach", "America/New_York", "2027-01-27", "2027-01-31"),
        (2, "Mobil 1 Twelve Hours of Sebring", "Sebring International Raceway", "Sebring", "America/New_York", "2027-03-17", "2027-03-20"),
        (3, "Acura Grand Prix of Long Beach", "Long Beach Street Circuit", "Long Beach", "America/Los_Angeles", "2027-04-16", "2027-04-17"),
        (4, "Laguna Seca", "WeatherTech Raceway Laguna Seca", "Monterey", "America/Los_Angeles", "2027-04-30", "2027-05-02"),
        (5, "Chevrolet Detroit Sports Car Classic", "Detroit Street Circuit", "Detroit", "America/Detroit", "2027-06-04", "2027-06-05"),
        (6, "Sahlen's Six Hours of The Glen", "Watkins Glen International", "Watkins Glen", "America/New_York", "2027-06-24", "2027-06-27"),
        (7, "Chevrolet Grand Prix", "Canadian Tire Motorsport Park", "Bowmanville", "America/Toronto", "2027-07-09", "2027-07-11"),
        (8, "Motul SportsCar Endurance Grand Prix", "Road America", "Elkhart Lake", "America/Chicago", "2027-08-05", "2027-08-08"),
        (9, "Michelin GT Challenge at VIR", "Virginia International Raceway", "Alton", "America/New_York", "2027-08-20", "2027-08-22"),
        (10, "Battle on the Bricks", "Indianapolis Motor Speedway", "Indianapolis", "America/Indiana/Indianapolis", "2027-09-17", "2027-09-19"),
        (11, "Motul Petit Le Mans", "Michelin Raceway Road Atlanta", "Braselton", "America/New_York", "2027-10-06", "2027-10-09"),
    ]
    for round_no, name, circuit, location, tz, start, end in imsa_2027:
        country = "Canada" if "Bowmanville" in location else "United States"
        events.append(simple_event(
            id=f"imsa-2027-{slug(name)}", seriesId="imsa", season=2027, round=round_no, totalRounds=11,
            name=name, officialName=name, circuit=circuit, location=location, country=country,
            countryCode="CA" if country == "Canada" else "US",
            officialScheduleUrl="https://www.imsa.com/2027/schedule/",
            tz=tz, start_day=start, end_day=end,
            scheduleNote="Official 2027 IMSA WeatherTech dates. Session times are not yet stored.",
        ))
    return events


def parse_roster(path: Path) -> dict[str, str]:
    html = path.read_text(errors="replace")
    pairs = re.findall(
        r'<p class="[^"]*">([^<]+)</p><p class="[^"]*">([^<]+)</p></a></span><span class="[^"]*"><p class="[^"]*">([^<]+)</p>',
        html,
    )
    mapping = {}
    for first, last, team in pairs:
        mapping[fold(last)] = team.strip()
        mapping[fold(f"{first} {last}")] = team.strip()
        mapping[fold(f"{first[0]} {last}")] = team.strip()
    return mapping


def parse_f2f3_standings(series: str) -> dict:
    drivers_html = (DATA / f"{series}-2026-drivers.html").read_text(errors="replace")
    teams_html = (DATA / f"{series}-2026-teams.html").read_text(errors="replace")
    roster = parse_roster(DATA / f"{series}-roster.html") if (DATA / f"{series}-roster.html").exists() else parse_roster(DATA / f"{series}-drivers.html")

    def rows(html: str) -> list[tuple[int, str, int]]:
        found = re.findall(
            r'e-Wj0W_position[^"]*"[^>]*>(\d+)</span><span class="e-Wj0W_text_trim">([^<]+)</span>.*?text_trim">(\d+)</td></tr>',
            html,
            flags=re.S,
        )
        # The last numeric cell is points only if the regex captured the last td. Fallback below.
        return [(int(pos), name, int(points)) for pos, name, points in found]

    driver_rows = rows(drivers_html)
    if not driver_rows:
        # More reliable: split table rows and take first label and last integer.
        driver_rows = extract_table_rows(drivers_html)
    team_rows = extract_table_rows(teams_html)
    drivers = []
    for position, name, points in driver_rows:
        last = name.split()[-1]
        team = roster.get(fold(name)) or roster.get(fold(last)) or "Unavailable"
        drivers.append({"position": position, "driver": name, "team": team, "points": points})
    teams = [{"position": position, "team": name, "points": points} for position, name, points in team_rows]
    return {
        "seriesId": series,
        "season": 2026,
        "updatedAt": SNAPSHOT_AT,
        "source": f"Official {series.upper()} standings pages, snapshotted 27 December 2026",
        "timestampLabel": "Snapshot saved",
        "drivers": drivers,
        "teams": teams,
    }


def extract_table_rows(html: str) -> list[tuple[int, str, int]]:
    caption = html.find("Standings Table")
    table_start = html.rfind("<table", 0, caption if caption >= 0 else len(html))
    table_end = html.find("</table>", caption if caption >= 0 else 0)
    table = html[table_start:table_end]
    body = re.search(r"<tbody\b[^>]*>([\s\S]*?)</tbody>", table)
    if not body:
        return []
    rows = []
    for row in re.findall(r"<tr\b[^>]*>[\s\S]*?</tr>", body.group(1)):
        position = re.search(r'e-Wj0W_position[^"]*"[^>]*>(\d+)</span>', row)
        labels = re.findall(r'<span class="e-Wj0W_text_trim">([^<]+)</span>', row)
        points = re.findall(r"<th\b[^>]*>(\d+)</th>", row)
        label = next((item.strip() for item in labels if not item.strip().isdigit()), "")
        if not position or not label or not points:
            continue
        rows.append((int(position.group(1)), label, int(points[-1])))
    return rows


def build_f1_standings() -> dict:
    drivers_raw = json.loads((DATA / "f1-current-drivers.json").read_text())
    teams_raw = json.loads((DATA / "f1-current-constructors.json").read_text())
    driver_list = drivers_raw["MRData"]["StandingsTable"]["StandingsLists"][0]["DriverStandings"]
    team_list = teams_raw["MRData"]["StandingsTable"]["StandingsLists"][0]["ConstructorStandings"]
    return {
        "seriesId": "f1",
        "season": int(drivers_raw["MRData"]["StandingsTable"]["season"]),
        "updatedAt": SNAPSHOT_AT,
        "source": "Jolpica F1 API",
        "timestampLabel": "Snapshot saved",
        "drivers": [
            {
                "position": int(item["position"]),
                "driver": f"{item['Driver']['givenName']} {item['Driver']['familyName']}",
                "nationality": item["Driver"].get("nationality"),
                "team": item["Constructors"][0]["name"],
                "points": int(float(item["points"])),
                "wins": int(item["wins"]),
            }
            for item in driver_list
        ],
        "teams": [
            {
                "position": int(item["position"]),
                "team": item["Constructor"]["name"],
                "points": int(float(item["points"])),
                "wins": int(item["wins"]),
            }
            for item in team_list
        ],
    }


def build_motogp_standings() -> dict:
    riders = json.loads((DATA / "st-rider.json").read_text())["classification"]["rider"]
    constructors = json.loads((DATA / "st-CONSTRUCTOR.json").read_text())["classification"]["constructor"]
    return {
        "seriesId": "motogp",
        "season": 2026,
        "updatedAt": SNAPSHOT_AT,
        "source": "Official MotoGP PulseLive results API",
        "timestampLabel": "Snapshot saved",
        "drivers": [
            {
                "position": item["position"],
                "driver": item["rider"]["full_name"],
                "nationality": item["rider"]["country"]["name"],
                "team": item.get("team_name") or item.get("constructor", {}).get("name") or "Unavailable",
                "points": item["points"],
                "wins": item.get("race_wins"),
                "podiums": item.get("podiums"),
            }
            for item in riders
        ],
        "teams": [
            {
                "position": item["position"],
                "team": item["constructor"]["name"],
                "points": item["points"],
            }
            for item in constructors
        ],
    }


def build_nascar_standings() -> dict:
    text = Path("/home/ubuntu/.cursor/projects/agent/agent-tools/c9c8d9b6-777e-4370-b473-048911850399.txt").read_text(errors="replace")

    def first_table(header: str) -> list[list[str]]:
        start = text.find(header)
        if start < 0:
            return []
        rows = []
        for line in text[start:].splitlines()[2:]:
            if not line.startswith("|"):
                break
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
        return rows

    owner_by_car = {}
    teams = []
    for row in first_table("| Rank | Owner | Car # | Points |"):
        if len(row) < 4 or not row[0].isdigit():
            continue
        car_no = row[2]
        if car_no:
            owner_by_car[car_no] = row[1]
        teams.append({"position": int(row[0]), "team": f"{row[1]} #{car_no}".strip(), "points": int(row[3])})
    car_by_driver = {}
    for row in first_table("| Rank | Driver | Car | Starts |"):
        if len(row) < 3:
            continue
        clean = re.sub(r"\s*\(C\)|\(i\)|#|\*", "", row[1]).strip()
        car_by_driver[clean] = row[2]
    drivers = []
    for row in first_table("| Rank | Driver | Points | Behind Leader |"):
        if len(row) < 5 or not row[0].isdigit():
            continue
        clean = row[1]
        drivers.append(
            {
                "position": int(row[0]),
                "driver": clean,
                "team": owner_by_car.get(car_by_driver.get(clean, ""), "Unavailable"),
                "points": int(row[2]),
                "wins": int(row[4]),
            }
        )
        if len(drivers) >= 36:
            break
    return {
        "seriesId": "nascar",
        "season": 2026,
        "updatedAt": "2026-11-08T23:49:00Z",
        "source": "Official NASCAR Cup points report after the Homestead finale",
        "timestampLabel": "Official report published",
        "drivers": drivers,
        "teams": teams,
    }


def build_indy_standings() -> dict:
    rows = [
        (1, "Alex Palou", 631, 6),
        (2, "Kyle Kirkwood", 545, 2),
        (3, "Christian Lundgaard", 535, 2),
        (4, "Pato O'Ward", 522, 3),
        (5, "David Malukas", 514, 0),
        (6, "Scott McLaughlin", 482, 1),
        (7, "Marcus Ericsson", 429, 1),
        (8, "Josef Newgarden", 423, 2),
        (9, "Felix Rosenqvist", 412, 1),
        (10, "Rinus VeeKay", 378, 0),
        (11, "Will Power", 368, 0),
        (12, "Scott Dixon", 331, 0),
        (13, "Kyffin Simpson", 327, 0),
        (14, "Marcus Armstrong", 320, 0),
        (15, "Alexander Rossi", 307, 0),
        (16, "Graham Rahal", 302, 0),
        (17, "Santino Ferrucci", 280, 0),
        (18, "Louis Foster", 267, 0),
        (19, "Romain Grosjean", 259, 0),
        (20, "Nolan Siegel", 259, 0),
        (21, "Christian Rasmussen", 245, 0),
        (22, "Dennis Hauger", 228, 0),
        (23, "Mick Schumacher", 213, 0),
        (24, "Caio Collet", 203, 0),
        (25, "Sting Ray Robb", 182, 0),
        (26, "Conor Daly", 24, 0),
        (27, "Takuma Sato", 20, 0),
        (28, "Jack Harvey", 8, 0),
        (29, "Jacob Abel", 6, 0),
        (30, "Helio Castroneves", 5, 0),
        (31, "Ed Carpenter", 5, 0),
        (32, "Ryan Hunter-Reay", 5, 0),
        (33, "Katherine Legge", 5, 0),
    ]
    return {
        "seriesId": "indycar",
        "season": 2026,
        "updatedAt": SNAPSHOT_AT,
        "source": "Official IndyCar 2026 standings page",
        "timestampLabel": "Snapshot saved",
        "unavailableReason": "The official standings table left the team column blank, so team names are marked unavailable.",
        "drivers": [
            {"position": pos, "driver": name, "team": "Unavailable", "points": points, "wins": wins}
            for pos, name, points, wins in rows
        ],
        "teams": [],
    }


def build_wrc_standings() -> dict:
    rows = [
        (1, "Elfyn Evans", 243),
        (2, "Oliver Solberg", 238),
        (3, "Sami Pajari", 237),
        (4, "Sébastien Ogier", 189),
        (5, "Adrien Fourmaux", 183),
        (6, "Takamoto Katsuta", 175),
        (7, "Thierry Neuville", 134),
        (8, "Hayden Paddon", 38),
        (9, "Joshua McErlean", 35),
        (10, "Esapekka Lappi", 33),
    ]
    return {
        "seriesId": "wrc",
        "season": 2026,
        "updatedAt": SNAPSHOT_AT,
        "source": "Official WRC championship standings page",
        "timestampLabel": "Snapshot saved",
        "unavailableReason": "The official drivers table did not list teams. Manufacturer standings were not copied because a complete official table was not captured.",
        "drivers": [{"position": pos, "driver": name, "team": "Unavailable", "points": points} for pos, name, points in rows],
        "teams": [],
    }


def build_wec_standings() -> dict:
    drivers = [
        (1, "Brendon Hartley, Ryō Hirakawa, Sébastien Buemi", "#8", 115),
        (2, "Kamui Kobayashi, Mike Conway, Nyck de Vries", "#7", 97),
        (3, "Kevin Magnussen, Raffaele Marciello", "#15", 85),
        (4, "Earl Bamber, Sébastien Bourdais", "#38", 81),
        (5, "René Rast, Robin Frijns", "#20", 81),
    ]
    teams = [
        (1, "Toyota", 215),
        (2, "BMW", 172),
        (3, "Ferrari", 150),
        (4, "Cadillac", 143),
        (5, "Alpine", 122),
        (6, "Aston Martin", 58),
        (7, "Peugeot", 42),
        (8, "Genesis", 14),
    ]
    return {
        "seriesId": "wec",
        "season": 2026,
        "updatedAt": SNAPSHOT_AT,
        "source": "Official FIA WEC 2026 season classification, Hypercar",
        "timestampLabel": "Snapshot saved",
        "unavailableReason": "Driver rows are Hypercar crews. LMGT3 standings are on the official site and are not mixed into this table.",
        "drivers": [
            {"position": pos, "driver": name, "team": car, "points": points}
            for pos, name, car, points in drivers
        ],
        "teams": [{"position": pos, "team": name, "points": points} for pos, name, points in teams],
    }


def build_imsa_standings() -> dict:
    teams = [
        (1, "GTP · #31 Cadillac Whelen", 3020),
        (2, "GTP · #93 Acura Meyer Shank Racing w/Curb Agajanian", 2723),
        (3, "GTP · #6 Porsche Penske Motorsport", 2709),
        (4, "GTP · #24 BMW M Team WRT", 2650),
        (5, "GTP · #7 Porsche Penske Motorsport", 2638),
        (1, "LMP2 · #04 CrowdStrike Racing by APR", 2322),
        (1, "GTD Pro · #1 Paul Miller Racing", 3017),
        (1, "GTD · #57 Winward Racing", 3078),
    ]
    return {
        "seriesId": "imsa",
        "season": 2026,
        "updatedAt": "2026-12-27T15:59:00Z",
        "source": "Official IMSA WeatherTech team standings, updated 27 December 2026",
        "timestampLabel": "Official page updated",
        "unavailableReason": "IMSA publishes team standings by class. This table shows the GTP team championship only. LMP2, GTD Pro, and GTD tables are on the official IMSA standings page. A combined driver table was not published there.",
        "drivers": [],
        "teams": [
            {"position": pos, "team": name, "points": points}
            for pos, name, points in teams
            if name.startswith("GTP")
        ],
    }


def empty_standings(series: str, reason: str) -> dict:
    return {
        "seriesId": series,
        "season": 2026,
        "updatedAt": "",
        "source": "",
        "timestampLabel": "Unavailable",
        "unavailableReason": reason,
        "drivers": [],
        "teams": [],
    }


def main() -> None:
    events = []
    events.extend(build_f1_2026())
    events.extend(build_f1_2027())
    events.extend(build_motogp_2026())
    events.extend(build_motogp_2027())
    events.extend(build_curated())
    events.extend(build_nascar_and_indy())
    events.extend(build_indy_2027())
    events.extend(build_nascar_2027())
    events.extend(build_other_series())
    events.sort(key=lambda item: (item["startDate"], item["seriesId"], item["id"]))
    write_json(OUT_DATA / "calendar.json", events)

    standings = {
        "f1": build_f1_standings(),
        "f2": parse_f2f3_standings("f2"),
        "f3": parse_f2f3_standings("f3"),
        "motogp": build_motogp_standings(),
        "nascar": build_nascar_standings(),
        "indycar": build_indy_standings(),
        "wec": build_wec_standings(),
        "formula-e": empty_standings(
            "formula-e",
            "The official Formula E standings page currently shows the 2027 season with no published points. The completed 2025-26 table was not available as a scrapeable official page, so standings are marked unavailable.",
        ),
        "wrc": build_wrc_standings(),
        "imsa": build_imsa_standings(),
    }
    for series, payload in standings.items():
        filename = f"{series}-standings.json"
        write_json(OUT_DATA / filename, payload)
        write_json(OUT_PUBLIC / filename, payload)

    counts = {}
    for event in events:
        counts[event["seriesId"]] = counts.get(event["seriesId"], 0) + 1
    print(f"Wrote {len(events)} events")
    print(counts)
    for series, payload in standings.items():
        print(series, "drivers", len(payload["drivers"]), "teams", len(payload.get("teams") or []), "top", (payload["drivers"][:1] or payload.get("teams") or [{}])[0])


if __name__ == "__main__":
    main()
