#!/bin/sh
set -eu

case $0 in
    */*) source_dir=${0%/*}/ ;;
    *)   source_dir=./ ;;
esac
case $source_dir in -*) source_dir=./$source_dir ;; esac

bin_dir=${HOME:?HOME must be set}/.local/bin
mkdir -p "$bin_dir"
/usr/bin/install -m 755 "${source_dir}kettyl" "$bin_dir/kettyl"
printf 'Installed %s\n' "$bin_dir/kettyl"
case :${PATH-}: in
    *:"$bin_dir":*) ;;
    *) printf '%s\n' 'To use kettyl by name, add this directory to your PATH:' '  export PATH="$HOME/.local/bin:$PATH"' ;;
esac
