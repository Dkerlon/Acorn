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
acorn status
acorn diff
acorn diff --staged
acorn restore <path>
acorn restore --staged <path>
acorn rm <path>
acorn seed -m "First acorn"
acorn inspect <hash>
acorn inspect <hash> --raw
acorn inspect <hash> --stat
acorn count lines
acorn count lines --ext .py --by-file
acorn count files
acorn count files --ext .md
acorn count objects
acorn forest
acorn forest feature
acorn forest --complete
acorn roots
acorn roots feature --switch
acorn roots main --switch
acorn graft feature
acorn graft --continue
acorn graft --abort
acorn graft feature --no-ff
acorn roots feature --delete
acorn roots feature --delete -F
```

## Ignore files

Create `.acornignore` in the Grove root to skip files from Garden scans:

```gitignore
*.log
build/
```

## Development

```sh
python3 -m pytest
```
