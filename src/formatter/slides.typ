#set page(
  paper: "presentation-16-9",
  margin: (left: 1.3cm, right: 1.3cm, top: 1cm, bottom: 1cm),
  numbering: "1",
  footer: context align(right,
    text(size: 14pt, counter(page).display())),
  background: align(top,
    rect(width: 100%, height: 7pt, fill: rgb("005aaa"))),
)
#set text(font: "Arial", size: 28pt, lang: "ru")
#set par(justify: false, first-line-indent: 0pt)
#set table(inset: 6pt, stroke: 0.5pt)
#let slide(title, body) = page[
  #text(size: 32pt, weight: "bold", fill: rgb("005aaa"), title)
  #v(0.5cm)
  #body
]
#let captioned(body, title, position: "bottom",
  alignment: center, split: false) = {
  let label = align(alignment, text(size: 22pt, title))
  if position == "top" { label; body }
  else if position == "bottom" { body; label }
  else if position == "left" {
    grid(columns: (30%, 1fr), gutter: 8pt, label, body)
  } else {
    grid(columns: (1fr, 30%), gutter: 8pt, body, label)
  }
}
