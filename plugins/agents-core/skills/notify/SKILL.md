---
name: notify
description: "Turn owner notifications on or off for the current chat: run stops that need the owner (WAITING, BLOCKED, HANDOFF) and a finished run reach the owner's notify command, such as a phone push. Use when the user asks to be notified, pinged or told when this chat finishes or needs them, asks to stop notifications for this chat, or asks whether this chat notifies."
argument-hint: "on | off | status (default: on)"
metadata:
  pack: core
---

# Notify

## Purpose

Owner notices are per chat and off by default: a chat sends them only after `at notify on` runs in it. The
supervisor's notices are not per chat and are always sent. This skill switches the current chat.

## Process

1. Pick the verb from the argument or the request: `on` (the default: "notify me", "ping me when done"),
   `off` ("stop notifying me"), or `status` ("will I be notified?").
2. Run `at notify <verb>` in this chat's shell. It keys the switch by this chat's session id, so a subagent
   cannot switch it for the main chat: run it yourself, never through a worker.
3. Act on its output:
   - `owner notices in this chat: on`, and no further line: tell the user in one line.
   - `no notify command is set`: notices go nowhere. Tell the user to set one: a paired Moshi is found by
     `at update`; any command that takes the title as its last argument and the body on stdin works:
     `git config --global agents.notifyCommand '<command>'`.
   - Exit 3, no session id: this harness does not expose one. Tell the user that only
     `git config agents.notifyChats all` (every chat notifies) works here.
4. With `on`, offer one test only when the user asks: `echo "test" | at notify "notify test"`. A test with no
   `--session` is always sent.

Done when `at notify status` prints the state the user asked for, and the user has seen that line.

## Settings

| Setting | Effect |
|---|---|
| `at notify on` / `off` in a chat | That chat sends, or stops sending, its run notices. |
| `git config agents.notifyChats all` (or `AGENTS_NOTIFY_CHATS=all`) | Every chat sends; `off` has no effect. Unset is `opt-in`. |
| `git config agents.notifyCommand '<command>'` (or `AGENTS_NOTIFY_CMD`) | Where notices go. `at bootstrap` and `at update` set it to a paired Moshi when none is set. |
