<p align="center"><img src="docs/logo.png" alt="SteamPie logo" width="320"></p>

# SteamPie

SteamPie turns a Raspberry Pi 5 into a box that does one thing: stream games from your PC with Steam Link. You control it entirely with a game controller. No keyboard is needed.

It is built on Raspberry Pi OS Lite (Debian 13, 64-bit) and has no desktop.

## First start

1. Build the image (see below), write it to an SD card, put it in the Pi, connect HDMI and power.
2. Connect a controller. Use a USB cable or receiver, or put a Bluetooth controller in pairing mode while the screen says it is looking for one.
3. Choose your Wi-Fi and type its password with the controller. A network cable works without setup.
4. Steam Link opens. Pair it with your PC once.

After that, SteamPie connects and opens Steam Link by itself.

## The menu

Hold **Start and Select** (**+ and −** on a Nintendo controller) for 5 seconds to leave Steam Link and open the menu.

| Entry | What it does |
| --- | --- |
| Start Steam Link | Opens Steam Link |
| Network | Wi-Fi, automatic or manual IP address, saved networks |
| Controllers | Pair or remove Bluetooth controllers; swap A/B and X/Y on Nintendo controllers, in the menu only |
| Tailscale | Connect to your own private network; sign in by scanning a code with your phone |
| Steam Link options | Connect to the PC by itself, display mode, update |
| Remote access | Shows the SSH address and changes the SSH password |
| Time zone | US zones, or any region and city |
| Power | Shut down or restart |

## Screenshots

The networks and devices shown are examples.

| | |
| --- | --- |
| ![Main menu](docs/screenshots/menu.png)<br>Main menu | ![Network](docs/screenshots/network.png)<br>Network |
| ![Choose a Wi-Fi network](docs/screenshots/wifi.png)<br>Choose a Wi-Fi network | ![Type with the controller](docs/screenshots/keyboard.png)<br>Type with the controller |
| ![Controllers and button swaps](docs/screenshots/controllers.png)<br>Controllers and button swaps | ![Tailscale](docs/screenshots/tailscale.png)<br>Tailscale |
| ![Steam Link options](docs/screenshots/options.png)<br>Steam Link options | ![Remote access](docs/screenshots/remote-access.png)<br>Remote access |
| ![Time zone](docs/screenshots/time-zone.png)<br>Time zone | |

## Remote access (SSH)

SSH is on from the first start.

| | |
| --- | --- |
| User | `steampie` |
| Password | `steampie` |

    ssh steampie@<address shown under Remote access>

**Change this password before you use SteamPie on a network you share with others.** Everyone who reads this page knows it, and the account has full control of the Pi. To change it, open the menu and choose **Remote access**, then **Change password**.

SSH accepts passwords only. Keys are turned off, and no other account can sign in.

## Build the image

You need Docker, about 15 GB of free space and an internet connection. It takes about 10 minutes.

    bash make-image.sh

This downloads Raspberry Pi OS Lite from Raspberry Pi and the Steam Link app from Valve, checks both, and leaves the image in `build/steampie.img`. The finished image contains Valve's app, so build your own instead of sharing the file.

Write the image to an SD card with Raspberry Pi Imager. On Windows, `Write-Card.ps1` does the same and compares the card with the image afterwards. **Writing erases the card.**

| Folder | Contents |
| --- | --- |
| `src` | The menu, its helper and the build steps |
| `docs` | The logo and screenshots on this page |
| `art` | The logo and the script that makes the boot and menu pictures from it |
| `test` | Menu tests, emulator scripts, and `signin.sh`, `onpi.sh` and `updown.sh` for checking a real Pi over SSH |

## Testing without a Raspberry Pi 5

QEMU has no Raspberry Pi 5 board. `test/pi5.sh` gets close: it starts the finished image, unchanged, with the Pi 5's own kernel and start-up file on an emulated Cortex-A76. The screen, network and storage are virtual, and `test/mkdrivers5.sh` builds the drivers for them. Nothing here tests the Pi 5's real HDMI, sound, Wi-Fi, Bluetooth or video decoding.

The test scripts expect the project at `/host` and a work volume at `/w` in a privileged Debian container, as in `make-image.sh`.

## Good to know

- Use a USB-C supply that gives 5 V at 5 A, like Raspberry Pi's 27 W one. With a 3 A supply, a Pi 5 reported low voltage at every start.
- You can turn it off by pulling the plug. It is ready again less than 30 seconds after you plug it back in.
- It starts without a controller too, and then waits on the "Pair a controller" screen.
- Video output is 1080p at 60 Hz.
- Wi-Fi uses United States radio rules, and the clock starts on US Central time. Change it in the menu under Time zone.
- Networks that need a sign-in on a web page do not work. Use a phone hotspot instead.
- The official Xbox Wireless Adapter does not work. Use Bluetooth or a cable.

## Other people's software

Steam Link is made by Valve Corporation and is covered by the Steam Subscriber Agreement. It is not part of this project. Raspberry Pi OS, Tailscale and the other parts keep their own licences. SteamPie is not made or endorsed by Valve or Raspberry Pi.
