#!/bin/zsh
set -eu
cd "${0:A:h}"
base="$HOME/Library/Application Support/HomePod Climate"
label=local.homepod.climate
agent="$HOME/Library/LaunchAgents/$label.plist"
mkdir -p "$base" "$HOME/Library/LaunchAgents"
chmod 700 "$base"
cp climate.py index.html "$base/"
/usr/bin/python3 - "$base" "$agent" "$label" <<'PY'
import plistlib,sys
base,path,label=sys.argv[1:]
with open(path,'wb') as f:
    plistlib.dump(dict(Label=label,ProgramArguments=['/usr/bin/python3',base+'/climate.py'],RunAtLoad=True,KeepAlive=True,ThrottleInterval=60,StandardErrorPath=base+'/error.log'),f)
PY
launchctl bootout "gui/$UID/$label" 2>/dev/null || true
launchctl bootstrap "gui/$UID" "$agent"
