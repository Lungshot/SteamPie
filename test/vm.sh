#!/bin/bash
# start | key "..." | sh "..." | shot name
case $1 in
start) rm -f /w/*.sock; A="$(tr -d '\n' </w/cmdline | sed 's/:1920x1080@60/:1024x576@60/g; s/console=serial0,115200/console=ttyAMA0/')"
  qemu-system-aarch64 -M virt -cpu cortex-a76 -accel tcg,thread=multi -smp 8 -m 4G -kernel /w/vmlinuz -initrd /w/initrd -append "$A $2" \
   -drive file=/w/test.img,format=raw,if=virtio,cache=unsafe -device virtio-gpu-pci,xres=1024,yres=576 -nic user,hostfwd=tcp:127.0.0.1:2222-:22,model=virtio-net-pci,mac=52:54:00:12:34:56,id=n0 \
   -device virtio-serial-pci -chardev socket,id=t,path=/w/t.sock,server=on,wait=off -device virtserialport,chardev=t,name=test \
   -monitor unix:/w/m.sock,server=on,wait=off -serial file:/w/serial.log -display none -daemonize && echo started;;
shot) echo "screendump /w/s.ppm" | socat - UNIX-CONNECT:/w/m.sock >/dev/null; sleep 1; python3 -c "from PIL import Image;Image.open('/w/s.ppm').save('/host/shots/vm-$2.png')";;
mon) echo "$2" | socat -t1 - UNIX-CONNECT:/w/m.sock | tail -n +2;;
key|sh) python3 - "$1" "$2" <<'P'
import socket,sys
s=socket.socket(socket.AF_UNIX); s.connect('/w/t.sock'); s.settimeout(55)
s.sendall(((('sh ' if sys.argv[1]=='sh' else '')+sys.argv[2])+'\n').encode()); b=b''
try:
    while b'<END>\n' not in b: b+=s.recv(65536)
except Exception as e: b+=repr(e).encode()
print(b.decode(errors='replace').replace('<END>\n','').strip())
P
esac
