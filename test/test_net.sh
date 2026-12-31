#!/bin/bash
# Checks helper.py against a real NetworkManager in this container (no radio here).
export LC_ALL=C.UTF-8
apt-get -qq install -y network-manager dbus bluez rfkill python3 >/dev/null 2>&1
mkdir -p /run/dbus; pgrep dbus-daemon >/dev/null 2>&1 || dbus-daemon --system --fork
(NetworkManager --no-daemon >/tmp/nm.log 2>&1 &); sleep 4
cd /host/src; python3 - <<'P'
import sys,subprocess,uuid,os; sys.path.insert(0,'.'); sys.dont_write_bytecode=True
import helper as h
assert h.terse(r'a\:b:c\\d:')==['a:b','c\\d','']
for ssid,pw,sec in [('Home','password1','WPA2'),('Café: "5G"; x','  lead\\slash;#=ü$','WPA2 WPA3'),(' sp ','a'*63,'WPA3'),('Open','','')]:
    i=str(uuid.uuid4()); p=f'{h.CONN_DIR}/steampie-{i}.nmconnection'
    fd=os.open(p,os.O_WRONLY|os.O_CREAT,0o600); os.write(fd,h.wifi_profile(ssid,pw,sec,ssid=='Home',i).encode()); os.close(fd)
    h.run('nmcli','connection','load',p,check=True)
    g=lambda f,*a:subprocess.run(['nmcli','-s','--escape','no','-g',f,'connection','show',i],capture_output=True,text=True).stdout[:-1]
    got=(g('802-11-wireless.ssid'),g('802-11-wireless-security.psk'),g('802-11-wireless-security.key-mgmt'),g('802-11-wireless.hidden'))
    print('OK ' if got[:2]==(ssid,pw) else 'BAD',repr(ssid),got[2:],'' if got[:2]==(ssid,pw) else got)
s=h.saved({})['saved']; print('saved',[x['ssid'] for x in s])
for bad in [('x','short','WPA2'),('','password1','WPA2'),('x'*33,'password1','WPA2'),('x','pass\nword1','WPA2')]:
    try: h.wifi_profile(*bad,False,'u'); print('BAD accepted',bad)
    except h.Fail as e: print('OK refused:',e)
i=s[0]['uuid']
h.up=lambda u:(True,'')
h.ip_set({'uuid':i,'manual':True,'address':'192.168.1.50/24','gateway':'192.168.1.1','dns':'1.1.1.1, 8.8.8.8'})
print(subprocess.run(['nmcli','-g','ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns','connection','show',i],capture_output=True,text=True).stdout.split('\n'))
h.ip_set({'uuid':i,'manual':False})
print(subprocess.run(['nmcli','-g','ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns','connection','show',i],capture_output=True,text=True).stdout.split('\n'))
for a in [dict(address='192.168.1.50',gateway='',dns=''),dict(address='192.168.1.50/24',gateway='10.0.0.1',dns=''),dict(address='x/24')]:
    try: h.ip_set({'uuid':i,'manual':True,**a}); print('BAD accepted',a)
    except h.Fail as e: print('OK refused:',e)
for x in s: h.net_forget({'uuid':x['uuid']})
print('after forget',h.saved({})['saved'],'| online:',h.online())
P
bluetoothctl --help 2>&1 | grep -iE 'agent|timeout' | head
for a in wifi_scan ts_status bt_list; do echo '{}' | python3 -I helper.py $a; done; echo '{"uuid":"; rm"}' | python3 -I helper.py net_up
pkill NetworkManager 2>/dev/null || kill $(pidof NetworkManager); true
