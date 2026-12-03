-- The new app's own corner of a shared Supabase project (plan step 01.02).
-- Run as the project owner. Safe to run again; running it again changes the password.
-- Replace __APP_PASSWORD_VERIFIER__ with a SCRAM-SHA-256 verifier, so the plain
-- password never reaches the server or this repository.
-- Never touches the `public` or `auth` schemas: they hold the old system's copy.

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'sttihub_app') then
    create role sttihub_app login;
  end if;
end
$$;

alter role sttihub_app with login password '__APP_PASSWORD_VERIFIER__';

-- The owner must be able to act as the role to create a schema owned by it.
grant sttihub_app to current_user;

create schema if not exists sttihub authorization sttihub_app;
revoke all on schema sttihub from public, anon, authenticated;

create schema if not exists extensions;
create extension if not exists vector with schema extensions;
grant usage on schema extensions to sttihub_app;

alter role sttihub_app set search_path = sttihub, extensions;
