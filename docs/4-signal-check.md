# 4. Signal check

With good contact, the next step is to view the live EEG and check that it looks like EEG.

## Setting up the environment (first time only)

The viewer needs numpy and matplotlib. Install them in a virtual environment inside `client/`:

```
cd client
python3 -m venv .venv
source .venv/bin/activate
pip install numpy matplotlib
```

In later sessions, all you need is:

```
cd client
source .venv/bin/activate
```

## Viewing the 5 channels

```
python -m FreeEEG.util.plot -e 0 -e 1 -e 2 -e 3 -e 4 -g 24 --notch50
```

- `-e N` adds channel N: 0 = F7, 1 = F8, 2 = O1, 3 = O2, 4 = CPz.
- `-g 24` converts to volts using the gain from the configuration.
- `--notch50` removes mains noise (50 Hz).
- `-d A-B` plots the difference between two channels, e.g. `-d 1-0` = F8 − F7.
- `--psd` adds a frequency spectrum.

To quit, close the window or press Ctrl+C.

## Quick tests

Ask the person to do each of these and check that you see the expected result:

| Test | Where to look | What you should see |
|---|---|---|
| Blink a few times | F7, F8 (channels 0 and 1) | Large, slow waves on each blink |
| Look left and right without moving the head | `-d 1-0` (F8 − F7) | Steps one way, then the other |
| Clench the teeth | All channels, especially F7 and F8 | Fast noise while clenching (muscle activity) |
| Close the eyes for 30 s, relaxed | O1, O2 with `-e 2 -e 3 --psd` | A peak between 8 and 12 Hz in the spectrum (alpha rhythm) that disappears when the eyes open |

The alpha rhythm is the best proof that you are measuring real EEG and not just noise. It may take a few seconds to appear after the eyes close.

If you do not want to install anything, `probe.py` also works for the alpha test. Every second it prints the dominant frequency of O1 (CH3) and O2 (CH4):

```
python3 client/FreeEEG/util/probe.py -c 3 -c 4 -g 24 -t 60
```

## Useful derivations

Every channel is measured against Fp2. Subtracting channels gives other derivations:

| Purpose | Channels |
|---|---|
| Alpha / wakefulness | `-e 2 -e 3` (O1 − Fp2, O2 − Fp2) |
| Sleep: spindles, K-complexes, delta waves | `-d 0-2 -d 1-3` (F7 − O1, F8 − O2) |
| Eye movements (REM sleep) | `-d 1-0` (F8 − F7) |
| P300 / evoked potentials | `-e 4` (CPz − Fp2) |

Next step: [Recording](5-recording.md).
