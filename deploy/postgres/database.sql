-- One part's database and its two logins. `gb` runs this as the owner for each part, after setting `part`,
-- `password` and `migrate_password`. Safe to run again: it creates what's missing and sets the passwords.
\set ON_ERROR_STOP on
\set migrate :part _migrate

-- Postgres logs a statement that fails, and some of these hold a password. Only a superuser can change that.
SELECT set_config('log_min_error_statement', 'panic', false) WHERE current_setting('is_superuser') = 'on' \g /dev/null
-- Two at once take turns.
SELECT pg_advisory_lock(472012) \g /dev/null

SELECT format('CREATE ROLE %I LOGIN', login) FROM unnest(ARRAY[:'part', :'migrate']) AS login
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = login) \gexec
ALTER ROLE :"part" PASSWORD :'password';
ALTER ROLE :"migrate" PASSWORD :'migrate_password';

SELECT format('CREATE DATABASE %I OWNER %I', :'part', :'migrate')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'part') \gexec

-- Postgres lets every login open every database unless told otherwise.
REVOKE ALL ON DATABASE :"part", postgres, template1 FROM PUBLIC;
GRANT CONNECT ON DATABASE :"part" TO :"part";

-- The running part can use whatever tables a migration adds, but never change their structure.
\connect :"part"
SELECT pg_advisory_lock(472012) \g /dev/null
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrate" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"part";
ALTER DEFAULT PRIVILEGES FOR ROLE :"migrate" IN SCHEMA public GRANT USAGE ON SEQUENCES TO :"part";
