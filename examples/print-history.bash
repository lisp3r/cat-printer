#!/usr/bin/env bash
# Print every new line of the bash history, until Ctrl+C.
# Starts with the current date and ends with "End of session".
#
#     CAT_PRINTER_MAC=AA:BB:CC:DD:EE:FF ./print-history.bash [FILE]
#
# Bash writes the history only on exit. To print commands right after they are
# entered, add this to ~/.bashrc:
#
#     PROMPT_COMMAND+=('history -a')

file=${1:-$HOME/.bash_history}

printer=cat-printer
if ! command -v "$printer" > /dev/null; then
    printer=$(dirname "$(realpath "$0")")/../.venv/bin/cat-printer
fi
if ! command -v "$printer" > /dev/null; then
    echo "cat-printer is not found" >&2
    exit 1
fi
if [[ -z $CAT_PRINTER_MAC ]]; then
    echo "Set the printer address in CAT_PRINTER_MAC" >&2
    exit 1
fi

# In its own session the printing is not interrupted by Ctrl+C: the current
# command is printed to the end first.
print_text() {
    setsid --wait "$printer" text "$@"
}

finish() {
    trap '' INT
    echo
    # With the margin, to tear the paper off
    print_text "End of session"
    exit
}
trap finish INT

file_state() {
    stat -c '%i %s %y' "$file" 2> /dev/null
}

read_history() {
    new=()
    [[ -r $file ]] && mapfile -t new < "$file"
}

# Are the $3 lines of $old from $1 the same as the lines of $new from $2?
same_lines() {
    local i
    for ((i = 0; i < $3; i++)); do
        [[ ${old[$1 + i]} == "${new[$2 + i]}" ]] || return 1
    done
}

# Set $first to the index of the first line of $new that is not in $old.
# Bash sometimes drops the oldest lines and writes the file anew, so the new
# lines are those after the place where the last known lines are found.
find_first_new() {
    local known=${#old[@]} total=${#new[@]} size
    first=$known
    ((total >= known)) && same_lines 0 0 "$known" && return
    size=$((known < 5 ? known : 5))
    for ((first = total; first >= size; first--)); do
        same_lines $((known - size)) $((first - size)) "$size" && return
    done
    # Nothing in common, e.g. the history was cleared: start from here
    first=$total
}

state=$(file_state)
read_history
old=("${new[@]}")

print_text --no-margin "$(date '+%A, %d %B %Y, %H:%M')" ""
echo "Waiting for new lines in $file"

while true; do
    sleep 1
    [[ $(file_state) == "$state" ]] && continue
    sleep 0.2   # let bash finish writing
    state=$(file_state)
    read_history
    find_first_new
    for line in "${new[@]:first}"; do
        # Skip empty lines and timestamps (HISTTIMEFORMAT)
        [[ $line =~ ^([[:space:]]*|#[0-9]+)$ ]] && continue
        printf '> %s\n' "$line"
        print_text --no-margin -- "$line" || printf 'Not printed: %s\n' "$line" >&2
    done
    old=("${new[@]}")
done
