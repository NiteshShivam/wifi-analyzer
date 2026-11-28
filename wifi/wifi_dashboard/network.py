"""Network layer: talks to the OS and the network. Knows nothing about the database."""
import ipaddress
import platform
import re
import socket
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

MAC_RE = re.compile(r"([0-9a-fA-F]{1,2}(?:[:-][0-9a-fA-F]{1,2}){5})")
IP_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


@dataclass(frozen=True)
class Host:
    """One device seen on the network."""
    mac: str
    ip: str


class NetworkScanner:
    """Finds the devices currently on the local network.

    The monitor only needs two methods from any scanner: scan() and resolve_hostname().
    So you can later write a different scanner (router API, nmap, ...) with the same
    two methods and nothing else has to change.
    """

    def __init__(self, prefix=24, workers=64):
        self.prefix = prefix
        self.workers = workers

    # ---------- public interface ----------

    def scan(self):
        """Return a list of Host for every device that answered."""
        my_ip = self.local_ip()
        network = ipaddress.ip_network(f"{my_ip}/{self.prefix}", strict=False)

        self._ping_sweep(network)
        found = self._read_neighbors()
        found[self._own_mac()] = my_ip  # the OS does not list this machine itself

        return [Host(mac, ip) for mac, ip in found.items() if ipaddress.ip_address(ip) in network]

    def resolve_hostname(self, ip):
        try:
            return socket.gethostbyaddr(ip)[0]
        except (socket.herror, socket.gaierror, OSError):
            return None

    # ---------- helpers ----------

    @staticmethod
    def local_ip():
        """This machine's LAN IP (no traffic is actually sent)."""
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"
        finally:
            s.close()

    @staticmethod
    def normalize_mac(mac):
        parts = re.split(r"[:-]", mac)
        return ":".join(p.zfill(2) for p in parts).lower()

    @staticmethod
    def _own_mac():
        n = uuid.getnode()
        return ":".join(f"{(n >> s) & 0xff:02x}" for s in range(40, -1, -8))

    @staticmethod
    def _ping(ip):
        system = platform.system()
        if system == "Windows":
            cmd = ["ping", "-n", "1", "-w", "700", ip]
        elif system == "Darwin":
            cmd = ["ping", "-c", "1", "-W", "700", ip]
        else:
            cmd = ["ping", "-c", "1", "-W", "1", ip]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

    def _ping_sweep(self, network):
        hosts = [str(h) for h in network.hosts()]
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            list(pool.map(self._ping, hosts))

    def _read_neighbors(self):
        """Return {mac: ip} from the OS neighbor tables (arp on all systems, ip neigh on Linux)."""
        found = {}
        for cmd in (["arp", "-a"], ["ip", "neigh"]):
            try:
                out = subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
            for line in out.splitlines():
                ip_m, mac_m = IP_RE.search(line), MAC_RE.search(line)
                if not ip_m or not mac_m:
                    continue
                mac = self.normalize_mac(mac_m.group(1))
                if mac == "ff:ff:ff:ff:ff:ff" or mac.startswith(("01:00:5e", "33:33")):
                    continue
                found[mac] = ip_m.group(1)
        return found