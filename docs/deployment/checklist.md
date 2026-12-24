# Deployment checklist

Everything it takes to put the world server, the API and their databases online, in order. It uses `dev`. For `prod`,
do the same with `--target prod`.

It stops before the agents, so nobody can play yet at the end of it.

> [!WARNING] Not all of this works yet
> You can do steps 1 to 3 today, apart from the TODOs, but only the database steps of the Neon guide have
> been tried. In step 4, `gb` only prints what it would do and then fails, and there are no parts to deploy yet.

## 1. Get what you need

- **A server** with Docker, that you can reach over SSH. The world server and the API both run on it.
- **Two web addresses** that point to it, one for the API and one for the world server. The world server needs its own
  because the voice agent runs somewhere else and connects over the internet.
- **HTTPS** on both addresses. TODO: what provides it.
- **A Postgres server.** We recommend Neon: [ask your coding agent to set it up](/environments#using-neon).
- **An email service** that can send over SMTP, for emails about accounts. TODO: choose one.
- **A Pipecat Cloud public key, and a name for the voice agent.** The API uses both to start agents, so it needs them
  before the agent exists. The guide in `deploy/vendor/pipecat-cloud` covers both.

## 2. Fill in the settings

In `deploy/environments.yaml`, under `dev`, replace the placeholders:

| For | Set |
|---|---|
| `world` | `address`, to sign in to the server over SSH. `url`, starting with `wss://`. `version` |
| `api` | `address` and `version` in the same way. `url`, an HTTPS origin without a trailing slash |
| `api`, in a `settings` section you add | `API_SMTP_HOST`, `API_SMTP_PORT`, `API_SMTP_USER` and `API_EMAIL_FROM` |
| `voice` | The HTTPS start `url`, with the agent's name in it. Leave the rest until you set up the agent |

## 3. Fill in the secrets

1. Run `gb setup --target dev`. It creates `deploy/.env.dev`, makes the secrets it can and lists the rest.
2. Fill in these three:

   | Secret | What it is |
   |---|---|
   | `GB_DB_OWNER_URL` | The Postgres owner's direct address. The Neon guide fills this in for you |
   | `API_SMTP_PASSWORD` | The email service's password |
   | `PIPECAT_CLOUD_API_KEY` | The public key from step 1 |

3. Back the file up in a password manager. It's the only copy.
4. Run `gb env check --target dev`. Until you set up the voice agent, it should warn only that `OPENAI_API_KEY` and
   `DEEPGRAM_API_KEY` aren't filled in. It doesn't connect to anything yet, or notice a placeholder you left in
   step 2.
5. Check the [Docker daemon](/environments#docker-and-other-checkouts), then run `gb db status --target dev`.
   Before the first migration it should report missing databases. If the Neon guide already ran `gb db migrate`,
   expect the migrations to show as `applied`.

## 4. Deploy (preview)

`gb deploy world api --target dev --dry-run` previews the steps. Once deployment works,
`gb deploy world api --target dev` will create the databases and their logins, apply the
[migrations](/deployment/migrations), then start the world server and the API.
Check their health with `gb status --target dev`. The voice agent won't be there yet.

> [!NOTE] TODO
> Where a server gets each part's image from, and how the first world is created on a server.

## Next

Set up the [voice agent](/agents/voice). It's the only one that runs on `dev` and `prod`.
