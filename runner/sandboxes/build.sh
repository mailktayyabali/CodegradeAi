#!/bin/sh
# Build all prebuilt ephemeral language runtime images used by the isolated runner.
set -eu

DIR="$(cd "$(dirname "$0")" && pwd)"

docker build -t codegrade-lang-python:latest     -f "$DIR/python/Dockerfile"     "$DIR"
docker build -t codegrade-lang-cpp:latest        -f "$DIR/cpp/Dockerfile"        "$DIR"
docker build -t codegrade-lang-java:latest       -f "$DIR/java/Dockerfile"       "$DIR"
docker build -t codegrade-lang-javascript:latest -f "$DIR/javascript/Dockerfile" "$DIR"
