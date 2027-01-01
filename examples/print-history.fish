#!/usr/bin/env fish
# Print every new command from the fish history, until Ctrl+C.
#
#     CAT_PRINTER_MAC=AA:BB:CC:DD:EE:FF ./print-history.fish [FILE]
#
# Starts with the current date and ends with "End of session".
#
# Commands that start with a space are not saved by fish, so they are not
# printed either.

set -g file ~/.local/share/fish/fish_history
set -q argv[1]; and set file $argv[1]

set -g printer cat-printer
if not command -q $printer
    set printer (path resolve (status dirname)/../.venv/bin/cat-printer)
end
if not command -q $printer
    echo "cat-printer is not found" >&2
    exit 1
end
if not set -q CAT_PRINTER_MAC
    echo "Set the printer address in CAT_PRINTER_MAC" >&2
    exit 1
end

# In its own session the printing is not interrupted by Ctrl+C: the current
# command is printed to the end first.
function print_text
    setsid --wait $printer text $argv
end

function finish --on-signal INT
    echo
    # With the margin, to tear the paper off
    print_text "=== End of session ==="
    exit
end

function file_state
    stat -c '%i %s %y' $file 2>/dev/null
end

# Print "time command" for the commands entered after $start, one per line.
# The file looks like this, with new lines and backslashes in cmd escaped:
#
#     - cmd: echo hello
#       when: 1700000000
#       paths:
#         - some/file
function entries
    awk -v start=$start '
        /^- cmd: / { cmd = substr($0, 8) }
        /^  when: / && $2 > start { print $2 " " cmd }
    ' $file 2>/dev/null
end

function unescape
    set -l mark \x01
    string replace -a '\\\\' $mark -- $argv[1] |
        string replace -a '\\n' \n |
        string replace -a $mark '\\' |
        string collect
end

# Fish reorders and cleans up the file from time to time, so new commands are
# recognized by their time and text, not by their place in the file.
set -g start (date +%s)
set -g seen
set -g state
print_text --no-margin (date '+%A, %d %B %Y, %H:%M') ""
# print_text --no-margin "****************************"
echo "Waiting for new commands in $file"

while true
    sleep 1
    set -l current (file_state)
    test "$current" = "$state"; and continue
    set state $current
    for entry in (entries)
        contains -- $entry $seen; and continue
        set -a seen $entry
        set -l cmd (unescape (string replace -r '^\d+ ' '' -- $entry))
        echo "> $cmd"
        print_text --no-margin -- '$' $cmd; or echo "Not printed: $cmd" >&2
    end
end
