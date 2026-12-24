# `gb`

Set up, deploy and run Gradient Bang. Commands act on local unless you pass --target.

**Usage**:

```console
$ gb [OPTIONS] COMMAND [ARGS]...
```

**Options**:

* `--help`: Show this message and exit.

**Commands**:

* `setup`: Create an environment&#x27;s secrets file.
* `up`: Build and start the game and its docs, in...
* `down`: Stop the game and its docs.
* `watch`: Preview running one part from source and...
* `play`: Preview starting a client.
* `status`: Show what is running, its version and its...
* `logs`: Follow the logs, wherever the parts run.
* `tui`: Watch an environment live.
* `deploy`: Preview deploying one or more parts at the...
* `rollback`: Put back the version of one part that ran...
* `call`: Send any single admin command or query.
* `env`: List the environments, or look at one.
* `db`: Check, query, migrate, back up, restore or...

## `gb setup`

Create an environment&#x27;s secrets file. Works today.

**Usage**:

```console
$ gb setup [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb up`

Build and start the game and its docs, in the background. Only the docs and the databases
work today.

Name parts to start only those. Parts that already run are left alone, and agents without their
keys are left out.

**Usage**:

```console
$ gb up [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text, or docs.

**Options**:

* `-a, --attach`: Stay here and show the logs. Ctrl+C stops it all.
* `--help`: Show this message and exit.

## `gb down`

Stop the game and its docs. Data is kept. Only the docs and the databases work today.

**Usage**:

```console
$ gb down [OPTIONS]
```

**Options**:

* `--help`: Show this message and exit.

## `gb watch`

Preview running one part from source and restarting it when code changes.

**Usage**:

```console
$ gb watch [OPTIONS] {part}
```

**Arguments**:

* `part <str>`: One of world, api, voice, text.  [required]

**Options**:

* `--help`: Show this message and exit.

## `gb play`

Preview starting a client. Terminal play is local only. Web play can use any target.

**Usage**:

```console
$ gb play [OPTIONS] [client]
```

**Arguments**:

* `client <terminal|web>`: Which client.  [default: terminal]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb status`

Show what is running, its version and its health.

**Usage**:

```console
$ gb status [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb logs`

Follow the logs, wherever the parts run. Only the docs and Postgres work today.

Ctrl+C stops looking, and leaves everything running.

**Usage**:

```console
$ gb logs [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text, docs or postgres.

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb tui`

Watch an environment live. Asks which one unless you pass --target.

**Usage**:

```console
$ gb tui [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to watch.
* `--help`: Show this message and exit.

## `gb deploy`

Preview deploying one or more parts at the versions in environments.yaml.

**Usage**:

```console
$ gb deploy [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text.

**Options**:

* `-t, --target NAME`: Environment to deploy to.  [required]
* `--all`: Deploy every part.
* `--dry-run`: Show what it would do, in order, without doing it.
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

## `gb rollback`

Put back the version of one part that ran before.

**Usage**:

```console
$ gb rollback [OPTIONS] {part}
```

**Arguments**:

* `part <str>`: One of world, api, voice, text.  [required]

**Options**:

* `-t, --target NAME`: Environment to deploy to.  [required]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

## `gb call`

Send any single admin command or query.

**Usage**:

```console
$ gb call [OPTIONS] {name} [[JSON]]
```

**Arguments**:

* `name <str>`: For example admin.server.stats.  [required]
* `[JSON] <str>`: Its input.  [default: {}]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

## `gb env`

List the environments, or look at one. Works today.

**Usage**:

```console
$ gb env [OPTIONS] COMMAND [ARGS]...
```

**Options**:

* `--help`: Show this message and exit.

**Commands**:

* `show`: Show every setting, its value and where...
* `check`: Check an environment is ready: its...

### `gb env show`

Show every setting, its value and where the value came from. Works today.

**Usage**:

```console
$ gb env show [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text.

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb env check`

Check an environment is ready: its settings and secrets. Doesn&#x27;t reach the hosts yet.

An agent without its keys is only a warning, since the rest runs without it.

**Usage**:

```console
$ gb env check [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb db`

Check, query, migrate, back up, restore or reset the databases.

**Usage**:

```console
$ gb db [OPTIONS] COMMAND [ARGS]...
```

**Options**:

* `--help`: Show this message and exit.

**Commands**:

* `status`: Show which migrations each database has...
* `sql`: Run one query that can only read, and show...
* `migrate`: Create missing databases and logins, set...
* `backup`: Save a copy of both databases in backups/...
* `restore`: Save a backup and replace the selected...
* `reset`: Save a backup and reset both databases or...

### `gb db status`

Show which migrations each database has had, and which are waiting. Changes nothing, and
fails if one it has had was edited. Works today.

**Usage**:

```console
$ gb db status [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb db sql`

Run one query that can only read, and show what it finds. Works today.

Only direct password and sign-in token columns are masked. Errors can show secrets.

**Usage**:

```console
$ gb db sql [OPTIONS] {query}
```

**Arguments**:

* `query <str>`: For example &#x27;SELECT * FROM characters&#x27;.  [required]

**Options**:

* `-d, --database <world|api>`: Which one to ask.  [default: world]
* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb db migrate`

Create missing databases and logins, set existing passwords from the secrets file and
apply new migrations. Protected targets save a backup before applying pending SQL.

**Usage**:

```console
$ gb db migrate [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

### `gb db backup`

Save a copy of both databases in backups/ on this machine. It holds players&#x27; personal
details, so look after it. Works today.

**Usage**:

```console
$ gb db backup [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb db restore`

Save a backup and replace the selected databases after confirmation. Restore sets login
passwords from the secrets file. The world comes back in maintenance mode. Works today.

**Usage**:

```console
$ gb db restore [OPTIONS] {backup}
```

**Arguments**:

* `backup <str>`: Its name in backups/, or its folder.  [required]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

### `gb db reset`

Save a backup and reset both databases or just the world. Refuses protected targets.
Otherwise confirm at the prompt or with --confirm. Works today.

**Usage**:

```console
$ gb db reset [OPTIONS] [part]
```

**Arguments**:

* `part <world>`: Only the world, which keeps everyone&#x27;s accounts.

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.
