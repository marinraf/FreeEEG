# 1. Mounting

## Before you start: safety

- **Whenever electrodes are on a person, run the board on battery only.** Unplug the USB cable before putting the electrodes on, and do not plug it back in until they are off. USB connects the person to mains power through the computer.
- **Never connect GND to the person.** The board runs from a 0–5 V supply, and the BIAS electrode holds the body at mid-supply. An electrode on GND prevents that, and it is also a safety risk.
- Do not place electrodes on broken skin.

## What you need

- FreeEEG board with a charged battery.
- 6 electrodes with their leads and the adapter for connector J1.
- Optional: saline or water to dampen the skin if the electrodes are dry.

## Where each electrode goes

![Default montage](img/montage.png)

| Electrode | J1 pin | Role | Channel | Where it is on the head |
|---|---|---|---|---|
| Fp1 | 18 | BIAS | — | Forehead, above the left eyebrow |
| Fp2 | 17 | REF | — | Forehead, above the right eyebrow |
| F7 | 1 | CH1 | 0 | Left side of the forehead, towards the temple |
| F8 | 3 | CH2 | 1 | Right side of the forehead, towards the temple |
| O1 | 5 | CH3 | 2 | Back of the head, left of the midline, just above the bony bump (inion) |
| O2 | 7 | CH4 | 3 | Back of the head, right of the midline, level with O1 |
| CPz | 9 | CH5 | 4 | Midline, slightly behind the top of the head |

"Channel" is the number the client scripts use (the first one is 0). Odd-numbered electrodes go on the left, even-numbered ones on the right.

What each one does:

- **REF (Fp2)** is the common reference. Every channel measures the difference between its electrode and Fp2.
- **BIAS (Fp1)** does not measure anything. It sets the body potential and greatly reduces mains noise (50 Hz). Without it the signal is unusable.
- **CH1–CH5** are the recorded channels.

## Connecting the leads to J1

- The odd pins (1, 3, 5, 7, 9) are the channel inputs.
- Pin 17 is REF and pin 18 is BIAS.
- The other even pins and pins 11, 13, 15, 19 and 20 stay unconnected.
- Before plugging in, find pin 1 on the board's silkscreen. If the adapter goes in the wrong way round, every electrode ends up on the wrong input.

## Placing the electrodes

1. Put on **Fp1 (BIAS) and Fp2 (REF)** first. They matter most: if either one fails, every channel fails.
2. Then F7, F8, O1, O2 and CPz.
3. For O1, O2 and CPz, part the hair with your fingers until the electrode touches skin, not hair.
4. If the electrodes are dry and struggle to make contact, dampen the skin slightly with saline or water.
5. Tighten the headband so the electrodes press firmly without hurting.

Next step: [Configuration](2-configuration.md).
