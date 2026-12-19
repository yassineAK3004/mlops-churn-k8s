$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-ChurnKubectl { & kubectl --context=churn-lab @args
if ($LASTEXITCODE -ne 0) { throw "kubectl $args" } }

if (!(Test-Path k8s/secret.yaml)) {
    Copy-Item secret.example.yaml k8s/secret.yaml
}
foreach ($item in 'configmap','secret','service','networkpolicy','pvc','job-train') {
    Invoke-ChurnKubectl apply -f "k8s/$item.yaml"
}
Invoke-ChurnKubectl wait --for=condition=complete job/churn-train --timeout=300s
Invoke-ChurnKubectl logs job/churn-train
Invoke-ChurnKubectl apply -f k8s/deployment.yaml
Invoke-ChurnKubectl rollout status deployment/churn-api --timeout=240s
Invoke-ChurnKubectl get 'pods,svc,pvc,networkpolicy'
Invoke-ChurnKubectl exec deploy/churn-api '--' printenv MODEL_NAME LOG_LEVEL
Invoke-ChurnKubectl exec deploy/churn-api '--' sh -c 'printenv MONITORING_TOKEN >/dev/null'
Invoke-ChurnKubectl exec deploy/churn-api '--' ls /app/registry /app/logs
