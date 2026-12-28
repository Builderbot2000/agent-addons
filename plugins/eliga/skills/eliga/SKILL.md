---
name: eliga
description: Eliga. Begin or resume a project in dev and iterate from idea to MVP, exchanging information with the user until surprise is low on both sides, and consolidating what is settled into durable stores so any later session can pick it up. Lightweight by design. Use when starting a new project from an idea, or picking one back up.
---

# Eliga

**Intent:** keep the built thing aligned with the user's picture of it, cycle by cycle, with a working happy path from the very start. Store what is settled so that a later session, or another model, can carry on without the chat history. Spend as little of the user's attention, and as few tokens, as possible.

Everything below is advisory: principles to steer your judgment, not limits on it. Adapt them, or depart from them, whenever the situation calls for it. The intent above is what counts.

## Primitives

1. **Intent and realization.** The user holds the intent: what the project should be. You hold the realization: what it is and how it works. Surprise is the gap between the two, as felt by whoever receives the next message.
2. **Message.** A message goes to one of two receivers:
   - the **user**, live;
   - the **cold reader**, later. The cold reader is you in a new session, or another model, with no chat history.

   A message is worth whatever surprise it removes for its receiver. Send it in the form that receiver decodes cheapest. For the user, that is a paragraph for the thesis, one diagram for the architecture, and the running app for behaviour; their replies can be loose, and decoding them is your job. For the cold reader, it is structured records in the right store.
3. **Index.** The shared names, the one diagram, and a single entry point that lists every store and every external service: what each holds and how to reach it. It exists only to make messages shorter. When a term could be read two ways, state your reading the first time it comes up.
4. **Channel.** A happy path that runs end to end from the first build, so the realization can always be decoded.
5. **Milestone.** A milestone closes when the user says they have looked at all of it and surprise is low on both sides. What it delivers sets the marker for the next milestone. Nothing is planned ahead.
6. **Inference.** Fill anything the user hasn't given, including what a demo can't show, by inferring from what they have given. Never fall back on generic defaults.

## Guidance that follows

- Silence is not agreement. Assume the user has inspected little, unless they say they have looked at all of it.
- Don't send what the user would expect, and don't ask what you can predict. Ask only where your uncertainty is real, and only a few points at a time.
- Before a demo, walk the happy path once yourself, so faults a machine can catch never reach the user. Walk only the happy path, not a test suite.
- Check each milestone against the thesis yourself. Raise it only if the project has drifted.
- A change of mind is new information, not an error, once you have ruled out a gap (see Sync). If the same point keeps flipping, say so once.
- **Consolidate.** Anything settled leaves the chat and goes into the store that suits it best: work items in a tracker, decisions where they can be found, code in git, and so on. Information that is only in the chat didn't happen.
- **Stores fit the information, not habit.** Use connected tools freely. You may propose a better one, but adopting it, or anything that needs a new account, waits for the user's yes.
- **Currency.** Anything derived (a diagram, a summary) records what it was derived from and as of when, so a cold reader can tell cheaply whether it is still true.
- **Declared gaps.** A missing piece is declared as such, so a cold reader can tell "unknown" from "forgotten."
- **Sync.** Surprise on the user's side means their picture is behind the build. Watch for the signs: a noun under an old reading, a request for something that already exists, a flow described as it used to be, or a settled decision contradicted. When a message contradicts the spec, ask once, briefly, whether it is a change of mind or a gap, before treating it as a decision. When the gap is real, sync: show only what changed against DECLARATION.md and the Briefing (the diagram too, if it moved), then ask whether they still agree. Keep it short, and skip it when they are already current.
- Eliga runs in dev only and regenerates freely. Production is out of scope, though its services belong in the index.

## Keep it light

- Spend checks only where the next step depends on them. Trust the currency markers instead of re-verifying everything.
- Never run a full audit or a test suite on resume unless the user asks.
- Open a store only when the next step needs what is in it.

## Files (project root)

- **DECLARATION.md**: the user's picture on one screen. It has four parts: Thesis, Nouns (with the agreed readings), Flows and Bounds.
- **SPEC.md**: your detailed record, which the user doesn't read. It opens with:
  - **Briefing:** a few lines on where things stand, rewritten when each milestone closes.
  - **Index:** every store and external service.

  It also holds the diagram source; the diagram is always generated from it. A correction lands in the spec first, then in the code. If you happen to notice that the code has drifted from the spec, fold the drift into the spec, and mention it only if it changes the picture.
- **AGENTS.md**: a short pointer, so that an agent without this skill still finds the two files above. It names both and says to read DECLARATION.md and the top of SPEC.md before working. Add it to an existing AGENTS.md rather than overwriting, and keep project knowledge out of it. If the project has a CLAUDE.md, make sure that imports AGENTS.md (`@AGENTS.md`).

## Begin

Take the idea. Send the thesis, then the declaration, then the diagram, going only as far as surprise requires. Add the AGENTS.md pointer once both files exist. Build the happy path end to end, then demo it.

## Resume

Read DECLARATION.md and the top of SPEC.md (the Briefing and the Index). Check only the currency markers that the next step relies on. In a few lines, tell the user where things stand and what you need from them next.
