# Frostech Network Monitor (FNM)

**English** · [Español](README.es.md)

Discover, inventory and watch the devices on your local network from a Raspberry Pi. Self-hosted, free and open source (MIT).

- 🔍 IPv4 discovery with `arp-scan`, scheduled and on demand
- 🗂️ Inventory: name, category, owner, icon, notes, IP and event history
- 🛡️ Tell FNM which devices you recognise: To review · Recognised · Not recognised
- 🏷️ Automatic identification: host names, DHCP listening, web page, announced services (mDNS/UPnP), model and category; an “Identify” screen with “Find by unplugging”; names from the router (OpenWrt, MikroTik, Fritz!Box, UniFi); merge the duplicates that private MACs create
- 🏠 Optional Home Assistant integration over MQTT (presence trackers and sensors)
- 📈 Dashboard with real metrics, charts, light/dark mode, Spanish/English
- 🔔 Optional Telegram (interactive buttons: it's mine, I don't recognise it, rename, details, ignore) and SMTP e-mail notifications
- 🔒 Mandatory login, no default password, isolated least-privilege scanner
- 🪶 Built for a Raspberry Pi 3B (1 GB): no Node.js on the Pi, no CDNs. Also runs as a Docker container on NAS boxes and Linux servers ([guide](docs/11-docker.md), Spanish)

> **FNM is not an IDS, firewall or NAC.** It never blocks or kicks devices. Marking a device “not recognised” is a note, not access control. Read [the limitations](docs/09-limitaciones.md).

> 📘 **First time?** Follow the [step-by-step manual](MANUAL.md) (Spanish): written for anyone, no technical knowledge needed.

## Requirements
- Raspberry Pi 3B or newer (4 and 5 supported) running **Raspberry Pi OS** Bookworm or later, preferably 64-bit. 32-bit also works on a Pi 2 or newer, with the one-command installer
- **Wired Ethernet** connection to the network you want to watch
- 16 GB+ microSD card

## Install
### Easiest: the microSD image
1. Download `fnm-X.Y.Z-raspios-lite-arm64.img.xz` from the [latest release](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest). It is the official Raspberry Pi OS Lite 64-bit with FNM already installed.
2. In [Raspberry Pi Imager](https://www.raspberrypi.com/software/) choose **Use custom**, pick that file and, when asked, edit the settings: host name (e.g. `fnm`), user and password, **enable SSH**.
3. Put the card in the Pi, plug in the **network cable** and power it on. After a couple of minutes open `http://fnm.local:6767`.
4. Enter the one-time **setup code** to create your account: `sudo fnmctl setup-code` over SSH, on the Pi's login screen if a monitor is connected, or in `FNM-SETUP.txt` on the card's `bootfs` partition. Every card makes its own.

Guide: [docs/16-imagen-microsd.md](docs/16-imagen-microsd.md) (Spanish).

### On a Raspberry Pi OS / Debian / Ubuntu you already have: one command
Connect to the machine (for example `ssh user@raspberrypi.local`) and paste:
```bash
curl -fsSL https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/get.sh | sudo bash
```
It downloads the `.deb` package of the latest release, checks its signature, installs it and shows the address (`http://…:6767`) and the one-time setup code. Running it again updates FNM.

You can also download the `.deb` for your machine (arm64 or amd64) from the [latest release](https://github.com/FrostechGomez/frostech-network-monitor/releases/latest) and run `sudo apt install ./frostech-network-monitor_X.Y.Z_arm64.deb`.
`fnm-update` updates it too; remove it with `sudo apt remove frostech-network-monitor` (`purge` also deletes the data). See [docs/15-paquete-deb.md](docs/15-paquete-deb.md) (Spanish).

### From source
```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/FrostechGomez/frostech-network-monitor.git
cd frostech-network-monitor && sudo ./install.sh
```
Open the URL printed at the end (e.g. `http://192.168.1.50:6767`) and enter the one-time **setup code** to create your account. Lost it? `sudo fnmctl setup-code`.

### With Docker (NAS or Linux server)
```bash
mkdir fnm && cd fnm
curl -fsSLO https://raw.githubusercontent.com/FrostechGomez/frostech-network-monitor/main/docker-compose.yml
docker compose up -d
docker compose exec fnm fnmctl setup-code
```
Needs Linux and host networking (ARP and DHCP broadcasts do not cross Docker's bridge), so not Docker Desktop on macOS/Windows except in simulation mode. Only `NET_RAW` is granted; data lives in `./fnm-data`. See the [Docker guide](docs/11-docker.md).

### HTTPS
The web UI is plain HTTP on your LAN by default. To encrypt it, put Caddy (or another reverse proxy) in front with HTTPS, using its own CA or your domain with Let's Encrypt, without opening router ports: see [docs/14-https.md](docs/14-https.md) (Spanish).

## Update · Backup · Uninstall
```bash
sudo fnm-update                          # latest release; checks its signature, backs up first, keeps config and data
sudo fnm-update --check                  # only say whether there is a newer one
sudo fnmctl backup [--include-secrets]   # → /var/lib/fnm/backups/
sudo fnmctl restore path/to/backup.tar.gz
sudo ./uninstall.sh [--purge]            # with the .deb: sudo apt remove|purge frostech-network-monitor
```
Coming from 0.5.0 or older? `fnm-update` arrived in 0.6.0, so that one time run `git pull && sudo ./update.sh` inside the FNM folder.

Releases are signed with FNM's release key and `fnm-update` refuses any file that differs from the signed ones: see [docs/13-releases.md](docs/13-releases.md) (Spanish). Releases before 0.7.0 are unsigned and need `--allow-unsigned`.

A backup is also made every day at 03:15 in `/var/backups/fnm` (the 14 newest are kept). A NAS can copy them every night with a read-only SSH key: see [docs/12-respaldos.md](docs/12-respaldos.md) (Spanish).

## Architecture
Four systemd services sharing a SQLite database (WAL):
- **fnm-scanner** — user `fnm-scan`, only `CAP_NET_RAW`, no IP networking allowed (`IPAddressDeny=any`), cannot read secrets. Runs `arp-scan`, presence logic, retention.
- **fnm-names** — user `fnm-scan`, zero capabilities, IP limited to private ranges/link-local/loopback/multicast. Discovers host names over mDNS, NetBIOS, reverse DNS and (if the Pi is your DHCP server) the lease file, plus the services a device announces (DNS-SD) and what it says it is (SSDP/UPnP), to fill in model and category automatically. Never delays a scan.
- **fnm-dhcp** — user `fnm-scan`, only `CAP_NET_RAW`, no IP networking. Listens (never sends) for the DHCP broadcast each device makes when it joins, to learn the name it gives itself and its kind of system (Android, Windows, Apple…), even with a private MAC.
- **fnm-web** — user `fnm`, zero capabilities. FastAPI + prebuilt Vue UI, notifications, Telegram long polling (no inbound ports) and, if you turn it on, Home Assistant over MQTT (discovery, a presence `device_tracker` per recognised device).

See [technical design](docs/03-diseno-tecnico.md), [API](docs/04-api.md), [security model](docs/05-seguridad.md) and [performance methodology](docs/10-rendimiento.md) (docs in Spanish). Measure your own Pi with `sudo fnmctl bench`. FNM ships its own IEEE vendor database; refresh it any time with `sudo fnmctl oui update`.

## Development
```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
FNM_DATA_DIR=.dev-data .venv/bin/fnmctl dev --history-days 7   # simulated network on :6767
cd frontend && npm install && npm run build                    # rebuilds fnm/web/static
```
Simulation data is **fictitious** (documentation IPs `192.0.2.0/24`, `[SIM]` vendors) and the UI shows a permanent banner.

## License
MIT © Frostech — see [LICENSE](LICENSE).
