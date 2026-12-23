# Short names for ./gb-admin. Every option passes straight through, so
# `just deploy voice --target dev` and `./gb-admin deploy voice --target dev` are the same.

set positional-arguments := true

[private]
default:
    @just --list --unsorted

# Create an environment's secrets file
[group('Run it on this machine')]
[no-exit-message]
setup *args:
    @./gb-admin setup "$@"

# Build and start the game in Docker
[group('Run it on this machine')]
[no-exit-message]
up *args:
    @./gb-admin up "$@"

# Stop the game and keep its data
[group('Run it on this machine')]
[no-exit-message]
down *args:
    @./gb-admin down "$@"

# Run one part from source: just watch world
[group('Run it on this machine')]
[no-exit-message]
watch *args:
    @./gb-admin watch "$@"

# Start a client: just play, or just play web --target dev
[group('Run it on this machine')]
[no-exit-message]
play *args:
    @./gb-admin play "$@"

# List the environments and where each part runs
[group('Look at an environment')]
[no-exit-message]
environment *args:
    @./gb-admin environment "$@"

alias env := environment

# Show every setting and where its value came from
[group('Look at an environment')]
[no-exit-message]
config *args:
    @./gb-admin config "$@"

# Check an environment's file, secrets and hosts
[group('Look at an environment')]
[no-exit-message]
doctor *args:
    @./gb-admin doctor "$@"

# Show what is running
[group('Look at an environment')]
[no-exit-message]
status *args:
    @./gb-admin status "$@"

# Follow one part's logs: just logs voice --target dev
[group('Look at an environment')]
[no-exit-message]
logs *args:
    @./gb-admin logs "$@"

# Lint and test what this branch changed: just check, just check voice or just check --all
[group('Change the code')]
[no-exit-message]
check *args:
    @./gb-admin check "$@"

# Regenerate everything that comes from the protocol
[group('Change the code')]
[no-exit-message]
gen *args:
    @./gb-admin gen "$@"

# Say whether the protocol changed, and whether it breaks anyone
[group('Change the code')]
[no-exit-message]
protocol *args:
    @./gb-admin protocol "$@"

# Merge a green pull request
[group('Change the code')]
[no-exit-message]
merge *args:
    @./gb-admin merge "$@"

# Turn the waiting changelog notes into a version
[group('Change the code')]
[no-exit-message]
release *args:
    @./gb-admin release "$@"

# Lock main on GitHub, once for each repository
[group('Change the code')]
[no-exit-message]
lock-main *args:
    @./gb-admin lock-main "$@"

# Show what a deploy would do: just plan --target dev
[group('Deploy')]
[no-exit-message]
plan *args:
    @./gb-admin plan "$@"

# Deploy parts: just deploy voice --target dev
[group('Deploy')]
[no-exit-message]
deploy *args:
    @./gb-admin deploy "$@"

# Put back the previous version: just rollback voice --target dev
[group('Deploy')]
[no-exit-message]
rollback *args:
    @./gb-admin rollback "$@"

# Open the live operator dashboard
[group('Operate the game')]
[no-exit-message]
dashboard *args:
    @./gb-admin dashboard "$@"

# Send one admin command: just call admin.server.stats
[group('Operate the game')]
[no-exit-message]
call *args:
    @./gb-admin call "$@"

# List accounts or change one
[group('Operate the game')]
[no-exit-message]
account *args:
    @./gb-admin account "$@"

# List worlds or create one
[group('Operate the game')]
[no-exit-message]
world *args:
    @./gb-admin world "$@"

# Migrate, back up, restore or reset the databases
[group('Operate the game')]
[no-exit-message]
db *args:
    @./gb-admin db "$@"
