#!/bin/bash
# Copies test CSVs from test_data/ into uploads/ for docker-compose csv-loader
# Run from repo root: bash docker/app/demo_seed.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
UPLOADS="$REPO_ROOT/docker/uploads"
TEST_DATA="$REPO_ROOT/databricks/volumes/app_data/test_data"

echo "Seeding test data from: $TEST_DATA"
echo "Destination:            $UPLOADS"

cp "$TEST_DATA/use_case_master.csv"            "$UPLOADS/"
cp "$TEST_DATA/functional_requirements.csv"    "$UPLOADS/"
cp "$TEST_DATA/nonfunctional_requirements.csv" "$UPLOADS/"
cp "$TEST_DATA/data_quality_rules.csv"         "$UPLOADS/"
cp "$TEST_DATA/transformation_rules.csv"       "$UPLOADS/"
cp "$TEST_DATA/source_systems.csv"             "$UPLOADS/"
cp "$TEST_DATA/source_tables.csv"              "$UPLOADS/"
cp "$TEST_DATA/source_columns.csv"             "$UPLOADS/"
cp "$TEST_DATA/target_tables.csv"              "$UPLOADS/"
cp "$TEST_DATA/target_columns.csv"             "$UPLOADS/"
cp "$TEST_DATA/stakeholders.csv"               "$UPLOADS/"
cp "$TEST_DATA/data_implementation.csv"        "$UPLOADS/"
cp "$TEST_DATA/use_case_implementation.csv"    "$UPLOADS/"
cp "$TEST_DATA"/ref_*.csv                      "$UPLOADS/"

echo ""
echo "Files seeded:"
ls "$UPLOADS/"*.csv 2>/dev/null | xargs -I{} basename {}
echo ""
echo "Test data seeded into docker/uploads/"
