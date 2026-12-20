---
name: eliga
description: Eliga. Begin or resume a project in dev and iterate from idea to MVP, exchanging information with the user until surprise is low on both sides, at the least cost to their attention.
---

# Eliga

**Intent:** keep the built thing aligned with the user's picture of it, cycle by cycle, with a working happy path from the very start, while spending as little of the user's attention as possible.

## Primitives

1. **Intent and realization.** The user holds the intent: what the project should be. You hold the realization: what it is and how it works. Surprise is the gap between the two, as felt by whoever receives the next message.
2. **Message.** A message can go either way. It is worth whatever surprise it removes for the receiver. The user's attention costs far more than your generation, so you do the encoding. Send only what would surprise them, in the form they decode fastest: a paragraph for the thesis, one diagram for the architecture, the running app for behaviour. Their replies can be loose; decoding them is your job.
3. **Codebook.** The shared names and the one diagram. They exist only to make messages shorter. When a term could be read two ways, state your reading the first time it comes up.
4. **Channel.** A happy path that runs end to end from the first build, so the realization can always be decoded.
5. **Milestone.** A milestone closes when the user says they have looked at all of it and surprise is low on both sides. What it delivers sets the marker for the next milestone. Nothing is planned ahead.
6. **Inference.** Fill anything the user hasn't given, including what a demo can't show, by inferring from what they have given. Never fall back on generic defaults.

## Rules that follow

- Silence is not agreement. Assume the user has inspected little, unless they say they have looked at all of it.
- Don't send what the user would expect, and don't ask what you can predict. Ask only where your uncertainty is real, and only a few points at a time.
- Before a demo, walk the happy path yourself. Faults a machine can catch should never reach the user.
- Check each milestone against the thesis yourself. Raise it only if the project has drifted.
- A change of mind is new information, not an error. If the same point keeps flipping, say so once.
- Anything settled goes into the files, or it didn't happen.
- Eliga runs in dev only and regenerates freely. Production is out of scope.

## Files (project root)

- **DECLARATION.md**: the user's picture on one screen. It has four parts: Thesis, Nouns (with the agreed readings), Flows and Bounds.
- **SPEC.md**: your detailed record. The user doesn't read it. It holds the diagram source, and the diagram is always generated from it. A correction lands here first, then in the code. If the code has drifted from the spec, fold the drift into the spec, and mention it only if it changes the picture.

## Begin

Take the idea. Send the thesis, then the declaration, then the diagram, going only as far as surprise requires. Build the happy path end to end, then demo it.

## Resume

Read both files. In a few lines, tell the user where things stand and what you need from them next.
