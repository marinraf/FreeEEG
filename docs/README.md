# FreeEEG user guide

How to go from the board on the table to a saved EEG recording. Follow the steps in order; each one assumes the previous one is done.

1. [Mounting](1-mounting.md): safety, placing the electrodes and connecting them to the board.
2. [Configuration](2-configuration.md): connecting to the board and setting up the channels from the web page.
3. [Contact check](3-contact-check.md): making sure every electrode touches the skin properly.
4. [Signal check](4-signal-check.md): viewing the live EEG and running quick tests (blinks, alpha rhythm).
5. [Recording](5-recording.md): recording on the computer over WiFi, or on the SD card with no computer.

![Default montage](img/montage.png)

## Quick reference

Once you have done it before:

1. Board on battery, no USB. Electrodes on and connected.
2. Computer on the `FreeEEG` WiFi (password `12345678`).
3. Run `python3 client/FreeEEG/util/contact.py` until everything is green, then press Ctrl+C.
4. From `client/`, with the virtual environment active, run `python -m FreeEEG.util.plot -e 0 -e 1 -e 2 -e 3 -e 4 -g 24 --notch50 -s` to view and record.
