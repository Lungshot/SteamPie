cd /host/src
python3 -m dbusmock --system --template bluez5 >/tmp/mock.log 2>&1 & sleep 2
python3 - <<'P'
import dbus,json,subprocess,threading,time
bus=dbus.SystemBus(); m=dbus.Interface(bus.get_object('org.bluez','/org/bluez') if 0 else bus.get_object('org.bluez','/'),'org.bluez.Mock')
m.AddAdapter('hci0','steampie')
def add(mac,name,icon,paired=False):
    p=m.AddDevice('hci0',mac,name); o=bus.get_object('org.bluez',p)
    q=dbus.Interface(o,'org.freedesktop.DBus.Mock')
    q.UpdateProperties('org.bluez.Device1',dbus.Dictionary({'Icon':icon,'Name':name,'Class':dbus.UInt32(0x2508 if 'gaming' in icon else 0x240404)},signature='sv'))
    return p
def h(a,**k):
    t=time.time(); r=subprocess.run(['python3','-I','helper.py',a],input=json.dumps(k),capture_output=True,text=True,timeout=60)
    print(a,r.stdout.strip(),r.stderr[-300:],f'{time.time()-t:.1f}s',flush=True); return r
h('bt_list')
add('AA:00:00:00:00:01','Living room speaker','audio-card')
threading.Timer(5,lambda:add('AA:00:00:00:00:02','Pro Controller','input-gaming')).start()
h('bt_pair',seconds=30); h('bt_list')
h('bt_remove',mac='AA:00:00:00:00:02'); h('bt_list'); h('bt_pair',seconds=6); h('bt_remove',mac='x; reboot')
P
tail -5 /tmp/mock.log; kill %1
