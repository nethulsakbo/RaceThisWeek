import { MotorsportSeriesId } from "../types/motorsport";

export type ViewTab = "this-week" | "upcoming" | "past" | "standings";

const VIEWS: ViewTab[] = ["this-week", "upcoming", "past", "standings"];
const SERIES: Array<MotorsportSeriesId | "all"> = [
  "all",
  "f1",
  "f2",
  "f3",
  "motogp",
  "nascar",
  "indycar",
  "wec",
  "formula-e",
  "wrc",
  "imsa",
];

export interface UrlState {
  view: ViewTab;
  series: MotorsportSeriesId | "all";
  week: number;
  query: string;
}

export function parseView(value: string | null): ViewTab {
  return VIEWS.includes(value as ViewTab) ? (value as ViewTab) : "this-week";
}

export function parseSeries(value: string | null): MotorsportSeriesId | "all" {
  return SERIES.includes(value as MotorsportSeriesId | "all")
    ? (value as MotorsportSeriesId | "all")
    : "all";
}

export function parseWeek(value: string | null): number {
  if (value == null || value.trim() === "") return 0;
  if (!/^-?\d+$/.test(value.trim())) return 0;
  const parsed = Number(value);
  if (!Number.isInteger(parsed)) return 0;
  return Math.max(-104, Math.min(104, parsed));
}

export function parseQuery(value: string | null): string {
  return (value ?? "").slice(0, 80);
}

export function parseUrlState(params: { get(name: string): string | null }): UrlState {
  return {
    view: parseView(params.get("view")),
    series: parseSeries(params.get("series")),
    week: parseWeek(params.get("week")),
    query: parseQuery(params.get("q")),
  };
}
