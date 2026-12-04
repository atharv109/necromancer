# Security

## How package code is isolated

Necromancer downloads and runs code from arbitrary, often abandoned, PyPI packages. That code only ever runs inside throwaway Docker containers (`python:3.13-slim` for 3.13 runs, and a Python 3.8 image for era baselines), never on the host. Each run gets a fresh container and a fresh copy of the package. Containers have memory caps, and the host never imports or executes package code.

Call scripts for the c001 behavior-match study go through a validator: bare calls with literal arguments only: no assertions, comparisons, or file, network or subprocess access.

## Reporting a vulnerability

Please report security issues privately by email to **abm7096@psu.edu**, not in a public issue. Include what you found, how to reproduce it, and its impact. You'll get a reply within a few days.

Container escapes, ways for package code to reach the host, and ways to make a verdict lie are the most important classes of issue.
