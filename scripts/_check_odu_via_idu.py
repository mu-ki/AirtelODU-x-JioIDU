import paramiko, time

ODU_LL   = "fe80::7249:a2ff:fef6:747e%wan"
ODU_PASS = "AZYODBAF00044376"

idu = paramiko.SSHClient()
idu.set_missing_host_key_policy(paramiko.AutoAddPolicy())
idu.connect('192.168.1.1', username='root', password='Admin@123',
            timeout=8, look_for_keys=False)
print("[+] SSH to IDU OK\n")

cmds = [
    # Check ODU dashboard and CGI
    ("ODU dashboard.html check",
     "wget -q --timeout=5 -O - http://192.168.10.1/dashboard.html 2>&1 | head -c 100"),

    ("ODU CGI status",
     "wget -q --timeout=8 -O - 'http://192.168.10.1/cgi-bin/odu_api.sh?cmd=status' 2>&1"),
]

for label, cmd in cmds:
    print(f"=== {label} ===")
    _, out, _ = idu.exec_command(cmd, timeout=15)
    print(out.read().decode(errors='replace').strip() or "(empty)")
    print()

# SSH into ODU to check internet routing
print("=== ODU routing/internet check (via nc tunnel) ===")
transport = idu.get_transport()
chan = transport.open_session()
chan.exec_command(f"nc {ODU_LL} 22")

class ChanSock:
    def __init__(self, c):
        self.c = c
    def send(self, d):
        self.c.sendall(d); return len(d)
    def recv(self, n):
        while not self.c.recv_ready() and not self.c.closed: time.sleep(0.01)
        return self.c.recv(n)
    def close(self): self.c.close()
    def settimeout(self, t): self.c.settimeout(t)
    def fileno(self): return -1
    @property
    def _closed(self): return self.c.closed

odu = paramiko.SSHClient()
odu.set_missing_host_key_policy(paramiko.AutoAddPolicy())
try:
    odu.connect("odu", username="admin", password=ODU_PASS,
                sock=ChanSock(chan), timeout=10, look_for_keys=False)
    print("[+] SSH to ODU OK")

    for label, cmd in [
        ("ODU route table",    "ip route | head -15"),
        ("ODU iptables masq",  "iptables -t nat -L POSTROUTING -n 2>/dev/null | head -10"),
        ("ODU ping internet",  "ping -c 2 -W 3 8.8.8.8 2>&1 | tail -3"),
        ("Internet via IDU WAN", "# IDU-side check below"),
    ]:
        _, out, _ = odu.exec_command(cmd, timeout=10)
        r = out.read().decode(errors='replace').strip()
        print(f"  {label}: {r}")
    odu.close()
except Exception as e:
    print(f"[-] ODU SSH: {e}")
finally:
    chan.close()

# Check IDU masquerade for new WAN IP
print("\n=== IDU masquerade rules ===")
_, out, _ = idu.exec_command("nft list table inet fw4 | grep -A3 'masq\\|srcnat\\|snat' | head -20", timeout=8)
print(out.read().decode(errors='replace').strip())

# Ping internet via new WAN again
print("\n=== Internet via 192.168.10.100 ===")
_, out, _ = idu.exec_command("ping -c 3 -W 3 8.8.8.8 2>&1 | tail -4", timeout=15)
print(out.read().decode(errors='replace').strip())

idu.close()
