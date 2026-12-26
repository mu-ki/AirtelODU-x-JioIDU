import paramiko, os

REPO = r'C:\Mugunth'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='admin', password='AZYODBAF00044376', timeout=10, look_for_keys=False)

with open(os.path.join(REPO, 'dashboard', 'odu_dashboard.html'), 'rb') as f:
    content = f.read().replace(b'\r\n', b'\n').replace(b'\r', b'\n')

chan = ssh.get_transport().open_session()
chan.exec_command('cat > /www/dashboard.html')
chan.sendall(content)
chan.shutdown_write()
rc = chan.recv_exit_status()
chan.close()
print(f'Upload: {"OK" if rc==0 else "FAIL"} ({len(content)} bytes)')

# Verify symlink
_, out, _ = ssh.exec_command('ls -la /usr/shared/web/dashboard.html')
print('Symlink:', out.read().decode().strip())

ssh.close()
print('Done')
