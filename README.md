# HomePod Climate

Track HomePod temperature and relative humidity on a Mac. A Python logger runs a shortcut every five minutes, saves readings in SQLite and serves interactive charts locally.

![HomePod Climate dashboard showing temperature and relative humidity over 24 hours](docs/dashboard.png)

## Quick start

1. Check that your HomePod shows both readings in Apple Home on your Mac. The logger requires `/usr/bin/python3` and `/usr/bin/shortcuts`.
2. In Shortcuts, create **HomePod Climate**. Add two **Get State** actions for the same HomePod. Select **Current Temperature**, then **Current Relative Humidity**.

   ![Shortcuts workflow showing the temperature and humidity actions followed by Stop and Output with each result on its own line](docs/shortcut.png)

3. Add **Stop and Output**. Insert the first result, a line break and the second result using the variable picker. Run `shortcuts run "HomePod Climate" | cat` and confirm you get two values on separate lines.
4. From the repository directory, run `./install.command`. This installs a per-user LaunchAgent and starts the logger. The [setup guide](http://127.0.0.1:18764/#setup) shows the shortcut layout.

Create the shortcut with your own sensors. Exported shortcuts can include Apple Home identifiers and are excluded from this repository.

## Dashboard

[Open the dashboard](http://127.0.0.1:18764/) on the Mac running the logger. Hover or tap a chart to compare both readings. CSV exports contain the selected range in UTC. Charts show local time.

The existing **HomePod Climate** shortcut reads temperature and relative humidity. Its final Stop and Output action returns those two variables on separate lines, in that order. To check it manually, run `shortcuts run "HomePod Climate" | cat`. A unitless temperature is interpreted as °C. Humidity is in percent.

The user LaunchAgent samples at startup and every five minutes while logged in and awake. Failed checks leave gaps. The dashboard refreshes every 30 seconds. There is no historical backfill. Readings are timestamped at collection, and Apple Home may return cached sensor values.

## Architecture

The Mac collects readings even when the browser is closed. Opening or refreshing the dashboard reads the saved history without running the shortcut again.

```mermaid
flowchart TD
    pod["HomePod sensors"] --> home["Apple Home"]
    home -->|Temperature and humidity| shortcut["HomePod Climate shortcut"]
    agent["macOS LaunchAgent"] -.-> service

    subgraph service["Python service · climate.py"]
        collector["Collector"] -->|Timestamped readings| db[("SQLite history")]
        collector -->|Last check and error| api["Local HTTP API"]
        db -->|Selected time range| api
    end

    collector -.->|Runs every 5 minutes| shortcut
    shortcut -->|Two lines of text| collector
    api -->|JSON response| dashboard["Browser dashboard"]
    dashboard -->|Download selected range| csv["CSV file"]
```

The LaunchAgent starts and supervises the Python service. The dashboard polls `/api/readings` every 30 seconds. A failed sensor read updates the status and leaves a gap in the history.

## Read the local API

```sh
curl -fsS 'http://127.0.0.1:18764/api/readings?hours=24'
```

The hours parameter accepts 1–8784. Each entry in rows is [Unix seconds, temperature °C, relative humidity %]. The latest field includes the newest saved reading even outside that window. The checked and error fields describe the most recent attempt.

The unauthenticated API listens only on loopback. Other software and users on this Mac can access it. The SQLite file is kept at `~/Library/Application Support/HomePod Climate/history.sqlite3` without automatic expiry. Back up this file before moving Macs.

## Manage the logger

Stop and keep the history and shortcut.

```sh
launchctl bootout "gui/$UID/local.homepod.climate"
```

Resume manually or log back in.

```sh
launchctl bootstrap "gui/$UID" "$HOME/Library/LaunchAgents/local.homepod.climate.plist"
```

For a permanent stop, also move `~/Library/LaunchAgents/local.homepod.climate.plist` out of LaunchAgents. Run install.command from this folder to reinstall the source files and reload the service. It requires /usr/bin/python3 and leaves stored readings in place.

## License

The project code and original documentation are licensed under the [MIT License](LICENSE).

The [Apple HomePod product image](https://www.apple.com/shop/buy-homepod/homepod/white) embedded in the dashboard and shown in the screenshot is excluded from this license.
