// Self-contained local Postgres for development.
// Starts an embedded Postgres (no system install / Docker needed) and keeps it
// running until you Ctrl-C. Point DATABASE_URL at it (see .env).
//
//   bun run scripts/db.ts
//
import EmbeddedPostgres from "embedded-postgres";
import { mkdirSync, readdirSync, symlinkSync, existsSync, lstatSync } from "node:fs";
import { join } from "node:path";

// The embedded-postgres beta ships fully-versioned dylibs (e.g.
// libzstd.1.5.7.dylib) but the postgres binary is linked against the shorter
// soname (libzstd.1.dylib). A fresh `bun install` wipes node_modules, so we
// recreate the missing major-version + bare symlinks on every startup.
function healDylibSymlinks() {
  const libDir = new URL(
    "../node_modules/@embedded-postgres/darwin-arm64/native/lib",
    import.meta.url
  ).pathname;
  if (!existsSync(libDir)) return;
  for (const f of readdirSync(libDir)) {
    if (!f.endsWith(".dylib")) continue;
    if (lstatSync(join(libDir, f)).isSymbolicLink()) continue;
    const m = f.match(/^(.+?)\.(\d+)\..*\.dylib$/); // libzstd . 1 . 5.7 .dylib
    if (!m) continue;
    const [, name, major] = m;
    for (const link of [`${name}.${major}.dylib`, `${name}.dylib`]) {
      const target = join(libDir, link);
      if (!existsSync(target)) {
        try { symlinkSync(f, target); } catch {}
      }
    }
  }
}

healDylibSymlinks();

const DATA_DIR = new URL("../.pgdata", import.meta.url).pathname;
const PORT = 5433; // avoid clashing with any system Postgres on 5432
const USER = "postgres";
const PASSWORD = "postgres";
const DB_NAME = "trading";

mkdirSync(DATA_DIR, { recursive: true });

const pg = new EmbeddedPostgres({
  databaseDir: DATA_DIR,
  user: USER,
  password: PASSWORD,
  port: PORT,
  persistent: true,
});

// initialise() only needs to run on the very first start; ignore "already
// initialised" errors on subsequent runs.
try {
  await pg.initialise();
} catch (err: any) {
  if (!String(err?.message ?? err).match(/exists|initialised|initialized/i)) {
    throw err;
  }
}

await pg.start();

try {
  await pg.createDatabase(DB_NAME);
  console.log(`Created database "${DB_NAME}"`);
} catch {
  // already exists — fine
}

console.log(
  `\nLocal Postgres running on port ${PORT}.\n` +
    `DATABASE_URL="postgresql://${USER}:${PASSWORD}@localhost:${PORT}/${DB_NAME}"\n` +
    `Leave this process running. Press Ctrl-C to stop.\n`
);

const shutdown = async () => {
  console.log("\nStopping Postgres...");
  await pg.stop();
  process.exit(0);
};
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
