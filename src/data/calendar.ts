import { RaceEvent } from "@/types/motorsport";
import calendar from "./calendar.json";

// Schedules are stored as UTC timestamps and rendered in venue time.
// Session times, results, and dates are included only when a published source provided them.
export const ALL_RACE_EVENTS: RaceEvent[] = calendar as RaceEvent[];
