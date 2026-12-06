# ADR 0001 — Release ordered patches against pinned upstream tags

Status: Accepted

## Contents

- [Context](#context)
- [Decision](#decision)
- [Consequences](#consequences)

## Context

The changes target a moving upstream. Some TUI changes share code or depend on protocol changes. A release must identify the exact upstream source and preserve patch order.

## Decision

Develop changes in local feature branches. Export each tested release as an ordered patch series against an upstream tag and commit. Keep the series, build instructions, example settings, and verification notes together. Keep account configuration and operational data outside the release repository.

## Consequences

Users can reconstruct the intended source tree from public upstream sources and the release series. A new upstream release requires porting the patches in order, updating the pinned base, and rerunning the applicable checks. A series can group changes that were built and tested together.
