# Wifi Dashboard

Shows every device on your home network, whether it is online right now, and a log of when devices joined or left. Works on Windows, Mac and Linux.

## Run it

```
pip install -r requirements.txt
python app.py
```

Open http://localhost:5000 (or `http://<your-computer-ip>:5000` from your phone on the same wifi).

Run the tests (no wifi needed): `python -m unittest test_monitor -v`

## Project layout

```
wifi_dashboard/
├── database.py      Database      only place with SQL
├── network.py       NetworkScanner  only place that talks to the network / OS
├── monitor.py       DeviceMonitor   the logic: new / joined / left, plus event listeners
├── traffic.py       TrafficMonitor  upload/download speed of THIS computer (uses psutil)
├── app.py           create_app()    Flask routes + main() that wires everything together
├── static/index.html                the dashboard page (HTML + CSS + JS, incl. the chart)
├── test_monitor.py                  tests using a fake scanner
└── test_traffic.py                  tests using fake byte counters
```

## How it flows

```
app.py main()
  builds Database, NetworkScanner, DeviceMonitor
  monitor.start() ──► background thread, every 30s:
                        scanner.scan()          who is on the network now?
                        db.get_device_map()     who did we know about?
                        compare ──► db.add_device / mark_seen / mark_offline
                                ──► emit Event ──► saved + sent to listeners
  Flask serves static/index.html and /api/* (reads from the Database)
```

The scanner and the web page never talk to each other. The database sits in the middle.

## Order to write it in (bottom up, test each step)

1. `network.py`: print `NetworkScanner().scan()` and check your devices appear
2. `database.py`: create it, add a device by hand, read it back
3. `monitor.py`: `scan_once()` is the brain; test it with `test_monitor.py`
4. `app.py`: the API routes; check `http://localhost:5000/api/devices`
5. `static/index.html`: the page, last, because it only shows what the API returns

## Extending it

Each layer has one job, so new features go in one place:

- **Alerts (email, Telegram, sound):** write a function that takes an `Event` and call `monitor.on_event(your_function)` in `app.py`. Nothing else changes.
- **A different way to find devices (router API, nmap):** write a class with `scan()` and `resolve_hostname()` and pass it to `DeviceMonitor` instead of `NetworkScanner`.
- **A different database (PostgreSQL):** replace `database.py` with a class that has the same methods.
- **New page or API route:** add it inside `create_app()`.

## Data transfer chart

`TrafficMonitor` reads the operating system's byte counters every 2 seconds. Speed is the bytes
added since the last reading divided by the seconds that passed. The page draws the last 10
minutes from `/api/traffic`.

- It measures **this computer only**, not other devices. Wifi traffic is not visible to other
  machines, so per-device usage has to come from your router (its traffic page, SNMP or API).
- Loopback is ignored, so the dashboard's own page loads are not counted.
- On Linux with Docker or VMs, virtual network adapters can add to the numbers.

## Good to know

- A device must miss 2 scans in a row before it counts as offline (`offline_after_misses` in `DeviceMonitor`).
- Phones with a private/randomised wifi address can show up as a new device after reconnecting.
- Only scan networks you own or have permission to scan.
- Anyone on your wifi can open the dashboard. To keep it to this computer only, change `host="0.0.0.0"` to `host="127.0.0.1"` in `app.py`.