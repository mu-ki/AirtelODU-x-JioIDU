import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.0.1', username='admin', password='AZYODBAF00044376', timeout=10, look_for_keys=False)

# Get the cwmp section
_, out, _ = ssh.exec_command('grep -n "cwmp\|CWMP\|ccctest" /www/cgi-bin/odu_api.sh')
print("CWMP lines:\n", out.read().decode())

# Get full raw status response
_, out, _ = ssh.exec_command('QUERY_STRING=cmd=status sh /www/cgi-bin/odu_api.sh 2>/dev/null')
out.channel.settimeout(12)
try:
    r = out.read().decode()
    # find json
    for line in r.split('\n'):
        if '{' in line:
            print("JSON repr:", repr(line))
            break
except Exception as e:
    print("error:", e)

ssh.close()
