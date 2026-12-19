#import "@preview/lilaq:0.6.0" as lq
#set page(width: 180mm, height: 130mm, margin: 10mm)
#figure(alt: "Line plot of a sampled sine curve over x values zero through ten.")[
  #lq.diagram(
    title: [Cycle two scientific plotting fixture],
    xlabel: [$x$],
    ylabel: [$y$],
    lq.plot(lq.linspace(0, 10), calc.sin)
  )
]
