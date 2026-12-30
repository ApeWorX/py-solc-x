#!/usr/bin/env bash
set -euo pipefail

NEXUS_URL="${SOLCX_NEXUS3_URL:-http://localhost:8081}"
NEXUS_REPO="${SOLCX_NEXUS3_REPO:-solc-mirror}"
NEW_PASSWORD="solcx-nexus3-admin"
TMP_DIR="${RUNNER_TEMP:-/tmp}"

echo "Waiting for Nexus 3 at ${NEXUS_URL}..."
for _ in $(seq 1 90); do
  if curl -fsS "${NEXUS_URL}/service/rest/v1/status" >/dev/null 2>&1; then
    break
  fi
  sleep 5
done
curl -fsS "${NEXUS_URL}/service/rest/v1/status" >/dev/null

DOCKER=(docker)
if ! docker ps >/dev/null 2>&1; then
  DOCKER=(sudo docker)
fi

CONTAINER_ID="$("${DOCKER[@]}" ps --filter "ancestor=sonatype/nexus3" --format '{{.ID}}' | head -n 1)"
if [[ -z "${CONTAINER_ID}" ]]; then
  echo "Could not find a running sonatype/nexus3 container" >&2
  exit 1
fi

INITIAL_PASSWORD="$("${DOCKER[@]}" exec "${CONTAINER_ID}" cat /nexus-data/admin.password)"

# Community Edition blocks writes until the EULA is accepted. The POST body must
# reuse the exact disclaimer text returned by GET.
curl -fsS -u "admin:${INITIAL_PASSWORD}" \
  "${NEXUS_URL}/service/rest/v1/system/eula" > "${TMP_DIR}/nexus-eula.json"
python3 - "${TMP_DIR}/nexus-eula.json" "${NEXUS_URL}" "${INITIAL_PASSWORD}" <<'PY'
import json
import sys
import urllib.request

path, nexus_url, password = sys.argv[1:]
data = json.load(open(path))
if data.get("accepted") is True:
    raise SystemExit(0)
payload = json.dumps({"accepted": True, "disclaimer": data["disclaimer"]}).encode()
request = urllib.request.Request(
    f"{nexus_url}/service/rest/v1/system/eula",
    data=payload,
    method="POST",
    headers={"Content-Type": "application/json"},
)
password_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
password_mgr.add_password(None, nexus_url, "admin", password)
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(password_mgr))
opener.open(request)
PY

if ! curl -fsS -u "admin:${NEW_PASSWORD}" "${NEXUS_URL}/service/rest/v1/status" >/dev/null 2>&1; then
  curl -fsS -u "admin:${INITIAL_PASSWORD}" -X PUT \
    "${NEXUS_URL}/service/rest/v1/security/users/admin/change-password" \
    -H "Content-Type: text/plain" \
    -d "${NEW_PASSWORD}"
fi

curl -fsS -u "admin:${NEW_PASSWORD}" -X PUT \
  "${NEXUS_URL}/service/rest/v1/security/anonymous" \
  -H "Content-Type: application/json" \
  -d '{"enabled": true, "userId": "anonymous", "realmName": "NexusAuthorizingRealm"}'

curl -fsS -u "admin:${NEW_PASSWORD}" -X POST \
  "${NEXUS_URL}/service/rest/v1/repositories/raw/hosted" \
  -H "Content-Type: application/json" \
  -d "{
    \"name\": \"${NEXUS_REPO}\",
    \"online\": true,
    \"storage\": {
      \"blobStoreName\": \"default\",
      \"strictContentTypeValidation\": false,
      \"writePolicy\": \"ALLOW\"
    }
  }"

upload_stub() {
  local path="$1"
  local content="$2"
  printf '%s' "${content}" > "${TMP_DIR}/nexus-stub"
  curl -fsS -u "admin:${NEW_PASSWORD}" --upload-file "${TMP_DIR}/nexus-stub" \
    "${NEXUS_URL}/repository/${NEXUS_REPO}/${path}"
}

upload_stub "v0.8.27/solc-static-linux" "nexus3-stub-solc-0.8.27"
upload_stub "v0.8.28/solc-static-linux" "nexus3-stub-solc-0.8.28"
upload_stub "v0.8.28/solc-macos" "nexus3-stub-solc-macos-0.8.28"

# Confirm anonymous clients can list via the browse endpoint and download via /repository/.
# Browse nodes can lag briefly after the first uploads.
for _ in $(seq 1 30); do
  if curl -fsS "${NEXUS_URL}/service/rest/repository/browse/${NEXUS_REPO}/" | grep -q "v0.8.28"; then
    break
  fi
  sleep 2
done
curl -fsS "${NEXUS_URL}/service/rest/repository/browse/${NEXUS_REPO}/" | grep -q "v0.8.28"
curl -fsS "${NEXUS_URL}/repository/${NEXUS_REPO}/v0.8.28/solc-static-linux" >/dev/null

echo "Nexus 3 raw repository ${NEXUS_REPO} is ready"
