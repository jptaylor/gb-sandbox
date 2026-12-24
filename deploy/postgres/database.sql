-- One part's database and its two logins. `gb` runs this as the owner for each part, after setting `part`,
-- `database`, `password` and `migrate_password`. The database has another name while a backup is loaded into it. Safe to run again: it creates what's missing and sets the passwords.
\set ON_ERROR_STOP on
\set migrate :part _migrate

DO $$ BEGIN
  IF current_setting('server_version_num')::int < 170000 THEN
    RAISE EXCEPTION 'gb needs Postgres 17 or newer, and this is %', current_setting('server_version');
  END IF;
END $$;

-- Postgres logs a statement that fails, and some of these hold a password. Only a superuser can change that.
SELECT set_config('log_min_error_statement', 'panic', false) WHERE current_setting('is_superuser') = 'on' \g /dev/null
-- Two at once take turns.
SELECT pg_advisory_lock(472012) \g /dev/null

SELECT format('CREATE ROLE %I LOGIN', login) FROM unnest(ARRAY[:'part', :'migrate']) AS login
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = login) \gexec
-- An owner who isn't a superuser has to join a login before giving it a database.
SELECT format('GRANT %I TO CURRENT_USER', :'migrate') WHERE NOT pg_has_role(:'migrate', 'USAGE') \gexec
ALTER ROLE :"part" PASSWORD :'password';
ALTER ROLE :"migrate" PASSWORD :'migrate_password';

SELECT format('CREATE DATABASE %I OWNER %I', :'database', :'migrate')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'database') \gexec

-- Postgres lets every login open every database unless told otherwise. A provider keeps the last two for itself.
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', datname) FROM pg_database
WHERE datname IN (:'database', 'postgres', 'template1') AND pg_has_role(datdba, 'USAGE') \gexec
GRANT CONNECT ON DATABASE :"database" TO :"part";

-- The running part can use whatever tables a migration adds, but never change their structure.
\connect :"database"
SELECT pg_advisory_lock(472012) \g /dev/null
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrate" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"part";
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrate" IN SCHEMA public GRANT USAGE ON SEQUENCES TO :"part";
