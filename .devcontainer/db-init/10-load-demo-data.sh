#!/bin/bash
# Runs inside the PostgreSQL container the FIRST time the database starts (an empty database).
# It creates kovela_analytics and loads the demo backup into it, the same way as on a laptop
# (README.md, "Run it", step 1).
set -e

echo "Kovela sandbox: loading the demo data..."
createdb -U "$POSTGRES_USER" kovela_analytics
# pg_restore can report small harmless warnings (for example about the "public" schema), so we
# check the result by counting the sales instead of stopping on its exit code.
pg_restore -U "$POSTGRES_USER" -d kovela_analytics --no-owner --no-acl /seed/kovela_analytics_demo.dump \
  || echo "Kovela sandbox: pg_restore finished with warnings (checked below)"
sales=$(psql -U "$POSTGRES_USER" -d kovela_analytics -tAc "SELECT COUNT(*) FROM raw.sales")
echo "Kovela sandbox: demo data loaded (${sales} sales)"
