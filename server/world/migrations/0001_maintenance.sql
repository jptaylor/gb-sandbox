CREATE TABLE "game" (
	"id" smallint PRIMARY KEY DEFAULT 1 NOT NULL,
	"maintenance" boolean DEFAULT false NOT NULL,
	"game_time" bigint DEFAULT 0 NOT NULL,
	CONSTRAINT "game_id_check" CHECK ("game"."id" = 1)
);
