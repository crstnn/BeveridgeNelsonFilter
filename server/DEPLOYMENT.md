# Deploying the server

The server runs on Google Cloud Run, where merging a change to `server/` deploys it.
To go back to the old Heroku server, revert `baseBackendURL` in `bn-filter-app/src/config.js`.

## Setting up Cloud Run (once)

1. Create a Google Cloud project and link a billing account.
2. In Cloud Shell, clone this repository and run
   `PROJECT_ID=<project-id> GITHUB_REPO=crstnn/BeveridgeNelsonFilter bash infra/gcp-setup.sh`.
3. Add the five values it prints as GitHub Actions variables.
4. Run the **Deploy server to Cloud Run** workflow. Its summary shows the URL.
5. Compare it with Heroku, then change `baseBackendURL` in `bn-filter-app/src/config.js`.

## Cold starts

Cloud Run stops the server after about 15 idle minutes. bayesian-local-projections takes
3.5 to 7.5 s to start again, so the site does what that one does: it wakes the server when
the page and the data form open, and retries when Cloud Run turns a request away.

## Limits

Set in `config.ini`; an environment variable of the same name overrides one.

| Limit | Value |
|---|---|
| Length of a run | 35 s (long runs take about 1.5 times as long as on Heroku) |
| Wait for a free slot | 40 s, longer than any run |
| Runs per internet address (per instance) | 500 an hour, as a class can share one |
| Run time, all visitors | 2 h a day, 8 h a month (UTC) |
| Cloud Run instances | 8, with 2 requests each |
| Google spend cap / email alert | 6 / 7 a month, in the billing currency |

The free tier (180,000 vCPU-seconds a month) is shared by every project on a billing
account. bayesian-local-projections can use 129,600 of it and 8 hours here uses 28,800,
so raise either limit with the other in mind.

To roll back: Cloud Run > bnf-api > Revisions.
