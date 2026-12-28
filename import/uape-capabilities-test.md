# ఓమ్ నియమం — UAPE సామర్థ్యాల పరీక్షా పత్రం

ఈ పత్రం UAPE Universal Content Wrapping Protocol లోని **అనుమతించబడిన** అన్ని నిర్మాణాలను ఒకేసారి పరీక్షించడానికి రూపొందించబడింది. ఇందులో core prose, GFM tables, `$`-delimited LaTeX math, మూడు core figure fences (`fletcher`, `vega-lite`, `python-stem`), assessments మరియు marketing section ఉన్నాయి.

**Note:** ఈ పత్రం ఏ విధమైన raw HTML, `:::`, mermaid, strikethrough లేదా నిషేధిత constructs ఉపయోగించదు.

## 1. ప్రాథమిక భావనలు

ఓమ్ నియమం ప్రకారం వోల్టేజ్ $V$, కరెంట్ $I$ మరియు రెసిస్టెన్స్ $R$ మధ్య సంబంధం:

$$
V = I R
$$

ఇక్కడ $R$ ను ఓమ్‌లలో ($\Omega$) కొలుస్తారు. ఒక సాధారణ ఉదాహరణ: $12\,\text{V}$ బ్యాటరీ $2\,\text{A}$ కరెంట్‌ను నడిపిస్తే రెసిస్టెన్స్ $6\,\Omega$ అవుతుంది.

**Warning:** అన్‌ఎస్కేప్డ్ `$` చిహ్నం math spanను ప్రారంభించవచ్చు కాబట్టి కరెన్సీ రాసేటప్పుడు `\$100` లాగా రాయాలి.

### 1.1 ముఖ్య సూత్రాలు

- $R = \frac{V}{I}$
- $I = \frac{V}{R}$
- $V = I \times R$

## 2. ఫ్లో డయాగ్రామ్ (fletcher)

కింది `fletcher` diagram ఇచ్చిన విలువల నుండి రెసిస్టెన్స్ లెక్కించే ప్రక్రియను చూపుతుంది.

```fletcher
direction: LR
nodes:
  - id: A
    label: ఇచ్చిన V మరియు I
  - id: B
    label: R = V / I లెక్కించు
  - id: C
    label: ఫలితం Ω లో
edges:
  - from: A
    to: B
    label: Ohm నియమం
  - from: B
    to: C
    label: ఫలితం
```
Fig-ID: FIG-OHM-FLOW-01
Alt-Text: ఇచ్చిన V మరియు I నుండి రెసిస్టెన్స్ లెక్కించే ఫ్లో
Caption: Figure 1: ఓమ్ నియమం ద్వారా రెసిస్టెన్స్ లెక్కింపు ఫ్లో

## 3. బార్ చార్ట్ (vega-lite)

మూడు వేర్వేరు శాఖలలో పాస్ శాతాలను పోల్చే సాధారణ bar chart.

```vega-lite
{"$schema":"https://vega.github.io/schema/vega-lite/v5.json","width":280,"height":160,"data":{"values":[{"branch":"A శాఖ","pass":82},{"branch":"B శాఖ","pass":74},{"branch":"C శాఖ","pass":91}]},"mark":{"type":"bar"},"encoding":{"x":{"field":"branch","type":"nominal","title":"Branch"},"y":{"field":"pass","type":"quantitative","title":"Pass (%)"}}}
```
Fig-ID: FIG-PASS-BAR-01
Alt-Text: మూడు శాఖల పాస్ శాతాల బార్ చార్ట్
Caption: Figure 2: శాఖల వారీగా పాస్ శాతం

## 4. డేటా ప్లాట్ (python-stem)

కరెంట్ versus వోల్టేజ్ సరళ రేఖా గ్రాఫ్ (R = 6 Ω స్థిరంగా ఉంచి).

```python-stem
import matplotlib.pyplot as plt
import numpy as np

V = np.array([0, 3, 6, 9, 12])
I = V / 6.0

fig, ax = plt.subplots(figsize=(4.2, 2.8))
ax.plot(V, I, marker="o", linewidth=2, label="I = V / 6")
ax.set_xlabel("Voltage V (V)")
ax.set_ylabel("Current I (A)")
ax.set_title("Current vs Voltage (R = 6 Ω)")
ax.legend()
ax.grid(True, linestyle="--", alpha=0.6)
plt.show()
plt.close("all")
```

## 5. పట్టిక (GFM Table)

| పరిమాణం | చిహ్నం | యూనిట్ |
| --- | --- | --- |
| వోల్టేజ్ | $V$ | Volt (V) |
| కరెంట్ | $I$ | Ampere (A) |
| రెసిస్టెన్స్ | $R$ | Ohm ($\Omega$) |

## 6. అసెస్మెంట్ ప్రశ్నలు

Source: UAPE Capabilities Test Suite

[Q1.] ఒక $12\,\text{V}$ బ్యాటరీ $2\,\text{A}$ కరెంట్‌ను నడుపుతుంది. ఆ ల్యాంప్ రెసిస్టెన్స్ ఎంత?

- A) $3\,\Omega$
- B) $6\,\Omega$
- C) $12\,\Omega$
- D) $24\,\Omega$

Ans: B

ఓమ్ నియమం ప్రకారం $R = \frac{V}{I} = \frac{12}{2} = 6\,\Omega$.

[Q2.] $R = 4\,\Omega$ మరియు $I = 3\,\text{A}$ అయితే $V$ విలువ ఎంత?

- A) $7\,\text{V}$
- B) $12\,\text{V}$
- C) $1.33\,\text{V}$
- D) $0.75\,\text{V}$

Ans: B

$V = I R = 3 \times 4 = 12\,\text{V}$.

## 7. అదనపు సాంకేతిక నిర్మాణాలు

Inline code ఉదాహరణ: `R = V / I`

లింక్ ఉదాహరణ: [ఓమ్ నియమం వికీపీడియా](https://en.wikipedia.org/wiki/Ohm%27s_law)

**Note:** ఇమేజ్‌లు తమ స్వంత పారాగ్రాఫ్‌లో ఉండాలి. ఇక్కడ ఒక ఉదాహరణ ఇమేజ్ సింటాక్స్ (అసలు ఫైల్ లేకపోయినా parser ఆకృతిని పరీక్షించవచ్చు):

![ఓమ్ నియమం సింబాల్](assets/ohm-symbol.svg "Figure 3: ఓమ్ నియమం చిహ్నం")

## 8. MARKETING PROMOTIONS & COMMUNITY LINKS

కింది లింకులు operator approval తర్వాత మాత్రమే ప్రచురించబడతాయి. ప్రతి లైన్‌లో ఒక లింక్ మాత్రమే ఉంచబడింది.

[Telegram Channel](https://t.me/example_uape_channel)

[WhatsApp Community](https://chat.whatsapp.com/exampleInviteCode)

[YouTube Channel](https://www.youtube.com/@example_uape)

[Newsletter Signup](https://example.com/newsletter)

[Special Offer Page](https://example.com/offers/uape-test)

---

ఈ పత్రం UAPE protocol లోని అనుమతించబడిన అన్ని core constructs ను కవర్ చేస్తుంది. మీ software లో ఈ ఫైల్‌ను ఇన్జెస్ట్ చేసి fletcher, vega-lite, python-stem, math, tables, assessments మరియు marketing section సరిగా render అవుతున్నాయో లేదో తనిఖీ చేయండి.
