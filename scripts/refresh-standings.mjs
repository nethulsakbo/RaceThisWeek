import { mkdir, readFile, writeFile } from "node:fs/promises";

const TIMEOUT_MS = 20000;
const USER_AGENT = "RaceThisWeek/1.0";

function outputUrls(seriesId) {
  return [
    new URL(`../src/data/${seriesId}-standings.json`, import.meta.url),
    new URL(`../public/${seriesId}-standings.json`, import.meta.url),
  ];
}

async function fetchText(url, accept) {
  const response = await fetch(url, {
    headers: { Accept: accept, "User-Agent": USER_AGENT },
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${url}`);
  }
  return response.text();
}

async function fetchJson(url) {
  return JSON.parse(await fetchText(url, "application/json"));
}

function parseInteger(value, field) {
  const parsed = Number(String(value).replace(/,/g, ""));
  if (!Number.isInteger(parsed) || parsed < 0) {
    throw new Error(`Invalid ${field}: ${value}`);
  }
  return parsed;
}

function stripTags(value) {
  return value
    .replace(/<[^>]*>/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&nbsp;/g, " ")
    .replace(/&#39;|&#x27;/g, "'")
    .trim();
}

function fold(value) {
  return value
    .normalize("NFKD")
    .replace(/[^\w]+/g, "")
    .toLowerCase();
}

async function writeStandings(seriesId, standings) {
  const serialized = `${JSON.stringify(standings, null, 2)}\n`;
  await mkdir(new URL("../public/", import.meta.url), { recursive: true });
  await Promise.all(outputUrls(seriesId).map((url) => writeFile(url, serialized)));
}

async function keepPrevious(seriesId, reason) {
  try {
    const previous = await readFile(outputUrls(seriesId)[0], "utf8");
    JSON.parse(previous);
    console.warn(`Kept previous ${seriesId} standings: ${reason}`);
  } catch {
    console.warn(`No usable previous ${seriesId} standings: ${reason}`);
  }
}

function jolpicaStandings(driverResponse, constructorResponse) {
  const driverList = driverResponse?.MRData?.StandingsTable?.StandingsLists?.[0]?.DriverStandings;
  const teamList = constructorResponse?.MRData?.StandingsTable?.StandingsLists?.[0]?.ConstructorStandings;
  if (!Array.isArray(driverList) || driverList.length === 0 || !Array.isArray(teamList) || teamList.length === 0) {
    throw new Error("Jolpica returned no standings");
  }
  const season = parseInteger(driverResponse.MRData.StandingsTable.season, "season");
  return {
    seriesId: "f1",
    season,
    updatedAt: new Date().toISOString(),
    source: "Jolpica F1 API",
    timestampLabel: "Last refreshed",
    drivers: driverList.map((standing) => ({
      position: parseInteger(standing.position, "driver position"),
      driver: `${standing.Driver.givenName} ${standing.Driver.familyName}`,
      nationality: standing.Driver.nationality,
      team: standing.Constructors?.[0]?.name || "Unavailable",
      points: parseInteger(standing.points, "driver points"),
      wins: parseInteger(standing.wins, "driver wins"),
    })),
    teams: teamList.map((standing) => ({
      position: parseInteger(standing.position, "constructor position"),
      team: standing.Constructor.name,
      points: parseInteger(standing.points, "constructor points"),
      wins: parseInteger(standing.wins, "constructor wins"),
    })),
  };
}

async function refreshF1() {
  const year = new Date().getUTCFullYear();
  const seasons = ["current", String(year), String(year - 1)];
  let lastError = "no season returned standings";
  for (const season of seasons) {
    try {
      const [drivers, constructors] = await Promise.all([
        fetchJson(`https://api.jolpi.ca/ergast/f1/${season}/driverStandings/?format=json`),
        fetchJson(`https://api.jolpi.ca/ergast/f1/${season}/constructorStandings/?format=json`),
      ]);
      const standings = jolpicaStandings(drivers, constructors);
      await writeStandings("f1", standings);
      console.log(`Refreshed F1 standings for ${standings.season}.`);
      return;
    } catch (error) {
      lastError = error instanceof Error ? error.message : String(error);
    }
  }
  await keepPrevious("f1", lastError);
}

function extractTableRows(html) {
  const caption = html.indexOf("Standings Table");
  const tableStart = html.lastIndexOf("<table", caption >= 0 ? caption : html.length);
  const tableEnd = html.indexOf("</table>", caption >= 0 ? caption : 0);
  if (tableStart < 0 || tableEnd < 0) return [];
  const table = html.slice(tableStart, tableEnd);
  const body = table.match(/<tbody\b[^>]*>([\s\S]*?)<\/tbody>/i)?.[1];
  if (!body) return [];
  const rows = [];
  for (const row of body.match(/<tr\b[^>]*>[\s\S]*?<\/tr>/gi) ?? []) {
    const position = row.match(/e-Wj0W_position[^"]*"[^>]*>(\d+)<\/span>/)?.[1];
    const labels = [...row.matchAll(/<span class="e-Wj0W_text_trim">([^<]+)<\/span>/g)].map((match) => stripTags(match[1]));
    const label = labels.find((item) => item && !/^\d+$/.test(item));
    const points = [...row.matchAll(/<th\b[^>]*>(\d+)<\/th>/g)].at(-1)?.[1];
    if (!position || !label || !points) continue;
    rows.push({ position: Number(position), label, points: Number(points) });
  }
  return rows;
}

function parseRoster(html, season) {
  if (!html.includes(String(season))) return new Map();
  const pairs = [...html.matchAll(/<p class="[^"]*">([^<]+)<\/p><p class="[^"]*">([^<]+)<\/p><\/a><\/span><span class="[^"]*"><p class="[^"]*">([^<]+)<\/p>/g)];
  const map = new Map();
  for (const [, first, last, team] of pairs) {
    map.set(fold(last), team.trim());
    map.set(fold(`${first[0]} ${last}`), team.trim());
  }
  return map;
}

async function refreshJunior(seriesId, site) {
  const year = new Date().getUTCFullYear();
  let lastError = "no season returned standings";
  for (const season of [year, year - 1]) {
    try {
      const [driverHtml, teamHtml, rosterHtml] = await Promise.all([
        fetchText(`${site}/en/standings/${season}/drivers`, "text/html"),
        fetchText(`${site}/en/standings/${season}/teams`, "text/html"),
        fetchText(`${site}/en/drivers`, "text/html").catch(() => ""),
      ]);
      const driverRows = extractTableRows(driverHtml);
      const teamRows = extractTableRows(teamHtml);
      if (driverRows.length === 0 || teamRows.length === 0) {
        throw new Error(`No ${season} standings rows`);
      }
      const roster = parseRoster(rosterHtml, season);
      const standings = {
        seriesId,
        season,
        updatedAt: new Date().toISOString(),
        source: `Official ${seriesId.toUpperCase()} standings pages`,
        timestampLabel: "Last refreshed",
        drivers: driverRows.map((row) => {
          const last = row.label.split(/\s+/).at(-1) ?? row.label;
          return {
            position: row.position,
            driver: row.label,
            team: roster.get(fold(row.label)) || roster.get(fold(last)) || "Unavailable",
            points: row.points,
          };
        }),
        teams: teamRows.map((row) => ({
          position: row.position,
          team: row.label,
          points: row.points,
        })),
      };
      await writeStandings(seriesId, standings);
      console.log(`Refreshed ${seriesId.toUpperCase()} standings for ${season}.`);
      return;
    } catch (error) {
      lastError = error instanceof Error ? error.message : String(error);
    }
  }
  await keepPrevious(seriesId, lastError);
}

async function refreshMotoGp() {
  const year = new Date().getUTCFullYear();
  try {
    const seasons = await fetchJson("https://api.pulselive.motogp.com/motogp/v1/results/seasons");
    let lastError = "no MotoGP season returned standings";
    for (const seasonYear of [year, year - 1]) {
      const season = seasons.find((item) => item.year === seasonYear);
      if (!season) continue;
      try {
        const categories = await fetchJson(
          `https://api.pulselive.motogp.com/motogp/v1/results/categories?seasonUuid=${season.id}`
        );
        const category = categories.find((item) => String(item.name).includes("MotoGP"));
        if (!category) throw new Error("MotoGP category missing");
        const [riders, constructors] = await Promise.all([
          fetchJson(
            `https://api.pulselive.motogp.com/motogp/v2/results/world-standings?seasonUuid=${season.id}&category=${category.id}&type=rider`
          ),
          fetchJson(
            `https://api.pulselive.motogp.com/motogp/v2/results/world-standings?seasonUuid=${season.id}&category=${category.id}&type=CONSTRUCTOR`
          ),
        ]);
        const riderRows = riders?.classification?.rider;
        const constructorRows = constructors?.classification?.constructor;
        if (!Array.isArray(riderRows) || riderRows.length === 0) {
          throw new Error(`No ${seasonYear} rider standings`);
        }
        const standings = {
          seriesId: "motogp",
          season: seasonYear,
          updatedAt: new Date().toISOString(),
          source: "Official MotoGP PulseLive results API",
          timestampLabel: "Last refreshed",
          drivers: riderRows.map((item) => ({
            position: item.position,
            driver: item.rider.full_name,
            nationality: item.rider.country?.name,
            team: item.team_name || item.constructor?.name || "Unavailable",
            points: item.points,
            wins: item.race_wins,
            podiums: item.podiums,
          })),
          teams: (constructorRows ?? []).map((item) => ({
            position: item.position,
            team: item.constructor.name,
            points: item.points,
          })),
        };
        await writeStandings("motogp", standings);
        console.log(`Refreshed MotoGP standings for ${seasonYear}.`);
        return;
      } catch (error) {
        lastError = error instanceof Error ? error.message : String(error);
      }
    }
    await keepPrevious("motogp", lastError);
  } catch (error) {
    await keepPrevious("motogp", error instanceof Error ? error.message : String(error));
  }
}

const jobs = [
  refreshF1(),
  refreshJunior("f2", "https://www.fiaformula2.com"),
  refreshJunior("f3", "https://www.fiaformula3.com"),
  refreshMotoGp(),
];

const results = await Promise.allSettled(jobs);
for (const result of results) {
  if (result.status === "rejected") {
    console.warn(`Standings refresh error: ${result.reason}`);
  }
}

// External data outages must not fail the GitHub Pages deployment.
process.exit(0);
