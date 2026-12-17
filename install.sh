#!/bin/sh
set -eu

fail() {
    printf 'kettyl installer: %s\n' "$*" >&2
    exit 1
}

python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null ||
    fail 'Python 3.8 or later is required.'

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

# Stage on the destination filesystem so the final rename is atomic.
mkdir -p "$bin_dir"
[ ! -d "$bin_dir/kettyl" ] || fail "$bin_dir/kettyl is a directory."
temp_dir=$(mktemp -d "$bin_dir/.kettyl.XXXXXXXX")
trap 'rm -rf "$temp_dir"' 0
trap 'exit 1' HUP INT TERM
candidate=$temp_dir/kettyl

if [ -n "$source" ]; then
    /usr/bin/install -m 755 "$source" "$candidate"
else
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
    download "$release_url/kettyl" "$candidate" || fail 'could not download kettyl.'
    download "$release_url/SHA256SUMS" "$temp_dir/SHA256SUMS" || fail 'could not download SHA256SUMS.'
    expected=$(awk '$2 == "kettyl" || $2 == "*kettyl" {print $1}' "$temp_dir/SHA256SUMS")
    [ -n "$expected" ] || fail 'SHA256SUMS has no checksum for kettyl.'
    actual=$(checksum < "$candidate")
    [ "${actual%% *}" = "$expected" ] || fail 'SHA-256 checksum mismatch for kettyl.'
    chmod 755 "$candidate"
fi

installed_version=$("$candidate" --version) || fail 'kettyl failed its startup check.'
mv -f "$candidate" "$bin_dir/kettyl"
printf 'Installed %s\n' "$bin_dir/kettyl"
case :${PATH-}: in
    *:"$bin_dir":*) ;;
    *) cat <<'HINT'
To use kettyl by name, add this directory to your PATH:
  export PATH="$HOME/.local/bin:$PATH"
HINT
        ;;
esac
printf '%s\n' "$installed_version"
