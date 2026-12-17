#!/usr/bin/env bash
# Restore a nightly_backup.sh directory into an EMPTY database (with the vector
# extension available). Embeddings come back NULL: re-embed from text_content
# before recall is used. Prints row counts to compare with counts.txt.
#
# Usage: restore.sh <backup dir> <target database URL>
set -euo pipefail
DIR="$1"; DB="$2"
[ -f "$DIR/schema_and_data.dump" ] && [ -f "$DIR/atoms.copy.gz" ] || { echo "not a backup dir: $DIR" >&2; exit 1; }
pg_restore --no-owner --no-privileges --section=pre-data -d "$DB" "$DIR/schema_and_data.dump"
pg_restore --no-owner --no-privileges --section=data --disable-triggers -d "$DB" "$DIR/schema_and_data.dump" 2>/dev/null \
  || pg_restore --no-owner --no-privileges --section=data -d "$DB" "$DIR/schema_and_data.dump"
zcat "$DIR/atoms.copy.gz" | psql -X -q -v ON_ERROR_STOP=1 "$DB" -c "\\copy public.atoms ($(cat "$DIR/atoms.columns")) FROM STDIN"
pg_restore --no-owner --no-privileges --section=post-data -d "$DB" "$DIR/schema_and_data.dump"
psql -X -At "$DB" -c "ANALYZE" -c "SELECT relname, n_live_tup FROM pg_stat_user_tables ORDER BY relname"
psql -X -At "$DB" -c "SELECT 'atoms_exact|' || count(*) FROM public.atoms"
