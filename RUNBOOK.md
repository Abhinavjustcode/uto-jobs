# UTO Jobs — Operations & Alert Runbook (Simple Hinglish)

## 1. Agar Site Par Jobs Update Nahi Ho Rahe (> 45 mins)
- Check: pipeline_health.json ya GitHub Actions tab mein Unified UTO Jobs Pipeline dekho.
- Reason: GitHub scheduled cron kabhi-kabhi 15-30 min delay hota hai, ya koi source rate-limit hua hai.
- Action: GitHub Actions mein Unified UTO Jobs Pipeline -> Run workflow dabao, ya local Mac par:
    python3 fast_pulse.py && python3 run_pipeline.py

## 2. Emergency One-Command Rollback (Agar jobs.json ya ai_jobs.json Corrupt Ho Jaye)
    cp -f last_good/jobs.json jobs.json && cp -f last_good/ai_jobs.json ai_jobs.json

## 3. External Cron Trigger (cron-job.org) Setup Steps
1. GitHub -> Settings -> Developer settings -> Personal access tokens -> Fine-grained tokens par jao.
2. Sirf Abhinavjustcode/uto-jobs repo select karo aur Actions: Read and write permission do (expiry 1 year rakho).
3. cron-job.org par free account banao -> Create Cronjob:
   - URL: https://github.com
   - Method: POST
   - Header: Authorization: Bearer <TOKEN>
   - Body: {"ref":"main"}
   - Schedule: Every 10 minutes.

## 4. Dead-Man Alert (Healthchecks.io)
- healthchecks.io par ek check banao (period 1 hour, grace 1 hour) aur uska ping URL GitHub repo secrets mein HEALTHCHECK_PING_URL naam se add karo. Pipeline 2 ghante tak nahi chali toh email alert aa jayega.
