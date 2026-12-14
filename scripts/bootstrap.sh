#!/bin/sh
set -eu
destination=${MKGOST_HOME:-$HOME/mkgost}
if [ -e "$destination" ]; then
    printf 'Каталог уже существует: %s\n' "$destination" >&2
    printf '%s\n' 'Выберите другой MKGOST_HOME.' >&2
    exit 2
fi
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT HUP INT TERM
url=https://codeload.github.com/withoutforget/mkgost
url=$url/zip/refs/heads/main
if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" -o "$temp/mkgost.zip"
elif command -v wget >/dev/null 2>&1; then
    wget -q "$url" -O "$temp/mkgost.zip"
else
    printf '%s\n' 'Нужен curl или wget.' >&2
    exit 2
fi
if ! command -v unzip >/dev/null 2>&1; then
    printf '%s\n' 'Нужен unzip для распаковки архива GitHub.' >&2
    exit 2
fi
unzip -q "$temp/mkgost.zip" -d "$temp"
if [ ! -f "$temp/mkgost-main/scripts/install.sh" ]; then
    printf '%s\n' 'Архив не содержит scripts/install.sh.' >&2
    exit 2
fi
mkdir -p "$(dirname "$destination")"
mv "$temp/mkgost-main" "$destination"
printf 'Распаковано: %s\n' "$destination"
sh "$destination/scripts/install.sh" "$@"
