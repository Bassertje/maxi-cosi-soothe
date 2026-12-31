# Maxi-Cosi Soothe for Home Assistant

Unofficial, local integration for the Maxi-Cosi Soothe Light & Sound.
Not affiliated with Maxi-Cosi. Tested against a simulated lamp; use at your own risk.

## What you get

- **Light**: on/off, brightness, white and colour
- **Media player**: play/pause, next/previous, volume, sound 1-20, lullabies or soothing sounds, shuffle
- **Select**: the scenes stored in the lamp
- **Switch**: child lock

## Local and light

- No cloud code, no account and no password in Home Assistant.
- Only connects to a private IPv4 address. It opens no ports and needs no extra packages.
- Fully asynchronous: one small request every 15 seconds, every 60 seconds while the lamp is off the network.
- The Maxi-Cosi app is not replaced. The lamp keeps its own connection to the Maxi-Cosi cloud.
- Home Assistant stores the local key in its own configuration, like other integrations. Keep backups private.

## Install

Needs Home Assistant 2026.11 or newer for the Marketplace.

### 1. Install

[![Open in Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Bassertje&repository=maxi-cosi-soothe&category=integration)

Or: **Settings > Marketplace > Add from link** and enter `https://github.com/Bassertje/maxi-cosi-soothe`.
Install **Maxi-Cosi Soothe**. A first install loads right away; later updates need a restart.

Without the Marketplace: copy `custom_components/maxicosi_soothe` to `custom_components` in your configuration folder and restart.

### 2. Get the details of your lamp

You need three things, once: the **device ID**, the **IP address** and the **local key**.

- **IP address**: look it up in your router, and give the lamp a fixed address there.
- **Device ID and local key**: the lamp stays paired with the Maxi-Cosi app. The separate project
  [NicolaiVdS/maxicosi](https://github.com/NicolaiVdS/maxicosi) contains `tools/login_test.py`, which logs in with
  your Maxi-Cosi account on your own computer and shows both for each device. That is an unofficial way to log in and not
  part of this project, so read it before you run it.

Treat the local key like a password. Never post it in an issue.

### 3. Add the lamp

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=maxicosi_soothe)

Or: **Settings > Devices & services > Add integration > Maxi-Cosi Soothe**.

## Problems

| Message | What to do |
|---|---|
| The lamp does not answer | Check the IP address and that the lamp has power and Wi-Fi |
| The key is not correct | Get the key again. It changes when you pair the lamp again |
| Lamp got another IP address | Open the integration, choose **Reconfigure** and enter the new address |

## Remove

Delete the integration under **Devices & services**, then uninstall it in the Marketplace (or remove the folder and restart).
