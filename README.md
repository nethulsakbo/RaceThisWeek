# Race This Week

A static motorsport schedule site for Formula 1, Formula 2, Formula 3, MotoGP, NASCAR Cup, IndyCar, WEC, Formula E, WRC, and IMSA. The same Next.js export is wrapped with Capacitor for Android.

The calendar snapshot in this copy was assembled on 27 December 2026. Dates, session times, results, and standings are included only when a free public source published them. Missing items are marked unavailable.

## What the site shows

- **This Week** lists events that overlap the current Monday–Sunday week. The badge on that tab always counts this week, including when another view is open.
- **Upcoming Calendar** and **Recent Results** use the event end date. Past events show as finished even if an older snapshot still said `upcoming`.
- Session times are shown when a source published them. If only weekend dates are published, the card says the session timetable is unavailable and links to the official schedule.
- Results appear only when a classification or winner was published. Formula 1 race classifications come from the Jolpica F1 API. Other series show a winner only when that winner was published by the source used for the snapshot.
- Championship standings are snapshots. Formula 1, Formula 2, Formula 3, and MotoGP can refresh from public sources during deployment. A failed refresh keeps the last saved standings and does not fail the deploy.
- Formula E standings are marked unavailable in this snapshot because the official standings page was showing the 2027 season with no points, and a complete official 2025-26 table was not available to copy.
- IMSA standings show the GTP team championship only. LMP2, GTD Pro, and GTD tables stay on the official IMSA standings page. A combined IMSA driver table was not on that page.
- IndyCar and WRC driver tables leave the team as unavailable when the official table did not publish team names.

## Data sources

- Formula 1 2026 calendar, session times, race classifications, and standings: [Jolpica F1 API](https://api.jolpi.ca/ergast/f1/)
- Formula 1 2027 dates and session times: official [Formula 1 2027 race pages](https://www.formula1.com/en/racing/2027)
- Formula 2 and Formula 3 2026 calendars and standings: [fiaformula2.com](https://www.fiaformula2.com/en/racing/2026) and [fiaformula3.com](https://www.fiaformula3.com/en/racing/2026)
- Formula 2 and Formula 3 2027 dates: [FIA announcement](https://www.fia.com/news/fia-formula-2-and-formula-3-championships-announce-2027-calendars)
- MotoGP 2026 weekends, session times, sprint and race classifications, and standings: official MotoGP PulseLive results API used by motogp.com
- MotoGP 2027 weekend dates: [motogp.com calendar](https://www.motogp.com/en/calendar)
- NASCAR Cup 2026 race dates, start times, and winners: published 2026 Cup results listing. Standings: official NASCAR points report after Homestead
- NASCAR Cup 2027 dates: [NASCAR schedule announcement](https://www.nascar.com/news-media/2026/08/26/2027-nascar-schedule-confirmed-dates-tracks-for-all-three-national-series/). Start times were not published.
- IndyCar 2026 race dates, start times, and winners: published 2026 results listing. 2027 race times and 2026 standings: [indycar.com](https://www.indycar.com/Schedule)
- WEC dates: official FIA WEC programme and race pages. 2026 Hypercar classification: [fiawec.com](https://www.fiawec.com/en/season/2026)
- Formula E dates and published winners: [fiaformulae.com calendar](https://www.fiaformulae.com/en/calendar)
- WRC dates, winners, and driver points: [wrc.com](https://www.wrc.com/en/calendar)
- IMSA dates: official IMSA event information and 2027 schedule. Team standings: [imsa.com](https://www.imsa.com/weathertech/standings/)

Jolpica F1 data is available for non-commercial use under CC BY-NC-SA 4.0. See the [Jolpica terms](https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md).

## Run locally

```bat
npm install
npm run dev
```

Open http://localhost:3000.

```bat
npm test
npm run typecheck
npm run lint
npm run build
```

The static export is written to `out`.

## Refresh standings

```bat
npm run refresh:standings
```

The refresh script tries the current season and, if that season has no data yet, the previous season. If a source times out or returns bad data, the script keeps the previous JSON files and exits successfully so a deploy can continue.

Standings timestamps are labelled as the time the snapshot was saved or last refreshed. They are not the championship's official publication time unless the source itself published that time.

## GitHub Pages

The included workflow builds the static export and publishes `out`.

1. Push to the `main` branch of your GitHub repository.
2. In the repository, open **Settings → Pages** and set **Source** to **GitHub Actions**.
3. The workflow refreshes standings, then runs `npm run build`.

The default public URL used in page metadata is `https://nethulsakbo.github.io/RaceThisWeek`. Override it with `NEXT_PUBLIC_BASE_URL` if the site moves.

## Android

Install Android Studio with the Android SDK and JDK 17. Set `JAVA_HOME` and `ANDROID_HOME`, then:

```bat
npm install
npm run android:apk
```

The debug APK is written to `android/app/build/outputs/apk/debug/app-debug.apk`. The APK script uses `gradlew.bat` on Windows and `./gradlew` on macOS or Linux.

To open the native project in Android Studio:

```bat
npm run android:open
```

## Removed standalone page

The old root `index.html` was a second copy of the app with conflicting dates and unsafe HTML insertion. This project now uses only the Next.js app. No dates from that standalone page were copied unless they were independently confirmed from a published source.
