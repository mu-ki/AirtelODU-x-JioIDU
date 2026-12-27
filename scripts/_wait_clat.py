import paramiko, time
idu = paramiko.SSHClient(); idu.set_missing_host_key_policy(paramiko.AutoAddPolicy())
idu.connect('192.168.1.1', username='root', password='Admin@123', timeout=8, look_for_keys=False)
print("Waiting 30s for CLAT...")
_, out, _ = idu.exec_command(
    "sleep 30; "
    "ping -c 2 -W 3 8.8.8.8 2>&1 | tail -3; "
    "wget -q --timeout=5 -O - 'http://192.168.10.1/cgi-bin/odu_api.sh?cmd=status' 2>&1 | grep clat",
    timeout=45
)
print(out.read().decode())
idu.close()
