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
* `up`: Build and start the game and its docs in...
* `down`: Stop the game and its docs.
* `watch`: Run one part from source and restart it...
* `play`: Start a client on this machine, connected...
* `environment`: List the environments and where each part...
* `env`: List the environments and where each part...
* `config`: Show every setting, its value and where...
* `check`: Check an environment is ready: its...
* `status`: Show what is running, its version and its...
* `logs`: Follow the logs of one part, wherever it...
* `plan`: Show what a deploy would do, in order,...
* `deploy`: Deploy one or more parts at the versions...
* `rollback`: Put back the version of one part that ran...
* `dashboard`: Open the live operator dashboard.
* `call`: Send any single admin command or query.
* `account`: Manage player and operator accounts.
* `world`: Create and list game worlds.
* `db`: Migrate, back up, restore or reset the...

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

Build and start the game and its docs in Docker. Name parts to start only those. Only the
docs work today.

**Usage**:

```console
$ gb up [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text, or docs.

**Options**:

* `--help`: Show this message and exit.

## `gb down`

Stop the game and its docs. Data is kept. Only the docs work today.

**Usage**:

```console
$ gb down [OPTIONS]
```

**Options**:

* `--help`: Show this message and exit.

## `gb watch`

Run one part from source and restart it when code changes.

**Usage**:

```console
$ gb watch [OPTIONS] {part}
```

**Arguments**:

* `part <str>`: One of world, api, voice, text.  [required]

**Options**:

* `--help`: Show this message and exit.

## `gb play`

Start a client on this machine, connected to any environment.

**Usage**:

```console
$ gb play [OPTIONS] [client]
```

**Arguments**:

* `client <tui|web>`: Which client.  [default: tui]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb environment`

List the environments and where each part runs. Short form: env. Works today.

**Usage**:

```console
$ gb environment [OPTIONS]
```

**Options**:

* `--help`: Show this message and exit.

## `gb env`

List the environments and where each part runs. Short form: env. Works today.

**Usage**:

```console
$ gb env [OPTIONS]
```

**Options**:

* `--help`: Show this message and exit.

## `gb config`

Show every setting, its value and where the value came from. Works today.

**Usage**:

```console
$ gb config [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text.

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb check`

Check an environment is ready: its settings and secrets. Doesn&#x27;t reach the hosts yet.

**Usage**:

```console
$ gb check [OPTIONS]
```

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

Follow the logs of one part, wherever it runs.

**Usage**:

```console
$ gb logs [OPTIONS] {part}
```

**Arguments**:

* `part <str>`: One of world, api, voice, text.  [required]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb plan`

Show what a deploy would do, in order, without doing it.

**Usage**:

```console
$ gb plan [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text.

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

## `gb deploy`

Deploy one or more parts at the versions in environments.yaml.

**Usage**:

```console
$ gb deploy [OPTIONS] [[PART]...]...
```

**Arguments**:

* `[PART]... <list[str]>`: Any of world, api, voice, text.

**Options**:

* `--all`: Deploy every part.
* `-t, --target NAME`: Environment to act on.  [default: local]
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

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

## `gb dashboard`

Open the live operator dashboard.

**Usage**:

```console
$ gb dashboard [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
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

## `gb account`

Manage player and operator accounts.

**Usage**:

```console
$ gb account [OPTIONS] COMMAND [ARGS]...
```

**Options**:

* `--help`: Show this message and exit.

**Commands**:

* `list`: List accounts.
* `set`: Make an account an admin or a player, ban...

### `gb account list`

List accounts.

**Usage**:

```console
$ gb account list [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb account set`

Make an account an admin or a player, ban or unban it, or sign it out everywhere.

**Usage**:

```console
$ gb account set [OPTIONS] {action} {user}
```

**Arguments**:

* `action <admin|player|banned|unbanned|signed-out>`: What the account should become.  [required]
* `user <str>`: The account ID.  [required]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

## `gb world`

Create and list game worlds.

**Usage**:

```console
$ gb world [OPTIONS] COMMAND [ARGS]...
```

**Options**:

* `--help`: Show this message and exit.

**Commands**:

* `list`: List the worlds on a server.
* `create`: Generate a new world.

### `gb world list`

List the worlds on a server.

**Usage**:

```console
$ gb world list [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb world create`

Generate a new world.

**Usage**:

```console
$ gb world create [OPTIONS] {name}
```

**Arguments**:

* `name <str>`: [required]

**Options**:

* `--seed <int>`: The same seed gives the same map.  [default: 42]
* `--sectors <int range>`: Size of the map.  [default: 5000; x&gt;=1]
* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

## `gb db`

Migrate, back up, restore or reset the databases.

**Usage**:

```console
$ gb db [OPTIONS] COMMAND [ARGS]...
```

**Options**:

* `--help`: Show this message and exit.

**Commands**:

* `migrate`: Apply new migrations.
* `backup`: Save a copy of both databases.
* `restore`: Replace both databases with a backup.
* `reset`: Delete all data and start again.

### `gb db migrate`

Apply new migrations. Deploying the world or API does this too.

**Usage**:

```console
$ gb db migrate [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

### `gb db backup`

Save a copy of both databases.

**Usage**:

```console
$ gb db backup [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--help`: Show this message and exit.

### `gb db restore`

Replace both databases with a backup. Always asks first.

**Usage**:

```console
$ gb db restore [OPTIONS] {backup}
```

**Arguments**:

* `backup <str>`: [required]

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.

### `gb db reset`

Delete all data and start again. Always asks first, and never runs on a protected one.

**Usage**:

```console
$ gb db reset [OPTIONS]
```

**Options**:

* `-t, --target NAME`: Environment to act on.  [default: local]
* `--confirm NAME`: Confirm by naming the target, for scripts.
* `--help`: Show this message and exit.
