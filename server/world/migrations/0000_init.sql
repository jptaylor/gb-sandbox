CREATE TABLE "characters" (
	"id" bigint PRIMARY KEY NOT NULL,
	"rev" integer NOT NULL,
	"user_id" text NOT NULL,
	"name" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE "id_counters" (
	"entity" text PRIMARY KEY NOT NULL,
	"next" bigint NOT NULL
);

CREATE TABLE "world_lease" (
	"id" smallint PRIMARY KEY DEFAULT 1 NOT NULL,
	"epoch" bigint NOT NULL,
	"holder" text NOT NULL,
	"acquired_at" timestamp with time zone DEFAULT now() NOT NULL,
	"renewed_at" timestamp with time zone DEFAULT now() NOT NULL,
	CONSTRAINT "world_lease_id_check" CHECK ("world_lease"."id" = 1)
);

CREATE UNIQUE INDEX "characters_name_key" ON "characters" USING btree (lower("name"));
CREATE INDEX "characters_user_idx" ON "characters" USING btree ("user_id");