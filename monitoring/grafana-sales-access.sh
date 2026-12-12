#!/bin/sh
# Grafana access for sales staff: they see only the "فروش لارا" folder and land on the
# sales dashboard after login. Safe to re-run. Run from the repo root on the server:
#
#   sh monitoring/grafana-sales-access.sh
#
# What it does (Grafana API, admin login from monitoring/.env):
#   * team "فروش" (created if missing)
#   * folder "Lara" (system dashboards): admins only; Viewer and Editor roles removed
#   * folder "فروش لارا": view for the team only
#   * the team's home dashboard: Lara – فروش
# Then create each person in Grafana (Administration > Users > New user, role Viewer)
# and add them to the team. See docs/monitoring.md, "کاربر فقط فروش".
set -eu

cd "$(dirname "$0")/.."
GRAFANA=${GRAFANA_URL:-http://127.0.0.1:3000}
PASSWORD=$(grep "^GRAFANA_ADMIN_PASSWORD=" monitoring/.env | cut -d= -f2-)
TEAM_NAME="فروش"

api() {  # api METHOD PATH [JSON]; prints the response body, fails on HTTP errors
    method=$1 path=$2 body=${3:-}
    if [ -n "$body" ]; then
        curl -sf -u "admin:$PASSWORD" -H "Content-Type: application/json" -X "$method" "$GRAFANA$path" --data-binary "$body"
    else
        curl -sf -u "admin:$PASSWORD" -X "$method" "$GRAFANA$path"
    fi
}

json() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

for uid in lara lara-sales; do
    api GET "/api/folders/$uid" >/dev/null || { echo "Folder $uid not found: is Grafana provisioned?" >&2; exit 1; }
done

TEAM_ID=$(api GET "/api/teams/search?name=$(python3 -c "import urllib.parse; print(urllib.parse.quote('$TEAM_NAME'))")" \
    | json "next((t['id'] for t in d['teams'] if t['name'] == '$TEAM_NAME'), '')")
if [ -z "$TEAM_ID" ]; then
    TEAM_ID=$(api POST /api/teams "{\"name\": \"$TEAM_NAME\"}" | json "d['teamId']")
    echo "Created team $TEAM_NAME (id $TEAM_ID)"
fi

# Replacing a folder's permission list removes everything not listed (admins keep access).
api POST /api/folders/lara/permissions '{"items": []}' >/dev/null
api POST /api/folders/lara-sales/permissions "{\"items\": [{\"teamId\": $TEAM_ID, \"permission\": 1}]}" >/dev/null
api PUT "/api/teams/$TEAM_ID/preferences" '{"homeDashboardUID": "lara-sales"}' >/dev/null

echo "Team $TEAM_NAME (id $TEAM_ID): views only 'فروش لارا', home = Lara – فروش. 'Lara' folder: admins only."
