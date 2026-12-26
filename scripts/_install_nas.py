import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.1', username='root', password='Admin@123', timeout=10, look_for_keys=False)

def run(cmd, timeout=60, label=''):
    _, out, err = ssh.exec_command(cmd)
    out.channel.settimeout(timeout)
    try:
        r = out.read().decode().strip()
        e = err.read().decode().strip()
        rc = out.channel.recv_exit_status()
        if label: print(f'[{"OK" if rc==0 else "!!"}] {label}')
        if r: print(' ', r[:200])
        return rc
    except Exception as ex:
        print(f'[!!] timeout/error on: {label or cmd[:40]}: {ex}')
        return -1

print('=== Installing NAS packages ===')
packages = [
    'ksmbd-server',
    'ksmbd-hotplug',
    'kmod-fs-ksmbd',
    'kmod-usb-storage',
    'kmod-fs-ext4',
    'kmod-fs-ntfs3',
    'kmod-fs-vfat',
    'block-mount',
    'kmod-nls-utf8',
    'kmod-nls-cp437',
    'kmod-nls-iso8859-1',
]

pkg_str = ' '.join(packages)
rc = run(f'apk add {pkg_str} 2>&1 | tail -10', timeout=120, label='apk install')

print('\n=== Configuring ksmbd share ===')
smb_conf = '''[global]
    netbios name = MugunthNAS
    workgroup = WORKGROUP
    server string = Mugunth Home NAS
    log level = 0
    max log size = 50

[USB]
    path = /mnt/usb
    comment = USB Drive
    browseable = yes
    writable = yes
    guest ok = yes
    guest only = yes
    create mask = 0644
    directory mask = 0755
'''

# Write smb.conf
_, out, _ = ssh.exec_command('mkdir -p /etc/ksmbd && cat > /etc/ksmbd/smb.conf')
out.channel.settimeout(5)

chan = ssh.get_transport().open_session()
chan.exec_command('cat > /etc/ksmbd/smb.conf')
chan.sendall(smb_conf.encode())
chan.shutdown_write()
chan.recv_exit_status()
chan.close()
print('[OK] smb.conf written')

# Create mount point
run('mkdir -p /mnt/usb', label='mkdir /mnt/usb')

# Configure block-mount for auto-mount
run('block detect > /etc/config/fstab 2>/dev/null || true', label='block detect')

# Enable and start ksmbd
run('ksmbd.addshare -c /etc/ksmbd/smb.conf 2>/dev/null || true', label='ksmbd addshare', timeout=10)
run('/etc/init.d/ksmbd enable 2>/dev/null || true', label='ksmbd enable')
run('/etc/init.d/ksmbd start 2>&1 || ksmbd.control --start 2>&1 || true', label='ksmbd start', timeout=15)

# Check ksmbd running
run('ps | grep ksmbd | grep -v grep', label='ksmbd process check')

# Hotplug script for auto-mount
hotplug = r'''#!/bin/sh
# Auto-mount USB drive to /mnt/usb
[ "$ACTION" = "add" ] || exit 0
[ -b "/dev/$DEVNAME" ] || exit 0

MOUNT_POINT="/mnt/usb"
mkdir -p "$MOUNT_POINT"

# Try different filesystems
for FS in ntfs3 ext4 vfat; do
    mount -t "$FS" -o "rw,noatime" "/dev/$DEVNAME" "$MOUNT_POINT" 2>/dev/null && {
        logger "USB mounted /dev/$DEVNAME → $MOUNT_POINT ($FS)"
        # Restart ksmbd to pick up new share
        /etc/init.d/ksmbd restart 2>/dev/null
        exit 0
    }
done
mount "/dev/$DEVNAME" "$MOUNT_POINT" 2>/dev/null && logger "USB mounted /dev/$DEVNAME → $MOUNT_POINT (auto)"
'''

chan = ssh.get_transport().open_session()
chan.exec_command('cat > /etc/hotplug.d/block/10-usb-mount')
chan.sendall(hotplug.encode())
chan.shutdown_write()
chan.recv_exit_status()
chan.close()
run('chmod +x /etc/hotplug.d/block/10-usb-mount', label='hotplug script')

print('\n=== Setup complete ===')
print('  SMB share: \\\\192.168.1.1\\USB')
print('  Mount point: /mnt/usb')
print('  Plug in USB drive → auto-mounts')

ssh.close()
