"""Local, deterministic dialogue stand-in. Word timing comes from fixture transcripts."""
import wave
import numpy as np


def narration(path):
    # Match the original input's duration, RMS and mono layout. Vary pitch,
    # harmonics and syllable strength, with pauses to exercise release/ducking.
    rate = 48000
    t = np.arange(408492) / rate
    phase = 2*np.pi*np.cumsum(136 + 27*np.sin(4*t) + 9*np.sin(15*t)) / rate
    voice = sum(np.sin(k*phase)/k for k in range(1, 14))
    syllable = (4.7*t + .09*np.sin(8*t)) % 1
    envelope = (.12 + .88*np.sin(np.pi*syllable)**1.5) * (.7 + .3*np.cos(7*t))
    for start, end in [(0, .10), (2.48, 2.78), (5.73, 6.13), (8.22, 8.52)]:
        envelope *= np.clip(np.maximum(start-t, t-end)*45, 0, 1)
    signal = voice*envelope
    signal *= .10/np.sqrt(np.mean(signal**2))
    assert np.max(np.abs(signal)) < 1
    with wave.open(str(path), 'wb') as out:
        out.setparams((1, 2, rate, 0, 'NONE', ''))
        out.writeframes(np.rint(signal*32767).astype('<i2').tobytes())
    return str(path)
