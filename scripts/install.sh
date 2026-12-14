#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
unattended=0
path_choice=ask
example_choice=ask
example_path=$PWD/hello-world
while [ "$#" -gt 0 ]; do
    case "$1" in
        --yes) unattended=1 ;;
        --path) path_choice=yes ;;
        --no-path) path_choice=no ;;
        --no-example) example_choice=no ;;
        --example)
            [ "$#" -ge 2 ] || {
                printf '%s\n' 'После --example нужен путь.' >&2
                exit 2
            }
            shift
            example_path=$1
            example_choice=yes
            ;;
        --help)
            printf '%s\n' 'Установка mkgost:' \
              '  --yes          без интерактивных вопросов' \
              '  --path         добавить команду в PATH' \
              '  --no-path      не изменять PATH' \
              '  --example DIR  создать учебный проект' \
              '  --no-example   не создавать проект'
            exit 0
            ;;
        *) printf 'Неизвестный параметр: %s\n' "$1" >&2; exit 2 ;;
    esac
    shift
done
ask() {
    [ "$unattended" -eq 0 ] || return 1
    printf '%s [д/Н]: ' "$1"
    if [ -t 0 ]; then
        read -r answer
    elif ( : </dev/tty ) 2>/dev/null; then
        read -r answer </dev/tty
    else
        printf '\n%s\n' 'Нет терминала: используйте --yes.' >&2
        exit 2
    fi
    case "$answer" in д|Д|да|Да|y|Y|yes) return 0 ;; esac
    return 1
}
if [ ! -f "$base/src/main.py" ]; then
    printf '%s\n' 'Не найден src/main.py рядом с установщиком.' >&2
    exit 2
fi
if [ -e "$base/.venv" ]; then
    python=$base/.venv/bin/python
    if [ ! -x "$python" ] || ! "$python" -c \
      'import sys; sys.exit(sys.version_info < (3, 13))'; then
        printf '%s\n' 'Существующая .venv несовместима.' >&2
        printf '%s\n' 'Перенесите её и повторите установку.' >&2
        exit 2
    fi
else
    python=
    for candidate in python3.13 python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 && \
          "$candidate" -c \
          'import sys; sys.exit(sys.version_info < (3, 13))'; then
            python=$(command -v "$candidate")
            break
        fi
    done
    if [ -z "$python" ] && command -v uv >/dev/null 2>&1; then
        printf '%s\n' 'Выбираем Python 3.13 через uv.'
        if ! python=$(uv python find --system 3.13 2>/dev/null); then
            printf '%s\n' 'uv загрузит Python 3.13.'
            uv python install 3.13
            python=$(uv python find --system 3.13)
        fi
    fi
    if [ -z "$python" ]; then
        printf '%s\n' 'Установите Python 3.13+ с модулем venv.' >&2
        printf '%s\n' 'Или установите uv: https://docs.astral.sh/uv/'
        exit 2
    fi
    printf 'Создаём venv: %s\n' "$base/.venv"
    "$python" -m venv --without-pip "$base/.venv"
fi
chmod +x "$base/scripts/mkgost"
if [ "$path_choice" = ask ]; then
    if ask 'Добавить команду mkgost в PATH?'; then
        path_choice=yes
    else
        path_choice=no
    fi
fi
if [ "$path_choice" = yes ]; then
    bin=$HOME/.local/bin
    mkdir -p "$bin"
    target=$bin/mkgost
    if [ -e "$target" ] || [ -L "$target" ]; then
        if [ ! -L "$target" ] || \
          [ "$(readlink "$target")" != "$base/scripts/mkgost" ]; then
            printf 'Команда уже существует: %s\n' "$target" >&2
            exit 2
        fi
    else
        ln -s "$base/scripts/mkgost" "$target"
    fi
    case ${SHELL:-} in
        */zsh) startup=$HOME/.zshrc ;;
        */bash) startup=$HOME/.bashrc ;;
        *) startup=$HOME/.profile ;;
    esac
    path_line='export PATH="$HOME/.local/bin:$PATH"'
    if ! [ -f "$startup" ] || \
      ! grep -Fxq "$path_line" "$startup"; then
        printf '\n%s\n' "$path_line" >>"$startup"
    fi
    printf 'PATH настроен в %s. Новый терминал применит его.\n' \
      "$startup"
fi
if [ "$example_choice" = ask ]; then
    if ask 'Создать учебный проект hello-world здесь?'; then
        example_choice=yes
    else
        example_choice=no
    fi
fi
if [ "$example_choice" = yes ]; then
    "$base/scripts/mkgost" init "$example_path"
fi
printf '\n%s\n' 'mkgost установлен. Проверка внешних движков:'
if ! "$base/scripts/mkgost" doctor; then
    printf '%s\n' 'venv готова; движки ставятся отдельно.'
fi
printf 'Запуск без PATH: "%s/scripts/mkgost" --help\n' "$base"
