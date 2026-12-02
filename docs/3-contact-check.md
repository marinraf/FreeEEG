# 3. Contact check

Before recording, check that every electrode touches the skin properly. `contact.py` does this: it shows one tile per electrode and refreshes twice a second.

## Running it

With the computer on the `FreeEEG` WiFi, from the repository folder:

```
python3 client/FreeEEG/util/contact.py
```

It needs nothing installed. It reads the board configuration, starts measuring and opens the page in the browser (http://127.0.0.1:8765). The board's LED turns **cyan** if everything is in contact, or **yellow** if an electrode is not.

## Reading the page

![Contact check with 4 channels](img/contact-check-4ch.png)

*Screenshot from an older version of the script, with Spanish labels, and the old 4-channel montage, so CH5 shows as not active. With the current montage, CH5 shows as CPz.*

| Color | Meaning |
|---|---|
| 🟩 **OK** | The electrode is in contact. The noise level in µV rms is shown below. |
| 🟥 **BAD** | The channel is active but the electrode does not touch the skin ("no contact"), or the signal is out of range ("saturated"). |
| ⬛ **NOT ACTIVE** | The channel is powered down in the configuration. Expected for CH6–CH8. |
| ⬚ **?** | Cannot be told from the data. |

In the screenshot, F7 and F8 are fine (6 µV rms), but O1 and O2 are not touching the skin: part the hair at the back of the head and press them on again.

**Fp1 (BIAS) and Fp2 (REF)** have no detector of their own; their state is inferred from the channels:

- If at least one channel is green, REF and BIAS are both fine ("inferred").
- If **every** channel is "saturated", **REF (Fp2)** is off.
- If **every** channel shows "no contact", **BIAS (Fp1)** is off.

## What to do when something is red

| What you see | What to do |
|---|---|
| One channel red | Part the hair under that electrode, press it on and dampen the skin if needed. Wait a few seconds for it to settle. |
| All "saturated" | Check Fp2 (REF): its contact and its lead to pin 17. |
| All "no contact" | Check Fp1 (BIAS): its contact and its lead to pin 18. |
| Everything "?" | This happens when no electrode touches the skin. Start with Fp1 and Fp2. |
| Green, but hundreds of µV rms | There is contact, but it is poor, or the person is moving. Ask them to sit still and relax, then adjust again. |
| Warning "No data from the board" | The computer has left the `FreeEEG` WiFi, or the board has switched off. |

For reference: with all electrodes shorted together on aluminium foil the reading is 1–2 µV rms. On skin, with the person still, expect a few tens of µV rms or less.

## Finishing

Once **every** electrode is green, stop the script with **Ctrl+C** in the terminal. On exit it sends `stop` to the board and the LED returns to green.

The script reads the configuration only when it starts: if you change it on the web page, run it again.

Next step: [Signal check](4-signal-check.md).
