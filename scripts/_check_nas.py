import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.1', username='root', password='Admin@123', timeout=10, look_for_keys=False)

checks = {
    'pkg mgr':      'which apk opkg 2>/dev/null; apk --version 2>/dev/null',
    'apk update':   'apk update 2>&1 | tail -5',
    'ksmbd':        'apk list 2>/dev/null | grep ksmbd | head -10',
    'samba':        'apk list 2>/dev/null | grep -i samba | head -10',
    'kmod-usb':     'apk list 2>/dev/null | grep "kmod-usb" | head -10',
    'kmod-fs':      'apk list 2>/dev/null | grep "kmod-fs" | head -10',
    'installed':    'apk list --installed 2>/dev/null | grep -i "usb\|samba\|ksmbd\|fs-" | head -10',
}

for label, cmd in checks.items():
    _, out, _ = ssh.exec_command(cmd)
    out.channel.settimeout(20)
    try:
        r = out.read().decode().strip()
        print(f'\n── {label} ──\n{r[:500]}')
    except:
        print(f'\n── {label} ── (timeout)')

ssh.close()
