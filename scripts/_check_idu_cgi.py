import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.1', username='root', password='Admin@123', timeout=10, look_for_keys=False)

cmds = [
    'uci show uhttpd 2>/dev/null | grep -i cgi',
    'ls /www/cgi-bin/',
    'head -3 /www/cgi-bin/idu_api.sh',
    'ubus call network.interface.wan status 2>/dev/null | head -c 200',
    'iwinfo 2>/dev/null | head -5',
]
for cmd in cmds:
    _, out, err = ssh.exec_command(cmd)
    out.channel.settimeout(5)
    try:
        r = out.read().decode().strip()
    except Exception:
        r = '(timeout)'
    print(f'$ {cmd}\n{r}\n')

ssh.close()
