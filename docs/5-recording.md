# 5. Recording

There are two ways to record:

- **Online:** the board streams the data over WiFi and the computer saves it. Use it for short sessions where you want to watch the signal while recording.
- **Offline:** the board records to its SD card with no computer and no WiFi. Use it for long recordings, such as a night of sleep.

Before either one, do the [contact check](3-contact-check.md).

## Online (on the computer)

Add `-s` to the viewer:

```
cd client
source .venv/bin/activate
python -m FreeEEG.util.plot -e 0 -e 1 -e 2 -e 3 -e 4 -g 24 --notch50 -s
```

- It records to `client/recording_<date>.csv`.
- With `-g 24` the channels are saved in volts. Without `-g` they are saved in ADC counts.
- `--notch50` only affects the plot; the file keeps the unfiltered signal.
- To stop, close the window or press Ctrl+C. The file is closed automatically.
- The computer has to stay near the board and on the `FreeEEG` WiFi the whole time.

## Offline (on the SD card)

### Preparing

1. Put a **FAT32**-formatted SD card in the board.
2. Switch the board on in **online** mode.
3. Open **http://192.168.4.1** on the computer. This gives the board the computer's time, so the files get the right date; the board has no clock of its own. Check the configuration while you are there.
4. Do the [contact check](3-contact-check.md) with `contact.py`, then stop it with Ctrl+C.

### Recording

1. Move the mode switch to **offline**. The board turns WiFi off and starts recording on its own.
2. The LED turns **blue** for 2 seconds, then flashes once every 5 seconds:
   - **blue** flash: recording, all electrodes in contact;
   - **yellow** flash: recording, but an electrode has lost contact;
   - steady **red**: SD card problem, **nothing is being recorded**.
3. Each switch to offline creates a new file: `EEG_0001.BIN`, `EEG_0002.BIN`, and so on.

### Stopping

1. Move the mode switch back to **online**. The board closes the file and the LED turns green.
2. You can now switch the board off and take the card out.

Data is written to the card every 5 seconds. If the battery runs out mid-recording, at most the last 5 seconds are lost.

### Converting to CSV

Put the card in the computer and, from `client/`, run:

```
python3 -m FreeEEG.sdfile /Volumes/<SD_NAME>/EEG_0001.BIN --volts
```

This creates `EEG_0001.csv` next to the `.BIN` file, with the channels in volts. Use `-o other/path.csv` to save it somewhere else. This step does not need the virtual environment.

## After recording

1. Switch the board off.
2. Take the electrodes off and clean them.
3. Only then plug in the USB cable to charge the battery.
