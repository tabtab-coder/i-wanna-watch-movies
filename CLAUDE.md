# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Aggregates showtimes from several Toronto-area cinemas into one place (films grid, theaters map, calendar, and matching against an imported watchlist CSV).

The app spans **two separate git repos** (separate on purpose):
- **This repo** contains the frontend: Vite + React 19 + MUI, in the `i-wanna-watch-movies/` subfolder (the repo root only holds this file and a README).
- **`~/projects/theater-scraper`** contains the backend:
  - `server/`: Express + Sequelize + Postgres, default port 3001.
  - `scraper/`: Python + Selenium scrapers that write JSON.

  For cross-repo work, start with `claude --add-dir ../theater-scraper` or use `/add-dir`.

Data flow: scraper JSON → `npm run seed` (server/, imports schedule) → `npm run tmdb` (fills posters/ratings/runtime from TMDB) → REST API → this frontend.

## Commands

Run from `i-wanna-watch-movies/`:

```bash
npm run dev       # Vite dev server on :5173 (the backend's CORS only allows this origin)
npm run lint      # oxlint
npm run build
```

There are no tests.

The backend must be running for the app to show data:

```bash
cd ~/projects/theater-scraper/server && npm run dev
```

## Architecture

- **Routing**:
  - `src/main.jsx` wraps the app in `BrowserRouter` and `ShowtimesProvider`.
  - `src/App.jsx` nests all routes under `components/Layout.jsx` (top AppBar with NavLinks, plus `<Outlet/>`).
  - Routes: `/` Calendar, `/films`, `/theaters`, `/import`.
- **Data**: `src/context/ShowtimesContext.jsx` fetches once on load and shares it through `useShowtimes()` (`{ showtimes, loading, error, reload }`).
  - Despite the name, it fetches **`/api/listings`**: one row per film × theater, carrying `film` and `theater` objects but **no show times**.
  - Films, Theaters and Import derive their views by deduping these rows (`new Map(... s.film.id ...)`).
- **CalendarPage** fetches `/api/showtimes` separately. Those rows have `showDate`/`showTime` plus a nested listing → film and theater. End times come from `film.runtime`, with a default when it's missing or under 40 minutes.
- **API base URL is hardcoded** as `http://localhost:3001` in `ShowtimesContext.jsx` and `CalendarPage.jsx`. The deployment plan is to move it to a `VITE_API_URL` env var.
- **Film fields** come from the backend `Film` model and are mixed-case: `posterUrl`, `score`, `runtime`, `tmdb_id`, `vote_average`, `vote_count`. Films with `posterUrl === null` are filtered out of the Films grid.

## Conventions and gotchas

- **Styling**: MUI `sx` is the default, using theme shorthands (`pb: 10`, `zIndex: 'appBar'`).
  - Nested parts are targeted by class name: `'& .MuiX-root'` for a child, `'&.Mui-selected'` for this element's state.
  - `App.css` holds the VHS look (`.vhs-screen`, `.vhs-text`, and the font in `public/fonts/`).
- **FilmCard** (`components/FilmCards.jsx`):
  - The Card is `position: relative` so the rating `Chip` can be absolutely positioned on the poster.
  - The title uses `-webkit-box` line clamping inside a fixed-height flex `Box` for vertical centering. Keep the Box height equal to line count × `lineHeight` in `em`.
- **Fixed bottom bar**: `components/FilmSearchBar.jsx` is `position: fixed` with `zIndex: 'appBar'`, so the positioned cards don't paint over it. The page grid needs bottom padding so its last row isn't hidden behind the bar.
