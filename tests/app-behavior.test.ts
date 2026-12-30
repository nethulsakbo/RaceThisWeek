import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { formatEventDateRange, getEventCurrentStatus, getWeekRange, isEventThisWeek } from "../src/lib/dateUtils";
import { parseQuery, parseSeries, parseUrlState, parseView, parseWeek } from "../src/lib/urlState";
import type { RaceEvent } from "../src/types/motorsport";

const calendar = JSON.parse(readFileSync(new URL("../src/data/calendar.json", import.meta.url), "utf8")) as RaceEvent[];

function event(partial: Partial<RaceEvent>): RaceEvent {
  return {
    id: "test",
    seriesId: "f1",
    season: 2026,
    round: 1,
    totalRounds: 1,
    name: "Test",
    officialName: "Test",
    circuit: "Test",
    location: "Test",
    country: "Test",
    countryCode: "US",
    startDate: "2026-12-20T00:00:00Z",
    endDate: "2026-12-21T00:00:00Z",
    sessions: [],
    status: "upcoming",
    ...partial,
  };
}

test("past date-only events are completed even when stored status is upcoming", () => {
  const status = getEventCurrentStatus(
    event({ endDate: "2026-05-31T23:59:59Z", sessions: [], status: "upcoming" }),
    new Date("2026-12-27T12:00:00Z")
  );
  assert.equal(status, "completed");
});

test("empty sessions do not mark a future event completed", () => {
  const status = getEventCurrentStatus(
    event({
      startDate: "2027-03-12T00:00:00Z",
      endDate: "2027-03-14T23:59:59Z",
      sessions: [],
    }),
    new Date("2026-12-27T12:00:00Z")
  );
  assert.equal(status, "upcoming");
});

test("a single-day event shows one date", () => {
  assert.equal(formatEventDateRange("2027-01-16T15:05:00Z", "2027-01-16T23:59:59Z"), "Jan 16, 2027");
});

test("this week uses Monday through Sunday", () => {
  const { start, end } = getWeekRange(new Date("2026-12-27T15:00:00Z"));
  assert.equal(start.getDay(), 1);
  assert.equal(end.getDay(), 0);
});

test("this week count ignores the open view", () => {
  const now = new Date("2026-12-27T12:00:00Z");
  const thisWeek = calendar.filter((item) => isEventThisWeek(item, now));
  const upcoming = calendar.filter((item) => new Date(item.endDate) >= now);
  assert.notEqual(thisWeek.length, upcoming.length);
});

test("URL parameters are validated", () => {
  assert.equal(parseView("nope"), "this-week");
  assert.equal(parseView("standings"), "standings");
  assert.equal(parseSeries("f9"), "all");
  assert.equal(parseSeries("motogp"), "motogp");
  assert.equal(parseWeek("abc"), 0);
  assert.equal(parseWeek("2"), 2);
  assert.equal(parseWeek("999"), 104);
  assert.equal(parseQuery("x".repeat(100)).length, 80);
  const parsed = parseUrlState({
    get(name: string) {
      return { view: "admin", series: "unknown", week: "abc", q: "spa" }[name] ?? null;
    },
  });
  assert.deepEqual(parsed, { view: "this-week", series: "all", week: 0, query: "spa" });
});

test("calendar covers every listed series and includes 2027 events", () => {
  const series = new Set(calendar.map((item) => item.seriesId));
  for (const id of ["f1", "f2", "f3", "motogp", "nascar", "indycar", "wec", "formula-e", "wrc", "imsa"]) {
    assert.equal(series.has(id as RaceEvent["seriesId"]), true, id);
  }
  assert.equal(calendar.some((item) => item.season === 2027), true);
  assert.equal(new Set(calendar.map((item) => item.id)).size, calendar.length);
});

test("MotoGP 2026 races include published classifications", () => {
  const thailand = calendar.find((item) => item.id === "motogp-2026-grand-prix-of-thailand");
  assert.ok(thailand);
  const race = thailand?.sessions.find((session) => session.name === "Race");
  assert.ok((race?.results?.length ?? 0) > 5);
  assert.equal(race?.results?.[0]?.position, 1);
});

test("F1 race results are full classifications, not a single manual top five", () => {
  const brazil = calendar.find((item) => item.seriesId === "f1" && item.season === 2026 && item.round === 21);
  assert.ok(brazil);
  const race = brazil?.sessions.find((session) => session.name === "Race");
  assert.ok((race?.results?.length ?? 0) > 5);
});

test("standings snapshots include teams for F2 and mark missing Formula E data", () => {
  const f2 = JSON.parse(readFileSync(new URL("../src/data/f2-standings.json", import.meta.url), "utf8"));
  const formulaE = JSON.parse(readFileSync(new URL("../src/data/formula-e-standings.json", import.meta.url), "utf8"));
  assert.equal(f2.drivers[0].team === "—", false);
  assert.equal(formulaE.drivers.length, 0);
  assert.match(formulaE.unavailableReason, /unavailable/i);
});
