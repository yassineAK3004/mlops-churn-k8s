# API Churn sur Kubernetes · MLIAEdu

[![Intégration](https://github.com/yassineAK3004/mlops-churn-k8s/actions/workflows/mlops-ci-cd.yml/badge.svg)](https://github.com/yassineAK3004/mlops-churn-k8s/actions)

Ce lab reprend le [pipeline du lab 1](https://github.com/yassineAK3004/lab1mlopsmledu) et déploie deux réplicas FastAPI dans Minikube. Le Job génère les données synthétiques, les prépare, entraîne puis évalue le candidat. Seul `register.py` active le modèle si son F1 atteint 0,70 et dépasse la référence.

## Reproduire sous PowerShell

Prérequis locaux — Python 3.12, Docker Desktop en mode Linux, kubectl et Minikube. Exécuter les commandes depuis la racine. Si Minikube est installé dans `tools`, ajouter ce dossier au PATH de la session.

```powershell
$env:Path = "$PWD\tools;$env:Path"
py -3.12 -m venv venv_mlops
.\venv_mlops\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
minikube start -p churn-lab --driver=docker --keep-context --cpus=2 --memory=2400mb --cni=calico
kubectl --context churn-lab get ns
docker build -t churn-api:v1 .
docker save churn-api:v1 -o churn-api_v1.tar
minikube -p churn-lab image load churn-api_v1.tar
minikube -p churn-lab image ls | Select-String churn-api
.\deploy.ps1
```

Le script cible explicitement `churn-lab`. Il copie [le secret pédagogique](secret.example.yaml) dans `k8s/secret.yaml` si absent. La valeur est fictive. Base64 est réversible. Conserver les vrais secrets hors de Git.

| Ressource | Rôle |
|---|---|
| [Job](k8s/job-train.yaml) et [PVC](k8s/pvc.yaml) | Le volume de 5 Gio partage modèles, registre et journaux sur le nœud unique. |
| [Deployment](k8s/deployment.yaml) | Deux pods, avec sondes de démarrage, de disponibilité et de vie sur le port 8000. |
| [ConfigMap](k8s/configmap.yaml) | Injecte MODEL_NAME et LOG_LEVEL. Le registre désigne le fichier réellement chargé. |
| [Service](k8s/service.yaml) | NodePort 30080 → service 80 → conteneur 8000. |
| [NetworkPolicy](k8s/networkpolicy.yaml) | Calico autorise le trafic entrant des pods du même namespace sur TCP 8000. |

## Vérifier l’API

Dans un premier terminal, conserver la redirection ouverte.

```powershell
kubectl --context churn-lab port-forward svc/churn-api-service 30080:80
```

Dans un second terminal, lancer les trois prédictions et analyser les journaux partagés.

```powershell
Invoke-RestMethod http://127.0.0.1:30080/health
py -3.12 smoke.py
kubectl --context churn-lab exec deploy/churn-api -- python src/monitor_drift.py
```

Dans Postman, envoyer un POST à `http://127.0.0.1:30080/predict` avec le corps JSON suivant.

```json
{"tenure_months":48,"num_complaints":0,"avg_session_minutes":60,"plan_type":"premium","region":"EU","request_id":"req-safe"}
```

Pour vérifier la persistance, relancer le déploiement puis contrôler le registre et le journal. Après redémarrage, relancer la redirection si le pod ciblé a changé.

```powershell
kubectl --context churn-lab rollout restart deployment/churn-api
kubectl --context churn-lab rollout status deployment/churn-api
kubectl --context churn-lab exec deploy/churn-api -- cat /app/registry/current_model.txt
kubectl --context churn-lab exec deploy/churn-api -- wc -l /app/logs/predictions.log
```

Un Job terminé ne se relance pas avec un simple apply. Pour réentraîner, supprimer uniquement le Job avec `kubectl --context churn-lab delete job churn-train`, puis relancer `.\deploy.ps1`. Pour arrêter le cluster sans supprimer son stockage, utiliser `minikube stop -p churn-lab`.

La CI GitHub construit l’image et exécute la commande du Job dans Docker, puis teste les routes et le drift. Les vérifications Kubernetes se font sur le cluster local.

## Résultats sur Minikube le 19 décembre 2026

Le Job a obtenu un F1 de 0,7081 sur le jeu de test contre 0,6957 pour la référence. Le seuil de décision choisi sur validation est de 0,31. L’API du lab 1 conserve son seuil fixe de 0,50 pour les prédictions. Le score du Job ne mesure donc pas directement ce seuil de service.

Les deux réplicas étaient prêts. Les routes `/startup`, `/health` et `/ready` ont renvoyé HTTP 200.

| Requête | Probabilité de churn | Classe |
|---|---:|---:|
| req-safe | 0,158025 | 0 |
| req-medium | 0,610199 | 1 |
| req-risk | 0,966106 | 1 |

Après un redémarrage du Deployment, le registre pointait toujours vers le même fichier et les trois prédictions étaient présentes sur le PVC. Aucune des trois variables suivies ne dépassait le seuil de drift de 3 écarts-types. Ces trois exemples vérifient le fonctionnement du script et restent insuffisants pour conclure sur une population réelle.
