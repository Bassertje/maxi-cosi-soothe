<p align="center"><img src="images/icon.svg" width="140" alt="Moon with sound waves"></p>

<h1 align="center">Maxi-Cosi Soothe for Home Assistant</h1>

<p align="center">Control the Maxi-Cosi Soothe Light &amp; Sound over your own network.</p>

> [!WARNING]
> **This integration is vibe coded.** The code was written by AI (Claude) at the request of a hobbyist.
> It has automated tests, but nobody has done a professional review.
>
> - **Use it at your own risk.** There is no warranty and no promise of support.
> - It is **unofficial** and has no connection with Maxi-Cosi, Dorel or Tuya. They can change something at any time that breaks it.
> - So far it is tested with a **simulated** lamp and a simulated account. Reading a real lamp works; controlling one is not confirmed yet.
> - **Never rely on it for the safety of a child.** It is a night light and a music player, not a baby monitor.

## What you get

- **Light**: on/off, brightness, white and colour
- **Media player**: play/pause, next/previous, volume, sound 1-20, lullabies or soothing sounds, shuffle
- **Select**: the scenes stored in the lamp
- **Switch**: child lock

The Maxi-Cosi app is not replaced; the lamp stays paired with it.

## Before you start

- The lamp works in the **Maxi-Cosi app** and is on the same network as Home Assistant.
- You know the email address and password of that app. Only accounts on the **European** servers are supported.
- You have Home Assistant 2026.11 or newer. (Installing by hand works from 2026.10.)

## 1. Install

[![Open in Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Bassertje&repository=maxi-cosi-soothe&category=integration)

Or: **Settings > Marketplace > Add from link** and enter `https://github.com/Bassertje/maxi-cosi-soothe`.
Then install **Maxi-Cosi Soothe**. A first install loads right away; an update needs a restart.

By hand: copy `custom_components/maxicosi_soothe` to `custom_components` in your configuration folder and restart.

## 2. Add the lamp

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=maxicosi_soothe)

Or: **Settings > Devices & services > Add integration > Maxi-Cosi Soothe**.

1. Choose **Log in with your Maxi-Cosi account**.
2. Enter your email address, password and country calling code (31 for the Netherlands, 32 for Belgium, 44 for the UK).
   Some accounts also get a code by email.
3. Home Assistant looks for the lamp on your network. If it is not found, enter the IP address from your router.

Tip: give the lamp a fixed IP address in your router.

Prefer not to log in? Choose **Enter the details yourself** and fill in the device ID, IP address and local key.

## Privacy and security

| | |
|---|---|
| **During the login** | Your email address and password go over an encrypted connection to the server of the Maxi-Cosi app, and nowhere else. |
| **What is stored** | Only the device ID, IP address and local key of the lamp. Not your email address or password. |
| **After that** | Only local traffic between Home Assistant and the lamp. The cloud is used again only if you log in again. |
| **Your network** | No open ports. It only connects to private IPv4 addresses. During setup it briefly tries port 6668 on the addresses of your own network to find the lamp. |
| **Load** | One small request every 15 seconds, every 60 seconds while the lamp is off. No extra packages. |

Good to know:

- The login copies how the app logs in. This is not an official interface, and Maxi-Cosi or Tuya may not allow it.
- The Maxi-Cosi app then warns that a "WayDroid x86_64 Device" logged in. That is this login. If you see the warning when you did not log in through Home Assistant, change your password.
- The local key is stored in the Home Assistant configuration, as with other integrations. Keep your backups private and never post the key in an issue.
- The lamp itself keeps its own connection to the Maxi-Cosi cloud, so that the app keeps working.

## Problems

| What you see | What to do |
|---|---|
| Login refused | Check whether the same details work in the Maxi-Cosi app. Do not retry too often. |
| Lamp not found | Check that it has power and Wi-Fi, then enter the IP address from your router. |
| Home Assistant asks for a new key | You paired the lamp again in the app. Log in again. |
| The lamp got another IP address | Open the integration, choose **Reconfigure** and enter the new address. |

Something else? Open an [issue](https://github.com/Bassertje/maxi-cosi-soothe/issues), without passwords, keys or IP addresses.

## Remove

Delete the integration under **Devices & services**, then uninstall it in the Marketplace (or remove the folder and restart).

## Credits and license

The login is based on [NicolaiVdS/maxicosi](https://github.com/NicolaiVdS/maxicosi) (MIT).
This project is [MIT licensed](LICENSE). Maxi-Cosi is a trademark of its owner; the icon is our own drawing.
