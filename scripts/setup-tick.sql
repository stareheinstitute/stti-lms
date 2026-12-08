-- Call the app's scheduled work every minute (plan step 01.05).
-- Run in the Supabase SQL editor as the project owner, after storing the two
-- values below in the vault (once; they never go in this file):
--
--   select vault.create_secret('https://<host>/api/v1/internal/tick', 'sttihub_tick_url');
--   select vault.create_secret('<STTIHUB_CRON_SECRET>', 'sttihub_cron_secret');

create extension if not exists pg_cron;
create extension if not exists pg_net;

-- Scheduling under an existing name replaces that job.
select cron.schedule(
  'sttihub-tick',
  '* * * * *',
  $$
  select net.http_post(
    url := (select decrypted_secret from vault.decrypted_secrets where name = 'sttihub_tick_url'),
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'X-Cron-Secret', (select decrypted_secret from vault.decrypted_secrets where name = 'sttihub_cron_secret')
    ),
    timeout_milliseconds := 300000
  );
  $$
);

-- To check:  select status_code, created from net._http_response order by created desc limit 5;
-- To stop:   select cron.unschedule('sttihub-tick');
