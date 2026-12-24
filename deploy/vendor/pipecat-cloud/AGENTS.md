# Pipecat Cloud

Runs the voice agent on `dev` and `prod`, one agent for each session. Read `../AGENTS.md` first.

**Stub.** These steps are the plan. Nobody has run them yet, so correct them as you go.

## What `gb` expects

- `host: pipecat-cloud` for `voice` in `deploy/environments.yaml`, with the `version` to run.
- `url` for `voice`: `https://api.pipecat.daily.co/v1/public/<agent name>/start`. The API calls it to start an agent.
- `PIPECAT_CLOUD_API_KEY` in `deploy/.env.<name>`: a **public** key, which starts agents. It's still a secret, because
  anyone who has it can start agents at the user's cost. Never use a private key here: it can manage the whole
  organization.

`gb deploy` will send the agent its settings and secrets. Never upload `deploy/.env.<name>` with
`pipecat cloud secrets set --file`: it holds every part's secrets, including the database owner's address.

## Set up an environment

1. Ask the user to run `pipecat cloud auth login`. In the dashboard, they also need an organization with billing set up.
2. Check which organization is selected with `pipecat cloud organizations list`. If it's the wrong one, ask the user to
   run `pipecat cloud organizations select`.
3. Agree the agent's name with the user. `url` already suggests one, but names are unique across all regions, so it may
   be taken. Put the name you agree in `url`.
4. Run `gb setup --target <name>`, which leaves `PIPECAT_CLOUD_API_KEY` empty.
5. Ask the user to create a public key in the dashboard and paste it into `deploy/.env.<name>` themselves. Don't run
   `pipecat cloud organizations keys`, because it prints keys in full.
6. Run `gb env check --target <name>`. It fails until every other secret is filled in too, apart from
   the agents' keys, which it only warns about. It can't connect yet.

Daily needs no key of its own: Pipecat Cloud comes with one.

## TODO

- Where the agent's image is kept, and how Pipecat Cloud is allowed to pull it.
- Which region to use. The nearest to the world server is likely best. The agent's secrets must be in the same one.
- How many agents to keep warm, which costs money.
- Changing only a setting or secret doesn't reach running agents without `pipecat cloud deploy --force`. `gb deploy` has
  to allow for that.
