# Acorn

Great software starts from a tiny seed.

Acorn is an educational, Git-inspired version control system written in Python.

## Install locally

```sh
python3 -m pip install -e ".[dev]"
```

## MVP commands

```sh
acorn plant
acorn add <path>
acorn add .
acorn health
acorn diff
acorn diff --staged
acorn restore <path>
acorn restore --staged <path>
acorn rm <path>
acorn seed -m "First acorn"
acorn forest
acorn forest feature
acorn forest --complete
acorn roots
acorn roots feature --switch
acorn roots main --switch
acorn graft feature
acorn graft --continue
acorn graft feature --no-ff
acorn roots feature --delete
acorn roots feature --delete -F
```

## Development

```sh
python3 -m pytest
```
