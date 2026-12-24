-- gb supplies the part and database names separately while restoring into a temporary database.
\set ON_ERROR_STOP on
\set migrate :part _migrate

DO $$ BEGIN
  IF current_setting('server_version_num')::int < 170000 THEN
    RAISE EXCEPTION 'gb needs Postgres 17 or newer, and this is %', current_setting('server_version');
  END IF;
END $$;

-- Two at once take turns.
SELECT pg_advisory_lock(472012) \g /dev/null

SELECT format('CREATE ROLE %I LOGIN', login) FROM unnest(ARRAY[:'part', :'migrate']) AS login
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = login) \gexec
-- An owner who isn't a superuser has to join a login before giving it a database.
SELECT format('GRANT %I TO CURRENT_USER', :'migrate') WHERE NOT pg_has_role(:'migrate', 'USAGE') \gexec

-- Have psql send verifiers only. Keep them out of failed statements where we can.
SELECT set_config('log_min_error_statement', 'panic', false) WHERE current_setting('is_superuser') = 'on' \g /dev/null
\password :part
{password}
{password}
\password :migrate
{migrate_password}
{migrate_password}

SELECT format('CREATE DATABASE %I OWNER %I', :'database', :'migrate')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'database') \gexec

-- Only our own server belongs entirely to the game.
\if :local
REVOKE ALL ON DATABASE postgres, template1 FROM PUBLIC;
\endif
REVOKE ALL ON DATABASE :"database" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"database" TO :"part";

-- The running part can use whatever tables a migration adds, but never change their structure.
\connect :"database"
SELECT pg_advisory_lock(472012) \g /dev/null
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrate" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"part";
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrate" IN SCHEMA public GRANT USAGE ON SEQUENCES TO :"part";
