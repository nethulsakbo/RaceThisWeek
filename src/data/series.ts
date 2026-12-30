import { MotorsportSeriesId, SeriesMeta, SeriesStandings } from "@/types/motorsport";
import f1StandingsData from "./f1-standings.json";
import f2StandingsData from "./f2-standings.json";
import f3StandingsData from "./f3-standings.json";
import motogpStandingsData from "./motogp-standings.json";
import nascarStandingsData from "./nascar-standings.json";
import indycarStandingsData from "./indycar-standings.json";
import wecStandingsData from "./wec-standings.json";
import formulaEStandingsData from "./formula-e-standings.json";
import wrcStandingsData from "./wrc-standings.json";
import imsaStandingsData from "./imsa-standings.json";

function asStandings(seriesId: MotorsportSeriesId, data: Omit<SeriesStandings, "seriesId"> | SeriesStandings): SeriesStandings {
  return { ...data, seriesId };
}

export const MOTORSPORT_SERIES: Record<MotorsportSeriesId, SeriesMeta> = {
  f1: {
    id: "f1",
    name: "Formula 1",
    shortName: "F1",
    abbreviation: "F1",
    category: "Open Wheel",
    color: "#E10600",
    badgeBg: "bg-red-500/10 text-red-500 border-red-500/20",
    badgeText: "text-red-500",
    officialSite: "https://www.formula1.com",
    broadcast: "ESPN, Sky Sports F1, F1 TV Pro",
  },
  f2: {
    id: "f2",
    name: "FIA Formula 2",
    shortName: "F2",
    abbreviation: "F2",
    category: "Open Wheel",
    color: "#00AEEF",
    badgeBg: "bg-sky-500/10 text-sky-500 border-sky-500/20",
    badgeText: "text-sky-500",
    officialSite: "https://www.fiaformula2.com",
    broadcast: "F1 TV, ESPN",
  },
  f3: {
    id: "f3",
    name: "FIA Formula 3",
    shortName: "F3",
    abbreviation: "F3",
    category: "Open Wheel",
    color: "#00529B",
    badgeBg: "bg-blue-500/10 text-blue-500 border-blue-500/20",
    badgeText: "text-blue-500",
    officialSite: "https://www.fiaformula3.com",
    broadcast: "F1 TV, ESPN",
  },
  motogp: {
    id: "motogp",
    name: "MotoGP World Championship",
    shortName: "MotoGP",
    abbreviation: "GP",
    category: "Motorcycle",
    color: "#E00400",
    badgeBg: "bg-orange-500/10 text-orange-500 border-orange-500/20",
    badgeText: "text-orange-500",
    officialSite: "https://www.motogp.com",
    broadcast: "TNT Sports, VideoPass, DAZN",
  },
  nascar: {
    id: "nascar",
    name: "NASCAR Cup Series",
    shortName: "NASCAR",
    abbreviation: "NASCAR",
    category: "Stock Car",
    color: "#007AC2",
    badgeBg: "bg-blue-500/10 text-blue-500 border-blue-500/20",
    badgeText: "text-blue-500",
    officialSite: "https://www.nascar.com",
    broadcast: "NBC Sports, FOX, USA Network",
  },
  indycar: {
    id: "indycar",
    name: "NTT IndyCar Series",
    shortName: "IndyCar",
    abbreviation: "INDY",
    category: "Open Wheel",
    color: "#002F6C",
    badgeBg: "bg-sky-500/10 text-sky-500 border-sky-500/20",
    badgeText: "text-sky-500",
    officialSite: "https://www.indycar.com",
    broadcast: "NBC, Peacock, Sky Sports F1",
  },
  wec: {
    id: "wec",
    name: "FIA World Endurance Championship",
    shortName: "WEC",
    abbreviation: "WEC",
    category: "Endurance",
    color: "#009688",
    badgeBg: "bg-emerald-500/10 text-emerald-500 border-emerald-500/20",
    badgeText: "text-emerald-500",
    officialSite: "https://www.fiawec.com",
    broadcast: "MotorTrend, Eurosport, Max",
  },
  "formula-e": {
    id: "formula-e",
    name: "ABB FIA Formula E World Championship",
    shortName: "Formula E",
    abbreviation: "FE",
    category: "Open Wheel",
    color: "#00D2BE",
    badgeBg: "bg-cyan-500/10 text-cyan-500 border-cyan-500/20",
    badgeText: "text-cyan-500",
    officialSite: "https://www.fiaformulae.com",
    broadcast: "Roku Channel, CBS Sports, Discovery+",
  },
  wrc: {
    id: "wrc",
    name: "FIA World Rally Championship",
    shortName: "WRC",
    abbreviation: "WRC",
    category: "Rally",
    color: "#FF5900",
    badgeBg: "bg-amber-500/10 text-amber-500 border-amber-500/20",
    badgeText: "text-amber-500",
    officialSite: "https://www.wrc.com",
    broadcast: "Rally.TV, Red Bull TV",
  },
  imsa: {
    id: "imsa",
    name: "IMSA WeatherTech SportsCar Championship",
    shortName: "IMSA",
    abbreviation: "IMSA",
    category: "Endurance",
    color: "#CC0000",
    badgeBg: "bg-rose-500/10 text-rose-500 border-rose-500/20",
    badgeText: "text-rose-500",
    officialSite: "https://www.imsa.com",
    broadcast: "Peacock, NBC, IMSA.tv",
  },
};

export const STANDINGS_DATA: Record<MotorsportSeriesId, SeriesStandings> = {
  f1: asStandings("f1", f1StandingsData as SeriesStandings),
  f2: asStandings("f2", f2StandingsData as SeriesStandings),
  f3: asStandings("f3", f3StandingsData as SeriesStandings),
  motogp: asStandings("motogp", motogpStandingsData as SeriesStandings),
  nascar: asStandings("nascar", nascarStandingsData as SeriesStandings),
  indycar: asStandings("indycar", indycarStandingsData as SeriesStandings),
  wec: asStandings("wec", wecStandingsData as SeriesStandings),
  "formula-e": asStandings("formula-e", formulaEStandingsData as SeriesStandings),
  wrc: asStandings("wrc", wrcStandingsData as SeriesStandings),
  imsa: asStandings("imsa", imsaStandingsData as SeriesStandings),
};

