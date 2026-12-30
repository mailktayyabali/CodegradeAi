#!/bin/sh
# Minimal immutable bootstrap executed inside ephemeral sandbox containers.
# Receives:
#   $1 = language key (python | c | cpp | java | javascript)
#   $2 = compile marker nonce (emitted on stdout right before student code runs)
#   $3 = compile timeout in seconds (0 for interpreted languages)
#   $4 = max JVM heap MB (used only for java)
#
# Stdin protocol (zero host bind mounts, zero VOLUMES on docker-socket-proxy,
# proxy/HAProxy-safe because exact byte counts avoid relying on TCP half-close EOF):
#   Line 1: <source_byte_len>
#   Next <source_byte_len> bytes: student source code
#   Next line: <stdin_byte_len>
#   Next <stdin_byte_len> bytes: single test case stdin
set -eu

LANG_KEY="$1"
MARKER="$2"
COMPILE_TIMEOUT="$3"
JAVA_HEAP_MB="${4:-256}"

read_exact_bytes() {
    TARGET="$1"
    BYTE_LEN="$2"
    : > "$TARGET"
    FULL_BLOCKS=$((BYTE_LEN / 1024))
    REM_BYTES=$((BYTE_LEN % 1024))
    if [ "$FULL_BLOCKS" -gt 0 ]; then
        dd iflag=fullblock bs=1024 count="$FULL_BLOCKS" 2>/dev/null >> "$TARGET"
    fi
    if [ "$REM_BYTES" -gt 0 ]; then
        dd iflag=fullblock bs=1 count="$REM_BYTES" 2>/dev/null >> "$TARGET"
    fi
}

# POSIX read consumes only up to '\n' on pipes.
IFS= read -r SRC_LEN
case "$SRC_LEN" in
    ''|*[!0-9]*) exit 125 ;;
esac

case "$LANG_KEY" in
    python)     SRC_FILE="/workspace/main.py" ;;
    c)          SRC_FILE="/workspace/main.c" ;;
    cpp)        SRC_FILE="/workspace/main.cpp" ;;
    java)       SRC_FILE="/workspace/Main.java" ;;
    javascript) SRC_FILE="/workspace/main.js" ;;
    *)          exit 125 ;;
esac

read_exact_bytes "$SRC_FILE" "$SRC_LEN"

IFS= read -r IN_LEN
case "$IN_LEN" in
    ''|*[!0-9]*) exit 125 ;;
esac

# Buffer exact test stdin bytes, bind to fd 3, and unlink immediately.
read_exact_bytes /workspace/.cg_in "$IN_LEN"
exec 3< /workspace/.cg_in
rm -f /workspace/.cg_in

# Compile step (if applicable) with dedicated deadline and fd 3 closed.
case "$LANG_KEY" in
    c)
        timeout -k 2 "$COMPILE_TIMEOUT" gcc -O2 -std=c11 -pipe "$SRC_FILE" -o /workspace/a.out -lm 3<&-
        ;;
    cpp)
        timeout -k 2 "$COMPILE_TIMEOUT" g++ -O2 -std=c++20 -pipe "$SRC_FILE" -o /workspace/a.out 3<&-
        ;;
    java)
        timeout -k 2 "$COMPILE_TIMEOUT" javac -encoding UTF-8 -d /workspace "$SRC_FILE" 3<&-
        ;;
esac

# Notify runner that compilation succeeded and student execution is starting.
printf '\n%s\n' "$MARKER"

# Exec student program directly (no shell wrapper left alive) with fd 3 as stdin.
case "$LANG_KEY" in
    python)
        exec python3 -I -B "$SRC_FILE" <&3 3<&-
        ;;
    c|cpp)
        exec /workspace/a.out <&3 3<&-
        ;;
    java)
        exec java "-Xmx${JAVA_HEAP_MB}m" -XX:+UseSerialGC -cp /workspace Main <&3 3<&-
        ;;
    javascript)
        exec node --no-warnings "$SRC_FILE" <&3 3<&-
        ;;
esac
