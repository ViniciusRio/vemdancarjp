# Vem Dançar JP

Weekly forró pé de serra schedule for João Pessoa, PB, Brazil.

🌐 [vemdancarjp.com.br](https://vemdancarjp.com.br)

## About

A website for browsing and managing the weekly forró pé de serra schedule in João Pessoa. The agenda is maintained by administrators through a built-in dashboard, with no need to edit code.

The project is mid-migration from Supabase to a self-hosted Java + Spring Boot backend (see `PLAN.md`). The public agenda reads `GET /api/agenda`, while login and the admin dashboard still use Supabase; the backend is not in production yet (see `STATUS.md`).

## Stack

**Frontend (current)**

- [Vue 3](https://vuejs.org/) with Composition API + `<script setup lang="ts">`
- [TypeScript](https://www.typescriptlang.org/)
- [Vite](https://vitejs.dev/)
- [Tailwind CSS v4](https://tailwindcss.com/)
- [Pinia](https://pinia.vuejs.org/) for state management
- [Supabase](https://supabase.com/) for database and Google OAuth authentication (being replaced by the Java backend)
- Deployed via [GitHub Pages](https://pages.github.com/) with GitHub Actions

**Backend (in progress — `PLAN.md`)**

- Java 21 + Spring Boot 3 + Gradle
- PostgreSQL 17 (container, host port `5433`)
- Spring Security + OAuth2 Resource Server (JWT) + Google ID token verification
- Flyway migrations
- Docker Compose, run locally on [Kiri](https://github.com/libracoder/kiri), a lightweight Docker-compatible engine (any Docker engine works)

## Project structure

```
/
├── src/                         # Vue 3 frontend
│   ├── features/agenda/
│   │   ├── components/           # EventCard, AgendaList, DayFilter, etc.
│   │   ├── composables/         # useAgendaAdmin, useAdminVenues
│   │   └── types/               # domain TypeScript interfaces
│   ├── stores/                  # agendaStore, authStore
│   ├── services/                # agendaService, supabase
│   ├── views/                   # AgendaHomeView, admin views
│   └── router/                  # Vue Router
├── backend/                     # Java + Spring Boot (WIP)
│   ├── build.gradle
│   └── src/main/java/com/vemdancarjp/
│       ├── config/              # SecurityConfig, JwtConfig, CorsConfig
│       ├── controller/          # AgendaController, AuthController, AdminController
│       ├── dto/                 # request/response DTOs
│       ├── entity/              # JPA entities (events, venues, admins)
│       ├── repository/          # Spring Data JPA repositories
│       └── service/             # AgendaService, AuthService, EventService, ...
├── docker-compose.yml           # Postgres + backend (prod)
├── docs/                        # AI workflow and ADRs (older guides in docs/archive/)
├── openspec/                    # specs and changes
├── PLAN.md                      # backend migration plan
├── STATUS.md                    # current state
├── LEARNING.md                  # frozen learning log from earlier migration steps
├── AGENTS.md                    # rules for AI agents working in this repo
└── CLAUDE.md                    # imports AGENTS.md
```

## Local setup — frontend

```sh
# install dependencies
npm install

# create environment variables file
cp .env.example .env
# fill in VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY

# run in development
npm run dev

# build for production
npm run build

# run unit tests
npm run test:unit

# lint (oxlint + eslint, with auto-fix)
npm run lint

# format
npm run format
```

## Local setup — backend (WIP)

The backend is scaffolded under `backend/` and runs against PostgreSQL 17 in a container. See `PLAN.md` for the full step-by-step plan.

### Container engine: Kiri

Locally, the Postgres container runs on [Kiri](https://github.com/libracoder/kiri) instead of Docker Desktop. Kiri speaks the Docker Engine API, so `docker-compose.yml` is unchanged. It is just faster to start and lighter when idle. Any other Docker engine still works.

On Linux/WSL, the engine-only package `kiri-lite` is enough if you already have the `docker` CLI and the Compose plugin (Docker Desktop or `docker-ce-cli` + `docker-compose-plugin`). Without them, install the full `kiri` package instead, which ships its own CLI. Download the `.deb` from the [releases](https://github.com/libracoder/kiri/releases), then:

```sh
KIRI_VERSION=0.3.0                    # the release you downloaded
sudo apt install "./kiri-lite_${KIRI_VERSION}_amd64.deb"
sudo kiri host-access "$USER"         # enables the kiri service and adds you to the kiri group
```

Group membership only applies to new sessions: log out and back in (on WSL, `wsl --shutdown` from Windows and reopen the terminal), or run `newgrp kiri` in the current shell. Then create the context and check that you can reach the socket:

```sh
docker context create kiri --docker host=unix:///run/kiri/docker.sock
docker --context kiri version          # must show a Server section, not "permission denied"
```

Then target Kiri explicitly. A plain `docker compose` goes to whatever engine owns `/var/run/docker.sock`, which may be Docker Desktop. Compose needs the three `POSTGRES_*` variables: export them first, using the defaults from `backend/src/main/resources/application.yml` for a fresh local database.

```sh
export POSTGRES_DB=vemdancarjp POSTGRES_USER=postgres POSTGRES_PASSWORD=postgres

# start Postgres on host port 5433
kiri compose -p vemdancarjp up -d        # or: docker --context kiri compose -p vemdancarjp up -d
kiri ps                                   # containers running on Kiri

# run the backend outside the container (after the DB is up)
./backend/gradlew bootRun
```

Notes:

- `-p vemdancarjp` keeps the volume name (`vemdancarjp_postgres_data`) stable, but only within one engine. Kiri does not see Docker Desktop's volumes: on first use, Kiri starts an empty database. To bring existing data over, dump it from the old engine before starting Kiri on port 5433, then restore it:

  First stop everything that writes to the database (the backend's `bootRun`, any test run), and keep it stopped until the switch is done. Otherwise writes made after the dump stay only in the old volume.

  ```sh
  # 1. dump outside the repository (it holds personal data and must never be committed),
  #    and stop here unless it succeeded and the file is a valid archive
  DUMP="$HOME/vemdancarjp-$(date +%F).dump"
  docker --context default exec postgres_db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DUMP" \
    && docker --context default exec -i postgres_db pg_restore --list < "$DUMP" > /dev/null \
    && echo "dump OK"
  ```

  Only after "dump OK", stop the old container (its volume stays as a backup) and restore on Kiri:

  ```sh
  docker --context default stop postgres_db
  docker --context default update --restart=no postgres_db     # so it doesn't come back and take port 5433
  kiri compose -p vemdancarjp up -d
  until kiri exec postgres_db pg_isready -q; do sleep 1; done
  # restore only into an empty target; anything else (query error, existing tables) stops here
  TABLES=$(kiri exec postgres_db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "select count(*) from pg_tables where schemaname = current_schema()"')
  if [ "$TABLES" = "0" ]; then
    kiri exec -i postgres_db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --single-transaction --exit-on-error' < "$DUMP" \
      && echo "restore OK"
  else
    echo "target is not empty (or unreachable): '$TABLES' tables. Not restoring; check Kiri's volume first."
  fi
  ```

  `--single-transaction` makes the restore all or nothing: if it fails, the Kiri database stays as it was before (empty, after the check above). Go back to the old engine and try again later. Stopping keeps Kiri's volume; delete it yourself only once you've confirmed it holds nothing you need.

  ```sh
  kiri update --restart=no postgres_db       # so it doesn't come back at boot and take port 5433
  kiri compose -p vemdancarjp stop
  docker --context default update --restart=always postgres_db
  docker --context default start postgres_db
  ```

  When you retry later, turn it back on first with `kiri update --restart=always postgres_db`: `compose up -d` does not recreate a container just because its restart policy was changed by hand.

  After "restore OK", compare row counts per table on both engines before restarting the backend, and keep the old volume until you trust the new one.

- The container has `restart: always` and the `kiri` service is enabled at boot, so the DB comes back by itself after a restart.
- Don't run the same stack on Kiri and Docker Desktop at the same time: both would try to publish host port `5433`.
- Backend tests use Testcontainers, which talks to `/var/run/docker.sock` (Docker Desktop, if installed). Setting `DOCKER_HOST=unix:///run/kiri/docker.sock` should point them at Kiri instead (not verified yet).

Environment lives in `.env.docker` (Postgres credentials, `GOOGLE_CLIENT_ID`, `JWT_SECRET`).

## Commands

| Task | Command |
|---|---|
| Dev server | `npm run dev` |
| Type check | `npm run type-check` |
| Lint + fix | `npm run lint` |
| Format | `npm run format` |
| Build | `npm run build` |
| Unit tests | `npm run test:unit` |
| Backend build | `./backend/gradlew build` |
| Backend tests | `./backend/gradlew test` |
| Full verification | `npm run lint && npm run type-check && npm run test:unit` |

## Environment variables

Frontend (`.env`):

```
VITE_SUPABASE_URL=your_supabase_url
VITE_SUPABASE_ANON_KEY=your_anon_key
```

Backend (`.env.docker`, WIP):

```
POSTGRES_DB=vemdancarjp
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
GOOGLE_CLIENT_ID=<your_client_id>
JWT_SECRET=<min_256_bits_secret>
```

## Deployment

Frontend deployment is automatic via GitHub Actions (`.github/workflows/deploy.yml`) on every push to `main`. It runs type-check, lint, unit tests and build, then publishes `dist/` to GitHub Pages with the CNAME `vemdancarjp.com.br`.

Frontend secrets (`VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`) must be set under **Settings → Secrets and variables → Actions** in the repository. Backend deployment is not configured yet.

## Database tables

- `events` — weekly forró events grouped by `day_id`
- `variable_venues` — venues that change days
- `other_venues` — additional venues
- `admins` — authorized admin Google accounts
- `pending_admins` — accounts waiting for approval by an admin

## AI assistant setup

Claude Code implements, Codex reviews in read-only mode, and the owner approves and merges. See `AGENTS.md` for the rules agents follow and `docs/AI-WORKFLOW.md` for the full workflow.

<img width="1845" height="876" alt="image" src="https://github.com/user-attachments/assets/10782a28-cbe1-4634-aec3-62f1a25debfd" />
