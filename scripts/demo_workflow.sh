#!/usr/bin/env sh
set -eu
API="${API:-http://localhost:8000/api/v1}"
HEADERS="-H X-User-ID:demo-lead -H X-Tenant-ID:industrial-demo -H X-Roles:model_author,validator,approver,deployer,production_operator"

curl -fsS $HEADERS -H 'Content-Type: application/json' -d '{"slug":"demo-bearing-model","name":"Demo Bearing Model","owner":"Reliability AI"}' "$API/models"
curl -fsS $HEADERS -H 'Content-Type: application/json' -d '{"version":"1.0.0","framework":"scikit-learn","algorithm":"random-forest","artifact_uri":"s3://models/demo-bearing/1.0.0","artifact_digest":"sha256:demo"}' "$API/models/demo-bearing-model/versions"
curl -fsS $HEADERS -H 'Content-Type: application/json' -d '{"passed":true,"reason":"Validation suite passed"}' "$API/models/demo-bearing-model/versions/1.0.0/validate"
curl -fsS $HEADERS -H 'Content-Type: application/json' -d '{"decision":"APPROVED","reason":"Approved for controlled release"}' "$API/models/demo-bearing-model/versions/1.0.0/approvals"
curl -fsS $HEADERS -H 'Content-Type: application/json' -H "Idempotency-Key: demo-$(date +%s)" -d '{"model_id":"demo-bearing-model","version":"1.0.0","environment":"staging","simulation_failure_mode":"RUNTIME_TIMEOUT","simulation_fail_attempts":1}' "$API/deployments"
echo "Open http://localhost:4200/deployments to observe and retry the deployment."
