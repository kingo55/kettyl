#!/bin/sh
set -eu

fail() {
    printf 'kettyl installer: %s\n' "$*" >&2
    exit 1
}

bin_dir=${HOME:?HOME must be set}/.local/bin
source=
# Only a named install.sh can have a checkout sibling. Stdin mode has the shell's $0.
case ${0##*/} in
    install.sh)
        case $0 in
            */*) source_dir=${0%/*}/ ;;
            *)   source_dir=./ ;;
        esac
        case $source_dir in -*) source_dir=./$source_dir ;; esac
        if [ -f "${source_dir}kettyl" ]; then source=${source_dir}kettyl; fi
        ;;
esac

if [ -z "$source" ]; then
    if command -v curl >/dev/null 2>&1; then
        download() { curl -fsSL -o "$2" -- "$1"; }
    elif command -v wget >/dev/null 2>&1; then
        download() { wget -q -O "$2" -- "$1"; }
    else
        fail 'curl or wget is required to download a release.'
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        checksum() { sha256sum; }
    elif command -v shasum >/dev/null 2>&1; then
        checksum() { shasum -a 256; }
    else
        fail 'sha256sum or shasum is required to verify the release.'
    fi

    release_url=${KETTYL_RELEASE_URL:-https://github.com/kingo55/kettyl/releases}
    version=${KETTYL_VERSION:-latest}
    case $version in
        latest) release_url=${release_url%/}/latest/download ;;
        *)      release_url=${release_url%/}/download/v${version#v} ;;
    esac
    temp_dir=$(mktemp -d)
    trap 'rm -rf "$temp_dir"' 0
    trap 'exit 1' HUP INT TERM
    source=$temp_dir/kettyl
    download "$release_url/kettyl" "$source" || fail 'could not download kettyl.'
    download "$release_url/SHA256SUMS" "$temp_dir/SHA256SUMS" || fail 'could not download SHA256SUMS.'
    expected=$(awk '$2 == "kettyl" || $2 == "*kettyl" {print $1}' "$temp_dir/SHA256SUMS")
    [ -n "$expected" ] || fail 'SHA256SUMS has no checksum for kettyl.'
    actual=$(checksum < "$source")
    [ "${actual%% *}" = "$expected" ] || fail 'SHA-256 checksum mismatch for kettyl.'
fi

mkdir -p "$bin_dir"
/usr/bin/install -m 755 "$source" "$bin_dir/kettyl"
printf 'Installed %s\n' "$bin_dir/kettyl"
case :${PATH-}: in
    *:"$bin_dir":*) ;;
    *) cat <<'HINT'
To use kettyl by name, add this directory to your PATH:
  export PATH="$HOME/.local/bin:$PATH"
HINT
        ;;
esac
"$bin_dir/kettyl" --version
