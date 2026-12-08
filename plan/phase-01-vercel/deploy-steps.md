# First deployment (step 01.05)

Run from the repository root. Steps marked **owner** involve secrets or account settings.

1. **owner** Create and link the project: `vercel link` (team "stareheinstitute's projects", new project). In its settings set the framework preset to Services if Vercel has not done so. Note the production address (`<name>.vercel.app`).
2. **owner** `bash scripts/set-vercel-env.sh <name>.vercel.app <org-slug>` copies `.env.deploy.local` to the project and adds the two missing secrets to that file.
3. **owner** Create the organization and first admin in the hosted database. Add `STTIHUB_INITIAL_ORG_NAME`, `STTIHUB_INITIAL_ORG_SLUG`, `STTIHUB_INITIAL_ADMIN_EMAIL` and `STTIHUB_INITIAL_ADMIN_PASSWORD` to `.env.deploy.local`, then in `apps/api`:
   `uv run --env-file ../../.env.deploy.local python cli.py install --short`
   Remove the password line afterwards. Not yet tried against the hosted database.
4. Deploy: `vercel deploy --prod`. "Production" here is the new project, still on the test database; the old system is not touched.
5. **owner** Allow the browser to upload to the bucket: in Cloudflare R2, `sttihub-media` > Settings > CORS policy:
   `[{"AllowedOrigins":["https://<name>.vercel.app"],"AllowedMethods":["PUT"],"AllowedHeaders":["content-type"]}]`
6. **owner** Start the minute tick: follow the comments in `scripts/setup-tick.sql` in the Supabase SQL editor of `stti-hub-test`.
7. Check: sign in, open a course, upload a 50 MB file, send a message, `net._http_response` shows 200 each minute, `x-vercel-forwarded-for` carries the client address.
8. Usage probe and the go/no-go table in `overview.md`. The probe script is still to be written.
