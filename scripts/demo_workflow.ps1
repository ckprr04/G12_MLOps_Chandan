$ErrorActionPreference = "Stop"

$Api = if ($env:API) { $env:API } else { "http://localhost:8000/api/v1" }
$Headers = @{
    "X-User-ID" = "demo-lead"
    "X-Tenant-ID" = "industrial-demo"
    "X-Roles" = "model_author,validator,approver,deployer,production_operator"
}

function Invoke-JsonPost {
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][hashtable]$Body,
        [hashtable]$AdditionalHeaders = @{}
    )

    $RequestHeaders = $Headers.Clone()
    foreach ($Key in $AdditionalHeaders.Keys) {
        $RequestHeaders[$Key] = $AdditionalHeaders[$Key]
    }

    Invoke-RestMethod `
        -Method Post `
        -Uri $Uri `
        -Headers $RequestHeaders `
        -ContentType "application/json" `
        -Body ($Body | ConvertTo-Json -Depth 10)
}

Write-Host "Creating demo model..."
try {
    Invoke-JsonPost -Uri "$Api/models" -Body @{
        slug = "demo-bearing-model"
        name = "Demo Bearing Model"
        owner = "Reliability AI"
    } | Out-Null
} catch {
    if ($_.Exception.Response.StatusCode.value__ -ne 409) { throw }
    Write-Host "Model already exists; continuing."
}

Write-Host "Creating version 1.0.0..."
try {
    Invoke-JsonPost -Uri "$Api/models/demo-bearing-model/versions" -Body @{
        version = "1.0.0"
        framework = "scikit-learn"
        algorithm = "random-forest"
        artifact_uri = "s3://models/demo-bearing/1.0.0"
        artifact_digest = "sha256:demo"
    } | Out-Null
} catch {
    if ($_.Exception.Response.StatusCode.value__ -ne 409) { throw }
    Write-Host "Version already exists; continuing."
}

Write-Host "Validating version..."
Invoke-JsonPost -Uri "$Api/models/demo-bearing-model/versions/1.0.0/validate" -Body @{
    passed = $true
    reason = "Validation suite passed"
} | Out-Null

Write-Host "Approving version..."
Invoke-JsonPost -Uri "$Api/models/demo-bearing-model/versions/1.0.0/approvals" -Body @{
    decision = "APPROVED"
    reason = "Approved for controlled release"
} | Out-Null

$IdempotencyKey = "demo-$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())"
Write-Host "Requesting a deployment with one simulated timeout..."
$Deployment = Invoke-JsonPost `
    -Uri "$Api/deployments" `
    -AdditionalHeaders @{ "Idempotency-Key" = $IdempotencyKey } `
    -Body @{
        model_id = "demo-bearing-model"
        version = "1.0.0"
        environment = "staging"
        simulation_failure_mode = "RUNTIME_TIMEOUT"
        simulation_fail_attempts = 1
    }

Write-Host "Deployment ID: $($Deployment.id)"
Write-Host "Open http://localhost:4200/deployments/$($Deployment.id) to observe the failure and retry it."
