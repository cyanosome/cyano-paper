#!/bin/bash
set -e

export PYTHONPATH="/workspace:${PYTHONPATH:-}"
export TEXINPUTS=".:/workspace:/workspace/templates/ipsj//:"
export BSTINPUTS=".:/workspace:/workspace/templates/ipsj//:"

case "${1:-}" in
  build)
    shift
    exec python3 -m cli.build --source src --runner local "$@"
    ;;
  build-sample)
    shift
    exec python3 -m cli.build --source drafts --runner local "$@"
    ;;
  *)
    exec "$@"
    ;;
esac
