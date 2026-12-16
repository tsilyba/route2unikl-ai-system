# Route2UniKL STAGING deployment commands (M6-3D). Example only; placeholders. NOTHING here may run without the owner's
# approval of that step (RELEASE_READINESS_RUNBOOK.md section 17.13). Every command names the project explicitly; there
# is no .firebaserc and no default gcloud project is relied on. Run the Firebase CLI from OUTSIDE the repository.
$Project = '<staging-project-id>'
$Region  = 'asia-southeast1'
$Repo    = '<absolute path to the route2unikl-ai-system repository>'
$Image   = "$Region-docker.pkg.dev/$Project/route2unikl/route2unikl-api:<git commit, e.g. the short SHA>"

# --- F. Image (Cloud Build; needs billing and the Cloud Build + Artifact Registry APIs) ---------------------------------
# 1. What would be uploaded (offline; MUST list 53 files: Dockerfile, .dockerignore, requirements.txt, main.py, core/,
#    routes/, services/, data/ — never serviceAccountKey.json, .env, .venv, chroma_db or .cache; backend/.gcloudignore):
#   gcloud meta list-files-for-upload "$Repo\backend"
# 2. One Docker repository in the same region (once):
#   gcloud artifacts repositories create route2unikl --repository-format=docker --location=$Region --project=$Project
# 3. Build and push the image:
#   gcloud builds submit "$Repo\backend" --project=$Project --region=$Region --tag=$Image
# 4. Confirm the image exists (and later delete all but the last 2 images to stay within 0.5 GB free storage):
#   gcloud artifacts docker images list "$Region-docker.pkg.dev/$Project/route2unikl" --project=$Project

# --- J. Cloud Run, PRIVATE first (no public invoker; only the owner's identity token can call it) ---------------------
#   gcloud run deploy route2unikl-api --project=$Project --region=$Region --image=$Image `
#     --service-account=<runtime service account email> --no-allow-unauthenticated `
#     --min-instances=0 --max-instances=1 --concurrency=20 --cpu=1 --memory=512Mi --timeout=60 `
#     --env-vars-file=<filled copy of backend-cloud-run-staging.env.yaml.example, outside the repository>
# --- K. Verify (owner's identity token; the container must answer ready = metadata identity and project verified) ----
#   $Url = gcloud run services describe route2unikl-api --project=$Project --region=$Region --format='value(status.url)'
#   $Tok = gcloud auth print-identity-token
#   curl.exe -s -H "Authorization: Bearer $Tok" "$Url/api/health"          # {"status":"ok"}
#   curl.exe -s -H "Authorization: Bearer $Tok" "$Url/api/health/ready"    # {"status":"ready"}  (else: STOP)
#   curl.exe -s -i -X OPTIONS -H "Authorization: Bearer $Tok" -H "Origin: https://$Project.web.app" `
#     -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type,x-firebase-appcheck" `
#     "$Url/api/account/register"                                           # 200 and the header allowed
#   Only then (approved IAM change on this service only):
#   gcloud run services add-iam-policy-binding route2unikl-api --project=$Project --region=$Region `
#     --member=allUsers --role=roles/run.invoker
# Later revisions: deploy with --no-traffic --tag=candidate, verify https://candidate---<service URL host>/api/health/ready,
# then: gcloud run services update-traffic route2unikl-api --project=$Project --region=$Region --to-latest
# Rollback: gcloud run services update-traffic route2unikl-api --project=$Project --region=$Region --to-revisions=<previous>=100

# --- L. Frontend: build into frontend/dist-hosting (never frontend/dist), then deploy Hosting --------------------------
# From frontend/, with the variables of frontend-staging-build.example.ps1 set in THIS window:
#   npm run build -- --mode staging --outDir dist-hosting --emptyOutDir
# From a folder OUTSIDE the repository (the predeploy hook refuses a build made for another project, and production):
#   firebase deploy --only hosting --project $Project --config "$Repo\firebase.json"
