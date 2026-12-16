#!/usr/bin/env bash
# Nightly mnemo backup (Phase 2 close, item 7). Runs from the host crontab.
#
# The embedding column is left out (it is ~70% of the database and can be
# regenerated from text_content). Each backup is one directory:
#   schema_and_data.dump   pg_dump -Fc of everything, without the rows of atoms
#   atoms.copy.gz          COPY of atoms, every column except embedding
#   atoms.columns          the column list of that COPY
#   counts.txt             row counts per table at dump time
# Retention: 7 daily, 4 weekly (Sundays), 12 monthly (1st of the month).
# Restore: scripts/backup/restore.sh <backup dir> <target database URL>.
# Off-host encrypted copies are not set up (open item for Tom).
#
# Usage: nightly_backup.sh [database URL]   (default: mnemo_migrator via ~/.pgpass)
set -euo pipefail
umask 077

DB="${1:-postgresql://mnemo_migrator@localhost:5432/mnemo}"
ROOT="${MNEMO_BACKUP_ROOT:-$HOME/backups/mnemo}"
STAMP="$(date -u +%Y-%m-%d)"
OUT="$ROOT/daily/$STAMP"
TMP="$OUT.partial"

rm -rf "$TMP"; mkdir -p "$TMP" "$ROOT/daily" "$ROOT/weekly" "$ROOT/monthly"

cols="$(psql -X -At "$DB" -c "SELECT string_agg(quote_ident(attname), ',' ORDER BY attnum) FROM pg_attribute
        WHERE attrelid = 'public.atoms'::regclass AND attnum > 0 AND NOT attisdropped AND attname <> 'embedding'")"
echo "$cols" > "$TMP/atoms.columns"

# One snapshot for both parts, so every edge / decision in the dump has its atom
# in the COPY: a held transaction exports it; pg_dump and the COPY import it.
coproc HOLD { psql -X -q -At "$DB"; }
echo "BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT pg_export_snapshot();" >&"${HOLD[1]}"
read -r SNAP <&"${HOLD[0]}"
[ -n "$SNAP" ] || { echo "no snapshot" >&2; exit 1; }
pg_dump -Fc --snapshot="$SNAP" --exclude-table-data=public.atoms -f "$TMP/schema_and_data.dump" "$DB"
psql -X -q -v ON_ERROR_STOP=1 "$DB" <<SQL | gzip -6 > "$TMP/atoms.copy.gz"
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET TRANSACTION SNAPSHOT '$SNAP';
COPY (SELECT $cols FROM public.atoms) TO STDOUT;
COMMIT;
SQL
echo "COMMIT;" >&"${HOLD[1]}"; exec {HOLD[1]}>&-; wait "$HOLD_PID" 2>/dev/null || true

psql -X -At "$DB" -c "SELECT relname, n_live_tup FROM pg_stat_user_tables ORDER BY relname" > "$TMP/counts.txt"
echo "atoms_exact|$(psql -X -At "$DB" -c 'SELECT count(*) FROM public.atoms')" >> "$TMP/counts.txt"

pg_restore -l "$TMP/schema_and_data.dump" > /dev/null          # readable
[ "$(zcat "$TMP/atoms.copy.gz" | wc -l)" -gt 0 ]                 # not empty

rm -rf "$OUT"; mv "$TMP" "$OUT"
if [ "$(date -u +%u)" = 7 ]; then rm -rf "$ROOT/weekly/$STAMP"; cp -a "$OUT" "$ROOT/weekly/$STAMP"; fi
if [ "$(date -u +%d)" = 01 ]; then rm -rf "$ROOT/monthly/$STAMP"; cp -a "$OUT" "$ROOT/monthly/$STAMP"; fi

prune() { find "$1" -mindepth 1 -maxdepth 1 -type d -name '????-??-??' | sort -r | tail -n +"$(($2 + 1))" | xargs -r rm -rf; }
prune "$ROOT/daily" 7
prune "$ROOT/weekly" 4
prune "$ROOT/monthly" 12

echo "$(date -u +%FT%TZ) backup ok: $OUT ($(du -sh "$OUT" | cut -f1))"
