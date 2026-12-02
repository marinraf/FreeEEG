# 2. Configuration

The configuration is stored on the board and kept when it is switched off. The firmware's default configuration already matches the [montage](1-mounting.md), so usually you only need to check it.

## Power on and connect

1. Switch the board on with the power switch. Make sure the mode switch is set to **online** (WiFi).
2. The LED is red while the board boots, then turns **green**: the board is ready and waiting.
3. Connect the computer to the **`FreeEEG`** WiFi network (password `12345678`). This network has no internet access; that is expected.

## The configuration page

Open **http://192.168.4.1** in a browser. The page shows the configuration stored on the board. Opening it also sends the computer's time to the board, which has no clock of its own.

The default configuration is:

| Option | Value |
|---|---|
| Sampling rate | 250 SPS |
| Use common reference for all electrodes | ✅ |
| Detect electrodes with bad contact (lead-off) | ✅ |
| Electrode 1–5 | Normal electrode, gain 24 |
| Electrode 6–8 | Powered down |

If you change anything, press **"Send configuration"** at the bottom of the page. You should see *"Configuration saved and applied"*. It takes effect immediately, with no reboot.

Notes:

- Leave channels with no electrode on **Powered down**. An active channel with no electrode adds noise to the BIAS and degrades every other channel.
- Lead-off detection injects a 6 nA DC current. It is harmless, and the [contact check](3-contact-check.md) needs it.
- If you change the gain, pass the same value to the scripts' `-g` option. Otherwise the µV values are off by that factor.

## If the page does not load

- Check that the computer is still on the `FreeEEG` WiFi. macOS sometimes switches to another network that has internet.
- The web page only works while the board is **not measuring**. If a script is running (`contact.py`, `probe.py`, `plot`), stop it with Ctrl+C and reload the page.

Next step: [Contact check](3-contact-check.md).
