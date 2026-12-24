# Subscription Deployment

## Release sequence

1. Deploy to staging with a recent database backup and verify the configured `DATABASE_URL` targets staging.
2. Install backend dependencies from `backend/requirements.txt` and run `python manage.py migrate` during deployment.
3. Run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and the subscription test suite before promotion.
4. Ensure the four initial plans exist and verify their configured NPR prices, durations, active flags, and privileges in the admin interface. The existing seed command is `python manage.py seed_cafekhoj`.
5. Configure a Render Cron Job in the same environment as the web service. Use the backend root/build environment and command `python manage.py process_subscriptions`; schedule hourly. Give it the same `DATABASE_URL`, `SECRET_KEY`, email settings, and other runtime variables needed by Django. Do not point the job at production until staging confirms that it expires and restores a test subscription exactly once.
6. Configure Django email settings (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL`) on Render. Verify delivery and check the `Notification.email_sent` / `email_sent_at` fields.
7. Build and deploy the frontend to Vercel with `VITE_API_URL` pointing at the deployed API. Confirm CORS allows the exact Vercel origins.
8. On staging, verify owner requests remain pending, admin approval records verified payment and a terms snapshot, renewal extends from the old expiry before expiry and from approval time after expiry, cancellation retains access until the boundary, and an expired paid API operation returns forbidden.
9. Promote only after migrations, rollback plan, cron execution, email delivery, and existing login/listing/review/photo flows are verified.

## Operational checks

- Inspect Render web and cron logs for `process_subscriptions completed` and exceptions, including the `emails_retried` count.
- Run the cron command manually in staging to diagnose a missed execution; it is idempotent.
- Never run it against a production database as a test.
- Check Supabase connection limits before running cron and web workers concurrently.
- Do not remove cafe rows or manually reset `CafeIdSequence.last_value`.
- For rollback, roll back application code only after assessing migration compatibility; do not drop subscription data or cafe codes.

The repository has no Render Blueprint file today, so cron provisioning must be performed in the Render dashboard or added to the team's existing Blueprint after verifying its service/environment references.
