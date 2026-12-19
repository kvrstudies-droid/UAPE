# Chapter 1: Damped Harmonic Oscillators

The damped harmonic oscillator obeys $m \ddot{x} + c \dot{x} + k x = 0$ with
natural frequency $\omega_0 = \sqrt{k/m}$ and damping ratio $\zeta = c / (2\sqrt{km})$.

For $\zeta < 1$ the system is underdamped and its displacement follows

$$x(t) = A e^{-\zeta \omega_0 t} \cos(\omega_d t - \phi), \qquad \omega_d = \omega_0\sqrt{1-\zeta^2}.$$

~~~python-stem
import numpy as np
import matplotlib.pyplot as plt

t = np.linspace(0, 8, 250)
y = np.exp(-0.35 * t) * np.cos(2.5 * t)
fig, ax = plt.subplots(figsize=(3.4, 2.2))
ax.plot(t, y, color="#0072B2", linewidth=2.5, label="Underdamped")
ax.set_xlabel("t (s)")
ax.set_ylabel("x(t)")
ax.set_title("Transient response")
ax.legend()
~~~

This narrative paragraph flows alongside the contoured transient-response
figure while Typst applies optimal paragraph breaking and hyphenation across
the measure. The figure is rendered sandboxed at 300 DPI, contoured, and
placed against measured obstacle geometry rather than a rectangular float.
